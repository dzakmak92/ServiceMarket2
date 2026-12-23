"""Callback API for a demo website built in a Claude Code chat.

The chat is fired with its build id and a random token (see
services/site_builder_chat.py). With that token it can read the one
prospect it is building for, report progress, save the page, give up, and
later replace that page. Nothing else: no other prospect, no other table, no
SQL. The chat reads scraped web content, so whatever it is talked into, this
is all it can do.
"""
from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Header, HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field

from db import pg
from services import site_builder
from services.site_builder_qa import check_html

router = APIRouter(prefix="/prospector-chat", tags=["prospector"])

ACTIVE = ("researching", "building", "finishing")
STALE_SAVE_S = 300   # well past the function timeout of a save that died


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def _build(bid: str, authorization: Optional[str]) -> dict:
    """The build this token belongs to, or 404. Wrong, expired and missing
    tokens all look the same, so the endpoint does not confirm build ids."""
    token = (authorization or "").removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(401, "Token fehlt")
    try:
        row = await pg.fetchrow(
            "select id::text as id, prospect_id::text as prospect_id, status, mode, "
            "demo_id::text as demo_id, callback_hash, callback_expires_at "
            "from prospect_builds where id = $1::uuid", bid)
    except Exception:  # noqa: BLE001 — bad uuid or migration 029 missing
        row = None
    ok = (row and row["mode"] == "chat" and row["callback_hash"]
          and hmac.compare_digest(row["callback_hash"], token_hash(token))
          and row["callback_expires_at"] and row["callback_expires_at"] > datetime.now(timezone.utc))
    if not ok:
        raise HTTPException(404, "Build nicht gefunden oder Token abgelaufen")
    return dict(row)


def _active(b: dict) -> None:
    if b["status"] not in ACTIVE:
        raise HTTPException(409, f"Build ist bereits {b['status']}")


async def _fail(bid: str, why: str) -> None:
    await pg.execute(
        "update prospect_builds set status = 'failed', error = $2, finished_at = now(), updated_at = now() "
        "where id = $1::uuid and status in ('researching','building','finishing')", bid, why[:500])


@router.get("/{bid}")
async def read_build(bid: str, authorization: Optional[str] = Header(None)):
    """The business this build is for: profile, notes and history."""
    b = await _build(bid, authorization)
    p = await pg.fetchrow(
        "select p.*, p.id::text as id, p.email::text as email, p.lat::float8 as lat, p.lng::float8 as lng, "
        "p.rating::float8 as rating, prospect_town_name(p.city, p.address) as town "
        "from prospects p where p.id = $1::uuid", b["prospect_id"])
    if not p:
        raise HTTPException(404, "Prospect not found")
    if p.get("do_not_contact") or p.get("status") == "do_not_contact":
        # Objected after the build started: the chat gets nothing more.
        await _fail(bid, "Einspruch – keine Demo")
        raise HTTPException(409, "Dieser Betrieb hat widersprochen – keine Demo")
    acts = await pg.fetch(
        "select kind, outcome, body, created_at from prospect_activities "
        "where prospect_id = $1::uuid order by created_at desc limit 50", b["prospect_id"])
    for k in ("directory_id", "duplicate_of", "invite_hash", "user_id", "id_keys"):
        p.pop(k, None)
    return jsonable_encoder({"build": {"id": b["id"], "status": b["status"], "demo_id": b["demo_id"]},
                             "prospect": dict(p), "activities": [dict(a) for a in acts]})


class StageIn(BaseModel):
    stage: str = Field(min_length=1, max_length=120)


@router.post("/{bid}/stage")
async def set_stage(bid: str, body: StageIn, authorization: Optional[str] = Header(None)):
    b = await _build(bid, authorization)
    _active(b)
    await pg.execute("update prospect_builds set stage = $2, updated_at = now() where id = $1::uuid",
                     bid, body.stage.strip())
    return {"ok": True}


class FailIn(BaseModel):
    error: str = Field(min_length=1, max_length=500)


@router.post("/{bid}/failed")
async def set_failed(bid: str, body: FailIn, authorization: Optional[str] = Header(None)):
    b = await _build(bid, authorization)
    _active(b)
    await _fail(bid, body.error.strip())
    return {"ok": True}


class PageIn(BaseModel):
    # Vercel caps a request body at 4.5 MB.
    html: str = Field(min_length=20, max_length=4_000_000)
    summary: Optional[str] = Field(default=None, max_length=1500)


def _checked(html: str) -> dict:
    """The same house rules the API builder enforces. The errors go back to the
    chat, which can fix the page and send it again."""
    report = check_html(html)
    if not report["ok"]:
        raise HTTPException(422, {"message": "Die Seite hat die Prüfung nicht bestanden",
                                  "errors": report["errors"]})
    return report


@router.post("/{bid}/done")
async def save_page(bid: str, body: PageIn, authorization: Optional[str] = Header(None)):
    """Save the finished page as this prospect's demo and close the build."""
    b = await _build(bid, authorization)
    _active(b)
    p = await pg.fetchrow("select name, do_not_contact, status from prospects where id = $1::uuid", b["prospect_id"])
    if not p or p["do_not_contact"] or p.get("status") == "do_not_contact":
        await _fail(bid, "Einspruch – keine Demo")
        raise HTTPException(409, "Dieser Betrieb hat widersprochen – keine Demo")
    report = _checked(body.html)
    summary = (body.summary or "").strip()
    title = f"Demo-Website {p['name']}"[:200]
    store = site_builder.PgJobStore(pg)
    # Claim first, so a retried request cannot save the page twice. Only from
    # the states before saving: claiming from "finishing" too let a second
    # request through while the first was still storing. A save that died
    # half-way can be taken over once it has not moved for STALE_SAVE_S.
    if not await store.claim(bid, ("researching", "building"), "finishing",
                             stale_s=STALE_SAVE_S):
        raise HTTPException(409, "Build wird bereits gespeichert")
    try:
        did = await store.store_demo(b, title, body.html,
                                     f"{summary} Erstellt im Claude-Code-Chat.".strip())
    except Exception:
        await store.update(bid, status="building")
        raise
    await store.update(bid, status="done", demo_id=did, stage="Fertig", summary=summary or None,
                       finished_at="now", qa=report, error=None)
    return {"ok": True, "demo_id": did, "warnings": report.get("warnings", [])}


@router.put("/{bid}/demo")
async def replace_page(bid: str, body: PageIn, authorization: Optional[str] = Header(None)):
    """A later change asked for in the chat: replace this build's page."""
    b = await _build(bid, authorization)
    if b["status"] != "done" or not b["demo_id"]:
        raise HTTPException(409, "Dieser Build hat noch keine gespeicherte Seite")
    if await pg.fetchval("select do_not_contact from prospects where id = $1::uuid", b["prospect_id"]):
        raise HTTPException(409, "Dieser Betrieb hat widersprochen – keine Demo")
    report = _checked(body.html)
    n = await pg.execute("update prospect_demos set html = $3 where id = $1::uuid and prospect_id = $2::uuid",
                         b["demo_id"], b["prospect_id"], body.html)
    if not str(n).endswith(" 1"):
        raise HTTPException(404, "Die Seite wurde inzwischen gelöscht")
    return {"ok": True, "demo_id": b["demo_id"], "warnings": report.get("warnings", [])}
