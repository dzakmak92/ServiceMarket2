"""Error tracking: the frontend's reports and the admin's "Fehler" section.

    POST  /api/client-errors            public, no session needed
    GET   /api/admin/errors             admin; ?state=open|muted|resolved|all
                                        &source=backend|frontend&limit=&offset=
    PATCH /api/admin/errors/{event_id}  admin; {action: mute|unmute|resolve|reopen}
    DELETE /api/admin/errors/{event_id} admin; one group
    POST  /api/admin/errors/delete      admin; {state, source}: every group
                                        in that view (bulk clean-up)

POST /api/client-errors takes a small JSON report from the app's error
boundary and its window `error` / `unhandledrejection` handlers: {kind,
type, message, stack, route}. It answers 204 whatever came of it (a report
is never worth an error screen of its own), except: a body over MAX_BODY
bytes is 413, a body that is not a JSON object 400, and more than
PER_IP_PER_MIN reports a minute from one address (or GLOBAL_PER_MIN from
everyone, per instance) 429. Everything stored is scrubbed and capped in
services/error_log; the role of a signed-in caller is attached, never who
it is. A new frontend fingerprint is taken while there are fewer than
MAX_FRONTEND_GROUPS open frontend groups (when full, the oldest open group
seen only once makes room) and fewer than DAILY_NEW_FRONTEND_GROUPS new ones
in 24 hours, so a script inventing a new error per request can neither fill
the table nor lock real reports out for good; the admin can delete groups.

The admin routes are under /api/admin/ (require_admin; 403 for everyone
else) and change only error_events, which holds no tenant's data.
"""
from __future__ import annotations

import json
from collections import deque
from time import monotonic
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel

from auth import require_admin
from db import pg
from services import error_log

public_router = APIRouter(tags=["errors"])
admin_router = APIRouter(prefix="/admin/errors", tags=["admin"])

MAX_BODY = 8 * 1024
PER_IP_PER_MIN = 10
GLOBAL_PER_MIN = 300
WINDOW_S = 60.0

# Messages that say nothing a fix could use: a cross-origin script's error
# without details, and the browser's own resize-loop notice.
NOISE = ("Script error.", "ResizeObserver loop")

_hits: dict[str, deque] = {}
_all: deque = deque()


def reset_limits() -> None:
    """For tests."""
    _hits.clear()
    _all.clear()


def _over(ip: str, now: float) -> bool:
    while _all and now - _all[0] > WINDOW_S:
        _all.popleft()
    q = _hits.get(ip)
    if q is None:
        if len(_hits) > 5000:
            # Drop addresses with nothing in the window.
            for k in [k for k, v in _hits.items() if not v or now - v[-1] > WINDOW_S]:
                _hits.pop(k, None)
        q = _hits[ip] = deque()
    while q and now - q[0] > WINDOW_S:
        q.popleft()
    if len(q) >= PER_IP_PER_MIN or len(_all) >= GLOBAL_PER_MIN:
        return True
    q.append(now)
    _all.append(now)
    return False


def _ip(request: Request) -> str:
    fwd = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    return fwd or (request.client.host if request.client else "") or "?"


async def _body(request: Request) -> bytes:
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_BODY:
        raise HTTPException(413, "Report too large")
    buf = bytearray()
    async for chunk in request.stream():
        buf.extend(chunk)
        if len(buf) > MAX_BODY:
            raise HTTPException(413, "Report too large")
    return bytes(buf)


def _text(v, limit: int) -> Optional[str]:
    if v is None:
        return None
    if not isinstance(v, (str, int, float)):
        return None
    return str(v)[:limit]


