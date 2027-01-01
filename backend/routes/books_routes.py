"""Bookkeeping safety endpoints (go-live Wave 3, package W3-BOOKS).

    GET  /api/tax/period-locks                     active locks and history
    POST /api/tax/period-locks                     close a month or quarter
    POST /api/tax/period-locks/{lock_id}/unlock    open it again (confirmed,
                                                   with a reason; logged)
    GET  /api/tax/expenses/{expense_id}/history    the "Verlauf" of an expense
    GET  /api/tax/expenses-deleted                 deleted expenses (tombstones)
    GET  /api/tax/exports/accountant               one period for the accountant:
                                                   the ZIP stored, answered with a
                                                   short-lived signed link
    GET  /api/tax/exports/accountant.zip           the same ZIP as the response
                                                   body (local use, small periods)

Everything is scoped to the caller's business (require_pro_id). See
repositories/books.py for the rules and services/accountant_export.py for
the ZIP's layout.
"""
from __future__ import annotations

import logging
import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field

from auth import get_current_user
from db import pg
from repositories import books
from routes._pro import require_pro_id

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tax", tags=["tax"])

# A year of a busy business stays well inside this; more than that is a
# request to split the period, not to hold a few thousand PDFs in memory.
MAX_DOCUMENTS = 1500

# The export runs inside one function invocation (vercel.json: 60 s). The
# files are fetched a few at a time, and the whole export is refused with a
# request for a shorter period once they pass the size or the time below:
# the ZIP must fit the documents bucket (20 MB, migration 008) and leave
# time to compute the sums, zip and store it.
FETCH_CONCURRENCY = 6
MAX_ZIP_BYTES = 18 * 1024 * 1024
FETCH_SECONDS = 35.0
# The signed link lives this long; an export is a download, not a share.
LINK_SECONDS = 15 * 60
# Older stored exports of the business are removed when a new one is made.
KEEP_EXPORTS_SECONDS = 60 * 60
# What a function may answer as its body on Vercel (4.5 MB, minus room).
DIRECT_BODY_LIMIT = 4 * 1024 * 1024


class LockIn(BaseModel):
    kind: Literal["month", "quarter"]
    year: int = Field(ge=2000, le=2100)
    # Month 1-12 or quarter 1-4, by `kind`.
    number: int = Field(ge=1, le=12)
    note: Optional[str] = Field(default=None, max_length=500)


class UnlockIn(BaseModel):
    # The explicit "yes, open this closed period again".
    confirm: bool = False
    reason: str = Field(default="", max_length=500)


async def _country(pro_id: str) -> str:
    from repositories import tax
    return await tax.pro_country(pro_id)


@router.get("/period-locks")
async def list_locks(user: dict = Depends(get_current_user)):
    return await books.list_locks(await require_pro_id(user))


