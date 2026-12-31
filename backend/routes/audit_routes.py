"""The admin audit trail, read (services/admin_audit, migration 106).

    GET /api/admin/audit             entries, newest first; filters: actor (user id),
                                     action (exact, or a prefix such as "prospect"),
                                     target_type, target_id, from, to (dates, Vienna),
                                     limit, offset
    GET /api/admin/audit/facets      the actors, actions and target types that occur
    GET /api/admin/audit/export.csv  the same filters, as a spreadsheet

Admin only (require_admin). Reading the trail writes nothing to it: it is
the record of changes, and these routes change nothing.
"""
from __future__ import annotations

import csv
import io
import json
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from auth import require_admin
from services import admin_audit, csv_safe

router = APIRouter(prefix="/admin/audit", tags=["admin"])

NOT_READY = "Das Protokoll ist noch nicht eingerichtet (Migration 106 fehlt)."
EXPORT_MAX = 20000


def _date(v: Optional[str], name: str) -> Optional[date]:
    if not v:
        return None
    try:
        return date.fromisoformat(v)
    except ValueError:
        raise HTTPException(422, f"{name}: Datum als JJJJ-MM-TT") from None


async def _ready() -> None:
    from db import pg
    if not await pg.fetchval("select to_regclass('admin_audit') is not null"):
        raise HTTPException(503, NOT_READY)


def _args(actor, action, target_type, target_id, date_from, date_to) -> dict:
    return {"actor": (actor or "").strip() or None, "action": (action or "").strip() or None,
            "target_type": (target_type or "").strip() or None,
            "target_id": (target_id or "").strip() or None,
            "date_from": _date(date_from, "from"), "date_to": _date(date_to, "to")}


@router.get("")
async def list_audit(actor: Optional[str] = Query(default=None, max_length=64),
                     action: Optional[str] = Query(default=None, max_length=120),
                     target_type: Optional[str] = Query(default=None, max_length=60),
                     target_id: Optional[str] = Query(default=None, max_length=120),
                     date_from: Optional[str] = Query(default=None, alias="from", max_length=10),
                     date_to: Optional[str] = Query(default=None, alias="to", max_length=10),
                     limit: int = Query(default=100, ge=1, le=500),
                     offset: int = Query(default=0, ge=0),
                     _: dict = Depends(require_admin)):
    await _ready()
    out = await admin_audit.search(**_args(actor, action, target_type, target_id, date_from, date_to),
                                   limit=limit, offset=offset)
    out["retention_days"] = admin_audit.retention_days()
    return out


@router.get("/facets")
async def audit_facets(_: dict = Depends(require_admin)):
    await _ready()
    return await admin_audit.facets()


@router.get("/export.csv")
async def export_audit(actor: Optional[str] = Query(default=None, max_length=64),
                       action: Optional[str] = Query(default=None, max_length=120),
                       target_type: Optional[str] = Query(default=None, max_length=60),
                       target_id: Optional[str] = Query(default=None, max_length=120),
                       date_from: Optional[str] = Query(default=None, alias="from", max_length=10),
                       date_to: Optional[str] = Query(default=None, alias="to", max_length=10),
                       _: dict = Depends(require_admin)):
    await _ready()
    res = await admin_audit.search(**_args(actor, action, target_type, target_id, date_from, date_to),
                                   limit=EXPORT_MAX, offset=0)
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["Zeit (UTC)", "Wer", "Konto-ID", "Aktion", "Methode", "Route",
                "Ziel", "Ziel-ID", "Details", "IP (Hash)"])
    for e in res["entries"]:
        w.writerow(csv_safe.row([
            e["created_at"].isoformat() if e.get("created_at") else "",
            e.get("actor_name") or e.get("actor_email") or "",
            e.get("actor_id") or "", e.get("action") or "", e.get("method") or "",
            e.get("route") or "", e.get("target_type") or "", e.get("target_id") or "",
            json.dumps(e.get("details") or {}, ensure_ascii=False, sort_keys=True),
            e.get("ip_hash") or ""]))
    name = f"admin-protokoll-{date.today().isoformat()}.csv"
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}"',
                             "Cache-Control": "no-store"})
