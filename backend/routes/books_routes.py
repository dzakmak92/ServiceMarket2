"""Bookkeeping safety endpoints (go-live Wave 3, package W3-BOOKS).

    GET  /api/tax/period-locks                     active locks and history
    POST /api/tax/period-locks                     close a month or quarter
    POST /api/tax/period-locks/{lock_id}/unlock    open it again (confirmed,
                                                   with a reason; logged)
    GET  /api/tax/expenses/{expense_id}/history    the "Verlauf" of an expense
    GET  /api/tax/expenses-deleted                 deleted expenses (tombstones)
    GET  /api/tax/exports/accountant.zip           one period for the accountant

Everything is scoped to the caller's business (require_pro_id). See
repositories/books.py for the rules and services/accountant_export.py for
the ZIP's layout.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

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


@router.get("/exports/accountant.zip")
async def accountant_zip(year: int = Query(ge=2000, le=2100),
                         month: Optional[int] = Query(default=None, ge=1, le=12),
                         quarter: Optional[int] = Query(default=None, ge=1, le=4),
                         user: dict = Depends(get_current_user)):
    """One period for the Steuerberater: archived invoice PDFs, receipts and
    CSV journals in a generic, documented format (not BMD, RZL or DATEV)."""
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

    used: set[str] = set()
    pdfs: dict[str, tuple[str, bytes]] = {}
    missing_pdfs: list[str] = []
    for row in records["invoices"]:
        inv = await inv_repo.get(pro_id, str(row["id"]))
        if not inv:
            continue
        try:
            data, _ = await archive.document(inv, "pdf", archive.pdf_renderer(inv),
                                             user_id=user.get("id"))
        except Exception:  # noqa: BLE001 - one broken PDF must not lose the whole export
            logger.exception("accountant export: invoice %s has no PDF", row.get("invoice_number"))
            missing_pdfs.append(row.get("invoice_number") or str(row["id"]))
            continue
        pdfs[str(row["id"])] = (ax.pdf_name(row, used), data)

    used = set()
    receipts: dict[str, tuple[str, bytes]] = {}
    missing_receipts: list[str] = []
    for e in records["expenses"]:
        ref = e.get("storage_ref")
        if not ref:
            continue
        try:
            bucket, key = storage.normalize_ref(ref, pro_id=pro_id)
            data = await storage.download(bucket, key)
        except Exception:  # noqa: BLE001 - listed as missing, the rest goes out
            logger.warning("accountant export: receipt of expense %s not available", e["id"])
            missing_receipts.append(f"{ax.de_date(e['expense_date'])} "
                                    f"{e.get('vendor') or ''} ({str(e['id'])[:8]})".strip())
            continue
        receipts[str(e["id"])] = (ax.receipt_name(e, used), data)

    q = {"month": month} if month else ({"quarter": quarter} if quarter else {})
    ust = await tax.ust_va(pro_id, year, **q)
    income = await tax._income(pro_id, start, end)
    pro = await pg.fetchrow(
        "select business_name, is_kleinunternehmer from pro_profiles where id = $1",
        pro_id) or {}
    text = ax.readme(
        business=pro.get("business_name") or "", period_label=label, start=start,
        end_incl=end - timedelta(days=1), generated=datetime.now(timezone.utc),
        locks=await books.period_lock_state(pro_id, start, end),
        missing_pdfs=missing_pdfs, missing_receipts=missing_receipts,
        kleinunternehmer=bool(pro.get("is_kleinunternehmer")))
    body = ax.build_zip(records=records, summary=ax.totals(records, ust, income),
                        pdfs=pdfs, receipts=receipts, readme_text=text)
    return Response(
        content=body, media_type="application/zip",
        headers={"Content-Disposition":
                 f'attachment; filename="Buchhaltung-{slug}.zip"'})