@router.post("/period-locks", status_code=201)
async def lock_period(body: LockIn, user: dict = Depends(get_current_user)):
    """Close a month or a quarter that has ended. From then on no invoice,
    credit note, payment or expense dated in it can be written."""
    from services import local_time
    pro_id = await require_pro_id(user)
    try:
        return await books.lock(pro_id, kind=body.kind, year=body.year, number=body.number,
                                note=body.note, user_id=user.get("id"),
                                today=local_time.today(await _country(pro_id)))
    except ValueError as exc:
        raise HTTPException(409 if "bereits" in str(exc) else 400, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc


@router.post("/period-locks/{lock_id}/unlock")
async def unlock_period(lock_id: str, body: UnlockIn, user: dict = Depends(get_current_user)):
    """Open a closed period again. Needs `confirm: true` and a reason, both
    kept with the lock and in the audit log."""
    pro_id = await require_pro_id(user)
    if not body.confirm:
        raise HTTPException(400, "Bitte bestätigen Sie, dass der Zeitraum wieder geöffnet "
                                 "werden soll.")
    if len(body.reason.strip()) < 3:
        raise HTTPException(400, "Bitte geben Sie einen Grund für das Entsperren an.")
    try:
        return await books.unlock(pro_id, lock_id, reason=body.reason, user_id=user.get("id"))
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/expenses/{expense_id}/history")
async def expense_history(expense_id: str, user: dict = Depends(get_current_user)):
    rows = await books.expense_history(await require_pro_id(user), expense_id)
    if rows is None:
        raise HTTPException(404, "Expense not found")
    return {"history": rows}


@router.get("/expenses-deleted")
async def deleted_expenses(year: Optional[int] = None, user: dict = Depends(get_current_user)):
    return {"deleted": await books.deleted_expenses(await require_pro_id(user), year)}


def _period(year: int, month: Optional[int], quarter: Optional[int]):
    if month and quarter:
        raise HTTPException(400, "Bitte entweder einen Monat oder ein Quartal wählen.")
    if month:
        start, end = books.bounds("month", year, month)
        return start, end, f"{month:02d}/{year}", f"{year}-{month:02d}"
    if quarter:
        start, end = books.bounds("quarter", year, quarter)
        return start, end, f"Q{quarter}/{year}", f"{year}-Q{quarter}"
    from datetime import date
    return date(year, 1, 1), date(year + 1, 1, 1), str(year), str(year)


async def _build_accountant_zip(user: dict, year: int, month: Optional[int],
                                quarter: Optional[int]) -> tuple[str, bytes, str]:
    """(business id, ZIP bytes, file name) of one period for the
    Steuerberater: archived invoice PDFs, receipts and CSV journals in a
    generic, documented format, and the BMD or RZL import files once an
    Austrian business has set them up."""
    from repositories import fibu_at as fibu
    from repositories import invoices as inv_repo
    from repositories import tax
    from services import accountant_export as ax
    from services import invoice_archive as archive
    from services import storage

    pro_id = await require_pro_id(user)
    start, end, label, slug = _period(year, month, quarter)
    records = await books.export_records(pro_id, start, end)
    if len(records["invoices"]) + len(records["expenses"]) > MAX_DOCUMENTS:
        raise HTTPException(422, "Zu viele Belege für einen Export. Bitte einen kürzeren "
                                 "Zeitraum (Quartal oder Monat) wählen.")

    async def invoice_pdf(row: dict) -> bytes:
        inv = await inv_repo.get(pro_id, str(row["id"]))
        if not inv:
            raise LookupError("invoice not found")
        data, _ = await archive.document(inv, "pdf", archive.pdf_renderer(inv),
                                         user_id=user.get("id"))
        return data

    async def receipt(e: dict) -> bytes:
        bucket, key = storage.normalize_ref(e["storage_ref"], pro_id=pro_id)
        return await storage.download(bucket, key)

    jobs = [(f"i:{row['id']}", (lambda row=row: invoice_pdf(row))) for row in records["invoices"]]
    jobs += [(f"e:{e['id']}", (lambda e=e: receipt(e)))
             for e in records["expenses"] if e.get("storage_ref")]
    try:
        got, failed = await ax.gather_files(
            jobs, period_label=label, concurrency=FETCH_CONCURRENCY,
            max_bytes=MAX_ZIP_BYTES, seconds=FETCH_SECONDS)
    except ax.ExportTooLarge as exc:
        raise HTTPException(422, exc.message) from exc

    used: set[str] = set()
    pdfs: dict[str, tuple[str, bytes]] = {}
    missing_pdfs: list[str] = []
    for row in records["invoices"]:
        key = f"i:{row['id']}"
        if key in got:
            pdfs[str(row["id"])] = (ax.pdf_name(row, used), got[key])
        else:
            logger.warning("accountant export: invoice %s has no PDF (%s)",
                           row.get("invoice_number"), type(failed.get(key)).__name__)
            missing_pdfs.append(row.get("invoice_number") or str(row["id"]))

    used = set()
    receipts: dict[str, tuple[str, bytes]] = {}
    missing_receipts: list[str] = []
    for e in records["expenses"]:
        if not e.get("storage_ref"):
            continue
        key = f"e:{e['id']}"
        if key in got:
            receipts[str(e["id"])] = (ax.receipt_name(e, used), got[key])
        else:
            logger.warning("accountant export: receipt of expense %s not available", e["id"])
            missing_receipts.append(f"{ax.de_date(e['expense_date'])} "
                                    f"{e.get('vendor') or ''} ({str(e['id'])[:8]})".strip())

    q = {"month": month} if month else ({"quarter": quarter} if quarter else {})
    ust = await tax.ust_va(pro_id, year, **q)
    income = await tax._income(pro_id, start, end)
    pro = await pg.fetchrow(
        "select business_name, is_kleinunternehmer from pro_profiles where id = $1",
        pro_id) or {}
    import_files, import_notes = await fibu.build_all(pro_id, start, end, slug, records=records)
    text = ax.readme(
        business=pro.get("business_name") or "", period_label=label, start=start,
        end_incl=end - timedelta(days=1), generated=datetime.now(timezone.utc),
        locks=await books.period_lock_state(pro_id, start, end),
        missing_pdfs=missing_pdfs, missing_receipts=missing_receipts,
        kleinunternehmer=bool(pro.get("is_kleinunternehmer")),
        import_files=list(import_files), import_notes=import_notes)
    data = ax.build_zip(records=records, summary=ax.totals(records, ust, income),
                        pdfs=pdfs, receipts=receipts, readme_text=text,
                        import_files=import_files)
    if len(data) > MAX_ZIP_BYTES:
        raise HTTPException(422, ax.too_large_message(label, MAX_ZIP_BYTES))
    return pro_id, data, f"Buchhaltung-{slug}.zip"


async def _drop_old_exports(pro_id: str) -> None:
    """Remove this business's stored exports older than an hour. Best
    effort: a failed clean-up must not fail the export."""
    from services import storage
    prefix = f"{pro_id}/exports"
    try:
        keys = await storage.list_keys(storage.BUCKET_DOCUMENTS, prefix)
        cutoff = int(time.time()) - KEEP_EXPORTS_SECONDS
        old = []
        for k in keys:
            stamp = k.rsplit("/", 1)[-1].split("-", 1)[0]
            if stamp.isdigit() and int(stamp) < cutoff:
                old.append(k)
        if old:
            await storage.delete_keys(storage.BUCKET_DOCUMENTS, old)
    except Exception:  # noqa: BLE001
        logger.warning("accountant export: old exports not cleaned up", exc_info=True)


@router.get("/exports/accountant")
async def accountant_export_link(year: int = Query(ge=2000, le=2100),
                                 month: Optional[int] = Query(default=None, ge=1, le=12),
                                 quarter: Optional[int] = Query(default=None, ge=1, le=4),
                                 user: dict = Depends(get_current_user)):
    """Build the period's ZIP, store it in the documents bucket under the
    business's own prefix and answer with a signed link that lives
    LINK_SECONDS. A function answer is capped at a few megabytes; a month
    of receipt photos is not, so the file never goes through the response.
    503 {code: storage_unavailable} where no storage is configured (a
    local setup): the client then asks for accountant.zip directly."""
    from services import storage
    if not storage.is_configured():
        raise HTTPException(503, {"code": "storage_unavailable",
                                  "message": "Die Dateiablage ist hier nicht eingerichtet."})
    pro_id, data, filename = await _build_accountant_zip(user, year, month, quarter)
    await _drop_old_exports(pro_id)
    key = f"{pro_id}/exports/{int(time.time())}-{uuid.uuid4().hex}.zip"
    try:
        await storage.upload(storage.BUCKET_DOCUMENTS, key, data,
                             content_type="application/zip", server=True)
        url = await storage.signed_url(storage.BUCKET_DOCUMENTS, key, LINK_SECONDS)
    except storage.StorageError as exc:
        logger.warning("accountant export: storing the ZIP failed: %s", exc)
        raise HTTPException(502, "Der Export konnte nicht abgelegt werden. Bitte in einer "
                                 "Minute noch einmal versuchen.") from exc
    sep = "&" if "?" in url else "?"
    return {"url": f"{url}{sep}download={quote(filename)}", "filename": filename,
            "size": len(data), "expires_in": LINK_SECONDS}


@router.get("/exports/accountant.zip")
async def accountant_zip(year: int = Query(ge=2000, le=2100),
                         month: Optional[int] = Query(default=None, ge=1, le=12),
                         quarter: Optional[int] = Query(default=None, ge=1, le=4),
                         user: dict = Depends(get_current_user)):
    """The same ZIP as the response body. On Vercel only while it fits a
    function's answer; above that the link route is the way."""
    _, data, filename = await _build_accountant_zip(user, year, month, quarter)
    if os.environ.get("VERCEL") and len(data) > DIRECT_BODY_LIMIT:
        raise HTTPException(413, "Der Export ist für den direkten Download zu groß. Bitte "
                                 "den Export über den Link verwenden (Steuer-Werkzeuge, "
                                 "Export für die Steuerberatung).")
    return Response(
        content=data, media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'})