@public_router.post("/client-errors", status_code=204)
async def client_error(request: Request):
    if _over(_ip(request), monotonic()):
        raise HTTPException(429, "Too many reports")
    raw = await _body(request)
    try:
        data = json.loads(raw.decode("utf-8") or "null")
    except (UnicodeDecodeError, ValueError):
        raise HTTPException(400, "Not a JSON object")
    if not isinstance(data, dict):
        raise HTTPException(400, "Not a JSON object")
    kind = _text(data.get("kind"), 20) or "error"
    if kind not in ("boundary", "error", "rejection", "chunk"):
        kind = "error"
    message = _text(data.get("message"), 2000) or ""
    if any(message.startswith(n) for n in NOISE):
        return Response(status_code=204)
    exc_type = _text(data.get("type"), 200) or ("UnhandledRejection" if kind == "rejection" else "Error")
    frames, top = error_log.frontend_frames(_text(data.get("stack"), 6000))
    role = await error_log.role_of({k.lower(): v for k, v in request.headers.items()},
                                   dict(request.cookies))
    ev = error_log.make_event(source="frontend", exc_type=exc_type, message=message,
                              route=_text(data.get("route"), 400) or "/", frames=frames,
                              top_frame=top, method=kind, role=role)
    await error_log.record(ev, cap=error_log.MAX_FRONTEND_GROUPS,
                           daily=error_log.DAILY_NEW_FRONTEND_GROUPS)
    return Response(status_code=204)


# ── admin ──────────────────────────────────────────────────────────────

async def _ready() -> bool:
    return bool(await pg.fetchval("select to_regclass('error_events') is not null"))


@admin_router.get("")
async def list_errors(state: str = Query(default="open", pattern="^(open|muted|resolved|all)$"),
                      source: Optional[str] = Query(default=None, pattern="^(backend|frontend)$"),
                      limit: int = Query(default=50, ge=1, le=200),
                      offset: int = Query(default=0, ge=0, le=1_000_000),
                      _: dict = Depends(require_admin)):
    """Grouped errors, the most recently seen first, with the counts per
    state for the filter."""
    if not await _ready():
        return {"items": [], "total": 0, "counts": {k: 0 for k in error_log.STATES}, "ready": False}
    where = error_log.STATES[state]
    args: list = []
    if source:
        args.append(source)
        where += f" and source = ${len(args)}"
    total = await pg.fetchval(f"select count(*) from error_events where {where}", *args)
    rows = await pg.fetch(
        f"select {error_log.COLUMNS} from error_events where {where} "
        f"order by last_seen desc, id desc limit {int(limit)} offset {int(offset)}", *args)
    c = await pg.fetchrow(
        "select " + ", ".join(f"count(*) filter (where {w}) as {k}" for k, w in error_log.STATES.items())
        + " from error_events")
    return {"items": [error_log.row_out(r) for r in rows], "total": int(total or 0),
            "counts": {k: int(c[k] or 0) for k in error_log.STATES}, "ready": True}


class ErrorAction(BaseModel):
    action: Literal["mute", "unmute", "resolve", "reopen"]


@admin_router.patch("/{event_id}")
async def change_error(event_id: int, body: ErrorAction, _: dict = Depends(require_admin)):
    if not await _ready():
        raise HTTPException(404, "Not found")
    row = await pg.fetchrow(
        f"update error_events set {error_log.ACTIONS[body.action]} where id = $1 "
        f"returning {error_log.COLUMNS}", event_id)
    if not row:
        raise HTTPException(404, "Not found")
    return error_log.row_out(row)


@admin_router.delete("/{event_id}")
async def delete_error(event_id: int, _: dict = Depends(require_admin)):
    """One group gone (junk, or something fixed for good). If it happens
    again it comes back as a new group."""
    if not await _ready():
        raise HTTPException(404, "Not found")
    gone = await pg.fetchval("delete from error_events where id = $1 returning id", event_id)
    if gone is None:
        raise HTTPException(404, "Not found")
    return {"deleted": 1}


class ErrorBulkDelete(BaseModel):
    state: Literal["open", "muted", "resolved", "all"]
    source: Optional[Literal["backend", "frontend"]] = None


@admin_router.post("/delete")
async def delete_errors(body: ErrorBulkDelete, _: dict = Depends(require_admin)):
    """Every group in one view of the list (state and source), e.g. a flood
    of junk reports from the public endpoint."""
    if not await _ready():
        return {"deleted": 0}
    where = error_log.STATES[body.state]
    args: list = []
    if body.source:
        args.append(body.source)
        where += f" and source = ${len(args)}"
    n = await pg.fetchval(
        f"with d as (delete from error_events where {where} returning 1) select count(*) from d", *args)
    return {"deleted": int(n or 0)}
