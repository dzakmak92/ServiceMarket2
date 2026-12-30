"""Rechner: Entwürfe über Geräte hinweg und gespeicherte Pakete (Wave E P01).

`/calc/drafts` (calc_tool-18). The calculator saves a draft after every
change. It used to save only in the browser, so a calculation begun on the
phone on site was not on the office PC. The browser still writes first (it
is the write-ahead cache, and what works offline); `frontend/src/utils/
calcDrafts.js` then sends the draft here and merges the server's list into
its own. The client's draft id is the key, and the newer `updated_at` wins,
so two devices that both changed one draft end with the later change rather
than with whichever request arrived last.

`/calc/packages` (calc_tool-16). "Als Paket speichern": the positions of a
calculation, with their answers and labels but without prices and without
the customer, to be opened again as the start of the next one. "Zuletzt
verwendet" is the same list ordered by `last_used_at`.

Migration 087 holds both tables.
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from auth import get_current_user
from db import pg
from routes._pro import require_pro_id
from services import plan_guard
from services import trades
from services import estimator

router = APIRouter(prefix="/calc", tags=["calc"])

DRAFT_ID = r"^[A-Za-z0-9_\-]{1,64}$"
MAX_AGE_DAYS = 30          # as the browser: a draft untouched for 30 days goes
MAX_DRAFTS = 200
MAX_PACKAGES = 100
# The browser's clock is the one that stamped the change. One running ahead
# must not make its copy win for ever, so a stamp is never later than now.
CLOCK_SKEW = timedelta(minutes=5)


def _loads(v: Any) -> Any:
    return json.loads(v) if isinstance(v, str) else v


def _iso(v: Any) -> Optional[str]:
    return v.isoformat() if isinstance(v, datetime) else v


def _draft_out(row: dict) -> dict:
    payload = _loads(row.get("payload")) or {}
    out = {**payload, "id": row["id"], "kind": row["kind"],
           "updatedAt": _iso(row["updated_at"])}
    out.setdefault("title", row.get("title") or "")
    return out


class DraftIn(BaseModel):
    kind: str = Field(default="estimate", pattern="^(estimate|folierung)$")
    title: str = Field(default="", max_length=200)
    # The whole entry as calcDrafts.js keeps it (title, sub, step, net,
    # payload ...). Stored as given; only its size is bounded (087).
    entry: dict[str, Any] = Field(default_factory=dict)
    updated_at: Optional[datetime] = None


@router.get("/drafts")
async def list_drafts(user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    rows = await pg.fetch(
        "select id, kind, title, payload, updated_at from calc_drafts "
        "where pro_id = $1 and updated_at > now() - make_interval(days => $2) "
        "order by updated_at desc limit $3", pro_id, MAX_AGE_DAYS, MAX_DRAFTS)
    return {"drafts": [_draft_out(r) for r in rows]}


@router.put("/drafts/{draft_id}")
async def put_draft(draft_id: str, body: DraftIn, user: dict = Depends(get_current_user)):
    """Store the draft unless the server already holds a newer copy.

    Answers with the copy that is now stored, so the caller can tell whether
    its change won (`updatedAt` equal to what it sent) or another device's
    did.
    """
    if not re.match(DRAFT_ID, draft_id):
        raise HTTPException(400, "invalid draft id")
    pro_id = await require_pro_id(user)
    # A new draft is a new Kalkulation; saving one that exists is not.
    new = not await pg.fetchval("select 1 from calc_drafts where pro_id = $1 and id = $2 "
                                "and updated_at > now() - make_interval(days => $3)",
                                pro_id, draft_id, MAX_AGE_DAYS)
    async with plan_guard.creating(user, pro_id, "kalkulationen" if new else None):
        return await _store_draft(pro_id, draft_id, body)


async def _store_draft(pro_id: str, draft_id: str, body: DraftIn) -> dict:
    now = datetime.now(timezone.utc)
    stamp = body.updated_at or now
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    stamp = min(stamp, now + CLOCK_SKEW)
    entry = {k: v for k, v in body.entry.items() if k not in ("id", "kind", "updatedAt")}
    payload = json.dumps(entry, ensure_ascii=False)
    if len(payload) > 1_500_000:
        raise HTTPException(413, "draft too large")
    count = await pg.fetchval("select count(*) from calc_drafts where pro_id = $1", pro_id)
    if count >= MAX_DRAFTS and not await pg.fetchval(
            "select 1 from calc_drafts where pro_id = $1 and id = $2", pro_id, draft_id):
        # The oldest goes, as the browser lets a stale draft fall out.
        await pg.execute(
            "delete from calc_drafts where pro_id = $1 and id = (select id from calc_drafts "
            "where pro_id = $1 order by updated_at asc limit 1)", pro_id)
    row = await pg.fetchrow(
        """
        insert into calc_drafts (pro_id, id, kind, title, payload, updated_at)
        values ($1, $2, $3, $4, $5::jsonb, $6)
        on conflict (pro_id, id) do update
           set kind = excluded.kind, title = excluded.title,
               payload = excluded.payload, updated_at = excluded.updated_at
         where calc_drafts.updated_at <= excluded.updated_at
        returning id, kind, title, payload, updated_at
        """, pro_id, draft_id, body.kind, body.title[:200], payload, stamp)
    if row is None:   # the server's copy is newer: hand that back
        row = await pg.fetchrow(
            "select id, kind, title, payload, updated_at from calc_drafts "
            "where pro_id = $1 and id = $2", pro_id, draft_id)
    return _draft_out(row)


@router.delete("/drafts/{draft_id}", status_code=204)
async def delete_draft(draft_id: str, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    await pg.execute("delete from calc_drafts where pro_id = $1 and id = $2", pro_id, draft_id)


# ── packages ─────────────────────────────────────────────────────────────

class PackagePositionIn(BaseModel):
    job_key: str = Field(max_length=80)
    label: Optional[str] = Field(default=None, max_length=60)
    answers: dict[str, Any] = Field(default_factory=dict)
    qty_overrides: dict[str, Any] = Field(default_factory=dict)
    excluded: list[str] = Field(default_factory=list, max_length=40)
    optional_on: list[str] = Field(default_factory=list, max_length=20)
    note: Optional[str] = Field(default=None, max_length=500)


class PackageIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    positions: list[PackagePositionIn] = Field(min_length=1, max_length=40)


def _package_out(row: dict) -> dict:
    return {"id": str(row["id"]), "name": row["name"],
            "positions": _loads(row["positions"]) or [],
            "use_count": row["use_count"], "last_used_at": _iso(row["last_used_at"]),
            "created_at": _iso(row["created_at"])}


@router.get("/packages")
async def list_packages(user: dict = Depends(get_current_user)):
    """Most recently used first ("Zuletzt verwendet"), then newest."""
    pro_id = await require_pro_id(user)
    rows = await pg.fetch(
        "select * from calc_packages where pro_id = $1 "
        "order by last_used_at desc nulls last, created_at desc limit $2",
        pro_id, MAX_PACKAGES)
    return {"packages": [_package_out(r) for r in rows]}


@router.post("/packages", status_code=201)
async def create_package(body: PackageIn, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    unknown = [p.job_key for p in body.positions if not estimator.get_job(p.job_key)]
    if unknown:
        raise HTTPException(400, f"unknown job: {', '.join(unknown)}")
    # Saved packages hold the business's own trades only (migration 091).
    for p in body.positions:
        await trades.require_job(pro_id, p.job_key)
    if await pg.fetchval("select count(*) from calc_packages where pro_id = $1",
                         pro_id) >= MAX_PACKAGES:
        raise HTTPException(409, "Höchstens 100 Pakete. Bitte zuerst eines löschen.")
    positions = [p.model_dump(exclude_none=True) for p in body.positions]
    row = await pg.fetchrow(
        "insert into calc_packages (pro_id, name, positions) values ($1, $2, $3::jsonb) "
        "returning *", pro_id, " ".join(body.name.split()), json.dumps(positions, ensure_ascii=False))
    return _package_out(row)


def _uuid(v: str) -> str:
    try:
        return str(uuid.UUID(v))
    except ValueError as exc:
        raise HTTPException(404, "Package not found") from exc


@router.post("/packages/{package_id}/used")
async def package_used(package_id: str, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    row = await pg.fetchrow(
        "update calc_packages set use_count = use_count + 1, last_used_at = now() "
        "where id = $1::uuid and pro_id = $2 returning *", _uuid(package_id), pro_id)
    if not row:
        raise HTTPException(404, "Package not found")
    return _package_out(row)


@router.delete("/packages/{package_id}", status_code=204)
async def delete_package(package_id: str, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    await pg.execute("delete from calc_packages where id = $1::uuid and pro_id = $2",
                     _uuid(package_id), pro_id)
