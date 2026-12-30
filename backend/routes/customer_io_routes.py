"""Customer CSV import and export (W3-DATA, "Datenübernahme").

    GET  /api/customers/export.csv       every customer, Excel-safe
    POST /api/customers/import/preview   read the file, suggest or apply a
                                         column mapping, dry run: what would
                                         be created, merged, skipped, refused
    POST /api/customers/import           the same analysis, then all writes
                                         in one transaction

Both POSTs take the file again (multipart `file`) with `mapping` (JSON list,
one field or null per column), `on_duplicate` (skip | merge) and optionally
`row_actions` (JSON object {row: create|merge|skip}). Nothing is kept on the
server between the two calls, so the import writes exactly what the file
says at that moment and is checked against the customers as they are then.

Mounted before routes.customer_routes (api/index.py), so /customers/export.csv
is not read as a customer id. Every query is scoped by the caller's pro_id.
Neither POST is on plan_guard's never-limited list: a business whose plan
ended may export, but not import.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from auth import get_current_user
from db import pg
from repositories import customers as repo
from routes._pro import require_pro_id
from services import customer_import as ci

router = APIRouter(prefix="/customers", tags=["customers"])

CREATE_BATCH = 500
EXISTING_COLUMNS = ("id, name, company_name, contact_person, email::text as email, phone, "
                    "address, postal_code, city, country, vat_id, notes, tags")


@router.get("/export.csv")
async def export_csv(user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    rows = await pg.fetch(
        "select name, company_name, contact_person, type::text as type, email::text as email, "
        "phone, address, postal_code, city, country, vat_id, notes, tags, created_at "
        "from customers where pro_id = $1 and deleted_at is null order by name, created_at",
        pro_id)
    body = ci.to_csv(ci.export_rows(rows))
    stamp = datetime.now().strftime("%Y-%m-%d")
    return Response(content=body, media_type="text/csv; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="kunden-{stamp}.csv"',
        "Cache-Control": "no-store"})


async def _read(file: UploadFile) -> bytes:
    raw = await file.read(ci.MAX_BYTES + 1)
    if len(raw) > ci.MAX_BYTES:
        raise HTTPException(413, f"Die Datei ist größer als {ci.MAX_BYTES // (1024 * 1024)} MB.")
    return raw


def _json(value: Optional[str], what: str, kind):
    if value in (None, ""):
        return None
    try:
        out = json.loads(value)
    except ValueError:
        raise HTTPException(400, f"{what} ist kein gültiges JSON.")
    if not isinstance(out, kind):
        raise HTTPException(400, f"{what} hat die falsche Form.")
    return out


def _row_actions(value: Optional[str]) -> dict:
    raw = _json(value, "row_actions", dict) or {}
    out = {}
    for k, v in raw.items():
        try:
            n = int(k)
        except (TypeError, ValueError):
            raise HTTPException(400, "row_actions: Zeilennummern erwartet.")
        if v not in ci.ACTIONS:
            raise HTTPException(400, f"row_actions: unbekannte Aktion {v!r}.")
        out[n] = v
    return out


async def _analyse(pro_id: str, raw: bytes, mapping_json: Optional[str], on_duplicate: str,
                   row_actions_json: Optional[str]) -> tuple[dict, list[Optional[str]], list[dict]]:
    if on_duplicate not in ("skip", "merge"):
        raise HTTPException(400, "on_duplicate: skip oder merge.")
    try:
        parsed = ci.parse(raw)
        mapping = _json(mapping_json, "mapping", list)
        mapping = (ci.check_mapping(mapping, len(parsed["headers"])) if mapping is not None
                   else ci.suggest_mapping(parsed["headers"]))
    except ci.ImportError_ as exc:
        raise HTTPException(422, str(exc))
    items: list[dict] = []
    if any(m in ("name", "company_name", "first_name", "last_name") for m in mapping):
        existing = await pg.fetch(
            f"select {EXISTING_COLUMNS} from customers where pro_id = $1 and deleted_at is null "
            "order by created_at", pro_id)
        items = ci.classify(parsed["rows"], mapping, await repo.pro_country(pro_id), existing,
                            on_duplicate, _row_actions(row_actions_json))
    return parsed, mapping, items


def _public_item(it: dict) -> dict:
    return {k: it[k] for k in ("row", "action", "record", "errors", "warnings", "match",
                               "reasons", "conflicts", "patch", "file_duplicate_of",
                               "strict", "needs_choice", "name_differs", "identity_conflicts")}


@router.post("/import/preview")
async def import_preview(file: UploadFile = File(...), mapping: Optional[str] = Form(None),
                         on_duplicate: str = Form("skip"), row_actions: Optional[str] = Form(None),
                         user: dict = Depends(get_current_user)):
    """Dry run. Writes nothing."""
    pro_id = await require_pro_id(user)
    parsed, mapping_used, items = await _analyse(pro_id, await _read(file), mapping,
                                                  on_duplicate, row_actions)
    # The rows that need a look first (refused, duplicates, in-file
    # repeats, warnings, and every row the pro chose for, whatever it is
    # now), then the plain new ones, up to DETAIL_ROWS; the summary always
    # counts every row. A chosen row stays in the list so the choice can
    # be seen and taken back.
    ordered = ci.preview_order(items, set(_row_actions(row_actions)))
    return {
        "encoding": parsed["encoding"],
        "separator": {";": "semicolon", ",": "comma", "\t": "tab"}[parsed["separator"]],
        "headers": parsed["headers"],
        "mapping": mapping_used,
        "fields": list(ci.FIELDS),
        "sample": parsed["rows"][:ci.SAMPLE_ROWS],
        "mapped": bool(items),
        "summary": ci.summary(items),
        "rows": [_public_item(it) for it in ordered[:ci.DETAIL_ROWS]],
        "limits": {"max_bytes": ci.MAX_BYTES, "max_rows": ci.MAX_ROWS},
    }


@router.post("/import")
async def import_commit(file: UploadFile = File(...), mapping: str = Form(...),
                        on_duplicate: str = Form("skip"), row_actions: Optional[str] = Form(None),
                        user: dict = Depends(get_current_user)):
    """Import in one transaction: every row is written, or none is."""
    pro_id = await require_pro_id(user)
    raw = await _read(file)
    async with pg.bound_transaction():
        # One import per business at a time; a second waits and then sees
        # the first one's customers as existing.
        await pg.execute("select pg_advisory_xact_lock(hashtext($1))", f"customer-import:{pro_id}")
        _, _, items = await _analyse(pro_id, raw, mapping, on_duplicate, row_actions)
        if not items:
            raise HTTPException(422, "Bitte eine Spalte als Name, Nachname oder Firma zuordnen.")
        # New customers in batches (one round trip per batch, not per row),
        # then the merges, which are few and each checked.
        created = 0
        news = [it["record"] for it in items if it["action"] == "create"]
        for i in range(0, len(news), CREATE_BATCH):
            created += await repo.create_many(pro_id, news[i:i + CREATE_BATCH])
        merged = 0
        for it in items:
            if it["action"] == "merge" and it["patch"]:
                done = await repo.update(pro_id, it["match"]["id"], it["patch"])
                if not done:
                    raise HTTPException(409, "Ein Kunde hat sich während des Imports geändert. "
                                             "Bitte erneut versuchen.")
                merged += 1
    s = ci.summary(items)
    return {"created": created, "merged": merged,
            "unchanged": s["merge"] - merged, "skipped": s["skip"], "invalid": s["invalid"],
            "summary": s}
