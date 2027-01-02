"""Invoice endpoints (Postgres).

Mounted at /api/invoices. The legacy /api/pro-invoices routes stay live until
the MongoDB import has run and been verified; both can coexist because they
serve different stores and different prefixes.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

import uuid
import zipfile

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from auth import get_current_user
from db import pg
from repositories import invoices as repo
from services import tax_rules
from services import plan_guard
from routes._pro import require_pro_id
from services import invoice_archive as archive
from services import data_export

router = APIRouter(prefix="/invoices", tags=["invoices"])

# A whole year of invoices is a legitimate export; a whole account is a way
# to make the server render PDFs until it falls over.
MAX_EXPORT = 500


class InvoiceLineIn(BaseModel):
    position: Optional[int] = None
    kind: str = Field(default="labor", pattern="^(labor|material|travel|other)$")
    description: str = Field(min_length=1, max_length=300)
    # Bounded. Both were unconstrained floats, so a quantity of -5 produced a
    # quote totalling -468.00 which the list rendered and the Send button was
    # happy to mail to a customer. The upper bound is the numeric(12,2)
    # column: 999999999 x 100 overflowed it and surfaced as a bare 500 with
    # an English message inside a German UI.
    qty: float = Field(default=1, ge=0, le=1_000_000)
    unit: str = "pcs"
    unit_price: float = Field(default=0, ge=0, le=10_000_000)
    discount_pct: float = Field(default=0, ge=0, le=100)
    # Constrained to the values the Postgres enum actually has. It was a free
    # string, so `tax_treatment: "reverse_charge_13b"` — or a typo — was
    # accepted, silently resolved to `standard`, and billed at 20 %.
    tax_treatment: Optional[str] = Field(
        default=None,
        pattern="^(standard|reduced|reduced_alt|zero|kleinunternehmer"
                "|reverse_charge_13b|intra_eu|export)$")
    vat_rate: Optional[float] = Field(default=None, ge=0, le=100)
    # Declared so an edit keeps the audit link back to the quote line or the
    # change order the position came from. Pydantic drops what it has not been
    # told about, so a PUT that replaced the lines was severing it.
    source_quote_line_id: Optional[str] = None
    source_change_order_id: Optional[str] = None


class InvoiceIn(BaseModel):
    job_id: Optional[str] = None
    customer_id: Optional[str] = None
    type: str = Field(default="standard", pattern="^(standard|abschlag|schluss)$")
    service_date_start: Optional[date] = None
    service_date_end: Optional[date] = None
    payment_terms_days: int = Field(default=14, ge=0, le=180)
    note: Optional[str] = None
    lines: list[InvoiceLineIn] = []


class LinesIn(BaseModel):
    lines: list[InvoiceLineIn]


class InvoicePatch(BaseModel):
    """A draft's header. Unset fields stay as they are; null clears one."""
    service_date_start: Optional[date] = None
    service_date_end: Optional[date] = None
    payment_terms_days: Optional[int] = Field(default=None, ge=0, le=180)
    note: Optional[str] = Field(default=None, max_length=2000)


class IssueIn(BaseModel):
    service_date_start: Optional[date] = None
    service_date_end: Optional[date] = None
    payment_terms_days: Optional[int] = Field(default=None, ge=0, le=180)
    # The pro's explicit "yes, a further invoice" on a job that already has
    # its invoice. Without it that is refused with 409 job_already_invoiced.
    confirm_additional: bool = False


class StornoIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class PaymentIn(BaseModel):
    # Positive and bounded. It was a bare float, so -500 and 10^9 were both
    # accepted and booked as income; the repository also caps it at what is
    # still open.
    amount: float = Field(gt=0, le=10_000_000)
    method: str = Field(default="transfer",
                        pattern="^(transfer|card|sepa|sofort|cash|other)$")
    paid_on: Optional[date] = None
    reference: Optional[str] = None
    note: Optional[str] = None
    # Austrian Belegerteilungspflicht: a cash payment still owes the customer
    # a receipt. From 1 Oct 2026 a digital Beleg counts the same as paper.
    beleg_ref: Optional[str] = None


class RefundIn(BaseModel):
    """Money paid back to the customer on a cancelled invoice. A positive
    figure; it is booked as a negative payment."""
    amount: float = Field(gt=0, le=10_000_000)
    method: str = Field(default="transfer",
                        pattern="^(transfer|card|sepa|sofort|cash|other)$")
    paid_on: Optional[date] = None
    reference: Optional[str] = Field(default=None, max_length=200)
    note: Optional[str] = Field(default=None, max_length=500)


def _lines(items) -> list[dict]:
    return [i.model_dump(exclude_none=True) for i in (items or [])]


@router.get("")
async def list_invoices(status: Optional[str] = None, payment_state: Optional[str] = None,
                        job_id: Optional[str] = None, customer_id: Optional[str] = None,
                        type: Optional[str] = Query(
                            default=None, pattern="^(standard|abschlag|schluss|storno)$"),
                        q: Optional[str] = None,
                        year: Optional[int] = None,
                        month: Optional[int] = Query(default=None, ge=1, le=12),
                        sort_by: str = Query(default="date"),
                        order: str = Query(default="desc", pattern="^(asc|desc)$"),
                        page: Optional[int] = Query(default=None, ge=1),
                        per_page: Optional[int] = Query(default=None, ge=1, le=200),
                        limit: int = Query(default=50, le=200), offset: int = 0,
                        user: dict = Depends(get_current_user)):
    """The invoice list.

    `page`/`per_page` are accepted alongside `limit`/`offset` because that is
    what the screen sends. Dropping them meant the pager moved and the list
    did not.
    """
    pro_id = await require_pro_id(user)
    if per_page:
        limit = per_page
        offset = (page - 1) * per_page if page else offset
    return await repo.list_for_pro(pro_id, status=status, payment_state=payment_state,
                                   job_id=job_id, customer_id=customer_id,
                                   type=type, q=q, year=year, month=month,
                                   sort_by=sort_by, order=order,
                                   limit=limit, offset=offset)


@router.get("/overdue")
async def overdue(user: dict = Depends(get_current_user)):
    """Feeds the dunning ladder. Needs no PSP — a reminder carrying the
    existing GiroCode PDF is already actionable."""
    rows = await repo.overdue_for_pro(await require_pro_id(user))
    return {"invoices": rows,
            "outstanding": sum((Decimal(str(r["outstanding"] or 0)) for r in rows), Decimal(0))}


class ReminderIn(BaseModel):
    level: str = Field(pattern="^(reminder|first|second)$")
    channel: str = Field(default="other", pattern="^(copy|email|phone|letter|other)$")
    note: Optional[str] = Field(default=None, max_length=500)


@router.get("/{invoice_id}/reminders")
async def reminders(invoice_id: str, user: dict = Depends(get_current_user)):
    return {"reminders": await repo.list_reminders(await require_pro_id(user), invoice_id)}


@router.post("/{invoice_id}/reminders", status_code=201)
async def add_reminder(invoice_id: str, body: ReminderIn,
                       user: dict = Depends(get_current_user)):
    """Record a payment reminder as sent. The dunning screen calls this only
    on "Als gesendet markieren": copying or opening the mail is a preview,
    and recording it there escalated the ladder on every click. Refused
    (409) when it would skip a level or escalate before the last text's
    deadline."""
    try:
        rows = await repo.record_reminder(await require_pro_id(user), invoice_id,
                                          level=body.level, channel=body.channel,
                                          note=body.note)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))
    return {"reminders": rows}


@router.delete("/{invoice_id}/reminders/{reminder_id}")
async def remove_reminder(invoice_id: str, reminder_id: str,
                          user: dict = Depends(get_current_user)):
    """Undo "Als gesendet markieren" on the same day it was pressed."""
    try:
        uuid.UUID(invoice_id)
        uuid.UUID(reminder_id)
    except ValueError:
        raise HTTPException(404, "Reminder not found")
    try:
        rows = await repo.delete_reminder(await require_pro_id(user), invoice_id, reminder_id)
    except LookupError as e:
        raise HTTPException(404, str(e))
    return {"reminders": rows}


@router.post("", status_code=201)
async def create_invoice(body: InvoiceIn, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    data = body.model_dump(exclude={"lines", "type"}, exclude_none=True)
    try:
        async with plan_guard.creating(user, pro_id, "rechnungen"):
            inv = await repo.create_draft(pro_id, invoice_type=body.type,
                                          lines=_lines(body.lines), **data)
    except LookupError as exc:
        # A customer_id or job_id belonging to another business — answered the
        # same way a nonexistent one is, so the 404 discloses nothing.
        raise HTTPException(404, str(exc)) from exc
    except tax_rules.TreatmentRefused as exc:
        # A tax treatment the customer's country and status cannot support.
        # The quote route already answered this with a 400; here it escaped as
        # a bare 500, so the pro was told "Internal Server Error" about a
        # decision they can actually correct.
        raise HTTPException(400, str(exc)) from exc
    return await repo.get(pro_id, str(inv["id"]))


@router.get("/stats")
async def stats(year: Optional[int] = None, user: dict = Depends(get_current_user)):
    """Headline figures for the invoice list.

    Declared before /{invoice_id} — FastAPI matches in declaration order, and
    the dynamic route would otherwise swallow "stats" and try to read it as an
    id.

    Gross, not net: these sit next to a bank balance, and a tradesperson
    reconciles against what actually arrives.

    Issued revenue counts every euro once (gross_total − prior_payments_gross, the rule revenue.csv uses too): a
    Schlussrechnung by its Restbetrag, because its gross_total restates the
    whole job including the Abschläge already counted on their own. The
    Storno of one mirrors it. Summing gross_total counted each Abschlag twice
    on every job billed in stages.
    """
    pro_id = await require_pro_id(user)
    row = await pg.fetchrow(
        """
        with scope as (
          -- `issued`: what this document adds to revenue. A Storno mirrors
          -- the one it cancels, read from that one: a Storno of a
          -- Schlussrechnung issued before its deduction was reversed carries
          -- none of its own (the USt-VA mirrors the original as well).
          select i.*,
                 case when i.type = 'storno' and o.id is not null
                      then -(o.gross_total - o.prior_payments_gross)
                      else i.gross_total - i.prior_payments_gross end as issued
            from invoices i
            left join invoices o on o.id = i.storno_of_id
           where i.pro_id = $1
             and i.status <> 'draft'
             and extract(year from i.issue_date) = coalesce($2, extract(year from current_date))
        )
        select
          coalesce(sum(issued), 0)                                        as issued_brutto,
          count(*)                                                        as issued_count,
          coalesce(sum(paid_total), 0)                                    as paid_brutto,
          count(*) filter (where payment_state = 'paid')                  as paid_count,
          coalesce(sum(issued) filter (
            where date_trunc('month', issue_date) = date_trunc('month', current_date)
          ), 0)                                                           as this_month_brutto
        from scope
        """,
        pro_id, year,
    )
    out = {k: float(v) if isinstance(v, Decimal) else v for k, v in (row or {}).items()}
    # Receivables: what is still owed, by the one definition Werkzeuge uses
    # too (repo.RECEIVABLE_SQL). A cancelled invoice and the credit note that
    # cancelled it are both out. Over every year unless a year is chosen —
    # an unpaid invoice from last December is still owed in January.
    owed = await repo.receivables(pro_id, year=year)
    out["pending_brutto"] = float(owed["gross"])
    out["pending_count"] = owed["count"]
    return out


@router.get("/cashflow")
async def cashflow(user: dict = Depends(get_current_user)):
    """Expected receipts by due date over the next twelve weeks.

    Keyed off what is still outstanding rather than what was invoiced, so an
    invoice already paid early stops occupying a future week it will not
    actually land in.
    """
    pro_id = await require_pro_id(user)
    rows = await pg.fetch(
        """
        with weeks as (
          select generate_series(
                   date_trunc('week', current_date),
                   date_trunc('week', current_date) + interval '11 weeks',
                   interval '1 week')::date as week_start
        )
        select w.week_start,
               coalesce(sum(i.outstanding), 0) as amount
          from weeks w
          left join invoices i
            on i.pro_id = $1
           and i.status <> 'draft'
           -- A cancelled invoice keeps its outstanding figure (the Storno is a
           -- separate row), so without this it was forecast as money coming in.
           and i.cancelled_at is null and i.type <> 'storno'
           and i.outstanding > 0
           and date_trunc('week', i.due_date) = w.week_start
         group by w.week_start
         order by w.week_start
        """,
        pro_id,
    )
    overdue = await pg.fetchval(
        "select coalesce(sum(outstanding), 0) from invoices "
        "where pro_id = $1 and status <> 'draft' and outstanding > 0 "
        "and cancelled_at is null and type <> 'storno' "
        "and due_date < current_date",
        pro_id,
    )
    return {
        "weeks": [{"label": r["week_start"].strftime("%d.%m"),
                   "amount": float(r["amount"])} for r in rows],
        "overdue": float(overdue or 0),
    }


# Mounted above the /{invoice_id} routes on purpose: "export.zip" would
# otherwise be captured as an invoice id and answered with a 404.
@router.get("/export.zip")
async def export_zip(year: Optional[int] = None,
                     month: Optional[int] = Query(default=None, ge=1, le=12),
                     payment_status: Optional[str] = None,
                     status: Optional[str] = None,
                     user: dict = Depends(get_current_user)):
    """Every invoice in the current filter, as PDFs in one archive.

    The button for this shipped without the route behind it — the request
    404'd, the click handler logged to the console and swallowed it, so
    "Export all as PDF" did nothing at all and said nothing about it. An
    accountant asking for the year's invoices is the whole reason the button
    is there.

    Drafts are excluded. A draft carries no invoice number and no issue date;
    handing one to a Steuerberater in a folder of real invoices is worse than
    leaving it out.
    """
    pro_id = await require_pro_id(user)
    listing = await repo.list_for_pro(
        pro_id, status=status, payment_state=payment_status,
        year=year, month=month, sort_by="date", order="asc",
        limit=MAX_EXPORT, offset=0)
    rows = [r for r in (listing.get("invoices") or []) if r.get("status") != "draft"]
    if not rows:
        raise HTTPException(404, "No issued invoices match this filter")

    # Into a spooled file and streamed out (W3 performance): up to 500 PDFs
    # used to sit in a BytesIO and then be copied once more into the
    # response. Each PDF is held only while it is written.
    f = data_export.spool()
    used: set[str] = set()
    try:
        with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
            for row in rows:
                inv = await repo.get(pro_id, row["id"])
                if not inv:
                    continue
                number = (inv.get("invoice_number") or str(inv["id"]))
                # Slashes are legal in an Austrian invoice number (RG/2026/0007)
                # and would silently create directories inside the archive.
                name = number.replace("/", "-").replace("\\", "-")
                if name in used:
                    name = f"{name}-{inv['id'][:8]}"
                used.add(name)
                # The archived copy, as for a single download. Rendering (for an
                # invoice not archived yet) runs off the event loop: five hundred
                # in a row would stall every other request on the worker.
                pdf, _ = await archive.document(inv, "pdf", archive.pdf_renderer(inv),
                                                user_id=user.get("id"))
                z.writestr(f"{name}.pdf", pdf)
    except BaseException:
        f.close()
        raise

    label = f"{year}" if year else "alle"
    if year and month:
        label = f"{year}-{month:02d}"
    size = f.tell()
    return StreamingResponse(
        data_export.stream_file(f), media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="rechnungen-{label}.zip"',
                 "Content-Length": str(size)},
    )


@router.post("/{invoice_id}/mark-paid")
async def mark_paid(invoice_id: str, user: dict = Depends(get_current_user)):
    """Settle the remaining balance in one action.

    Records a real payment for exactly what is outstanding rather than
    flipping a status flag, so the payment ledger stays the single source of
    truth and the rollup trigger derives the state as it does for every other
    payment.
    """
    pro_id = await require_pro_id(user)
    inv = await repo.get(pro_id, invoice_id)
    if not inv:
        raise HTTPException(404, "Invoice not found")
    outstanding = Decimal(str(inv.get("outstanding") or 0))
    if outstanding <= 0:
        return inv
    try:
        # "transfer", not "manual": `invoice_payments.method` is the
        # payment_method enum (transfer, card, sepa, sofort, cash, other) and
        # 'manual' is not a member, so this raised 22P02 and the button 500'd
        # every time it was pressed. Bank transfer is what a tradesperson
        # ticking off a settled invoice by hand almost always means; the note
        # records that nobody chose it explicitly.
        await repo.record_payment(
            pro_id, invoice_id,
            {"amount": outstanding, "method": "transfer",
             "note": "Als bezahlt markiert (Zahlungsart nicht erfasst)"},
            user_id=user.get("id"))
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        # An unissued invoice has nothing to settle — say which, not "500".
        raise HTTPException(400, str(exc)) from exc
    return await repo.get(pro_id, invoice_id)


@router.get("/{invoice_id}")
async def get_invoice(invoice_id: str, user: dict = Depends(get_current_user)):
    inv = await repo.get(await require_pro_id(user), invoice_id)
    if not inv:
        raise HTTPException(404, "Invoice not found")
    row = await archive.stored(invoice_id) if inv.get("status") != "draft" else None
    inv["archive"] = ({"sha256": row["sha256"], "created_at": row["created_at"],
                       "backfilled": row["backfilled"],
                       "location": "storage" if row["storage_ref"] else "database"}
                      if row else None)
    return inv


@router.patch("/{invoice_id}")
async def patch_invoice(invoice_id: str, body: InvoicePatch,
                        user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    data = body.model_dump(exclude_unset=True)
    # payment_terms_days is a not-null column: unset it, do not null it.
    if data.get("payment_terms_days", 0) is None:
        data.pop("payment_terms_days")
    try:
        return await repo.update_draft(pro_id, invoice_id, data)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except PermissionError as e:
        raise HTTPException(409, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.delete("/{invoice_id}", status_code=204)
async def delete_invoice(invoice_id: str, user: dict = Depends(get_current_user)):
    """Delete a draft. Answered 405 before — there was no route — so every
    abandoned draft stayed at the top of the list for good. An issued invoice
    is refused with 409: it can only be cancelled by a Storno."""
    pro_id = await require_pro_id(user)
    try:
        await repo.delete_draft(pro_id, invoice_id)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except PermissionError as e:
        raise HTTPException(409, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.get("/{invoice_id}/readiness")
async def invoice_readiness(invoice_id: str, user: dict = Depends(get_current_user)):
    """Which mandatory fields the draft still lacks — the same check issue()
    runs, so the button can be gated on it."""
    try:
        return await repo.readiness(await require_pro_id(user), invoice_id)
    except LookupError as e:
        raise HTTPException(404, str(e))


@router.put("/{invoice_id}/lines")
async def replace_lines(invoice_id: str, body: LinesIn,
                        user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    try:
        return await repo.replace_lines(pro_id, invoice_id, _lines(body.lines))
    except tax_rules.TreatmentRefused as exc:
        raise HTTPException(400, str(exc)) from exc
    except LookupError as e:
        raise HTTPException(404, str(e))
    except PermissionError as e:
        raise HTTPException(409, str(e))


@router.post("/{invoice_id}/issue")
async def issue_invoice(invoice_id: str, body: IssueIn = IssueIn(),
                        user: dict = Depends(get_current_user)):
    """Freeze and issue.

    One transaction: the number is allocated by a database trigger in the
    same statement, so a failure anywhere rolls the counter back and the
    series stays gap-free (GoBD / RKSV).
    """
    pro_id = await require_pro_id(user)
    try:
        await repo.issue(pro_id, invoice_id,
                         service_date_start=body.service_date_start,
                         service_date_end=body.service_date_end,
                         payment_terms_days=body.payment_terms_days,
                         user_id=user.get("id"),
                         confirm_additional=body.confirm_additional)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except PermissionError as e:
        raise HTTPException(409, str(e))
    except repo.AlreadyInvoiced as e:
        # Structured, so the editor can name the invoice and offer the
        # deliberate "issue an additional invoice anyway" step.
        raise HTTPException(409, e.detail())
    except repo.ForeignSite as e:
        raise HTTPException(422, str(e))
    except repo.IncompleteInvoice as e:
        # 422: the request was understood, the draft is not complete. No
        # number has been consumed; the transaction rolled back.
        raise HTTPException(422, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))
    inv = await repo.get(pro_id, invoice_id)
    # The copy every later download serves, made now — as issued. It never
    # fails the issue (see services/invoice_archive.py).
    await archive.archive_at_issue(inv, user_id=user.get("id"))
    return await get_invoice(invoice_id, user)


@router.post("/{invoice_id}/storno", status_code=201)
async def storno_invoice(invoice_id: str, body: StornoIn,
                         user: dict = Depends(get_current_user)):
    """Cancel by credit note. An issued invoice is never edited or deleted —
    both it and its Storno stay in the series."""
    pro_id = await require_pro_id(user)
    try:
        st = await repo.storno(pro_id, invoice_id, body.reason, user_id=user.get("id"))
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))
    inv = await repo.get(pro_id, str(st["id"]))
    await archive.archive_at_issue(inv, user_id=user.get("id"))
    return await get_invoice(str(st["id"]), user)


@router.post("/{invoice_id}/payments", status_code=201)
async def record_payment(invoice_id: str, body: PaymentIn,
                         user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    try:
        await repo.record_payment(pro_id, invoice_id, body.model_dump(exclude_none=True),
                                  user_id=user.get("id"))
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))
    return await repo.get(pro_id, invoice_id)


@router.post("/{invoice_id}/refunds", status_code=201)
async def record_refund(invoice_id: str, body: RefundIn,
                        user: dict = Depends(get_current_user)):
    """"Rückzahlung erfasst": what the customer had paid on an invoice that
    has since been cancelled, paid back (or kept against the corrected
    invoice). Without it that money stayed income for good."""
    pro_id = await require_pro_id(user)
    try:
        await repo.record_refund(pro_id, invoice_id, body.model_dump(exclude_none=True),
                                 user_id=user.get("id"))
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))
    return await repo.get(pro_id, invoice_id)


@router.delete("/{invoice_id}/payments/{payment_id}")
async def delete_payment(invoice_id: str, payment_id: str,
                         user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    if not await repo.delete_payment(pro_id, invoice_id, payment_id,
                                     user_id=user.get("id")):
        raise HTTPException(404, "Payment not found")
    return await repo.get(pro_id, invoice_id)


@router.get("/{invoice_id}/pdf")
async def invoice_pdf(invoice_id: str, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    inv = await repo.get(pro_id, invoice_id)
    if not inv:
        raise HTTPException(404, "Invoice not found")
    # An issued invoice is served from its archived copy, so it reads the
    # same however the renderer changes later; a draft is rendered fresh.
    pdf, row = await archive.document(inv, "pdf", archive.pdf_renderer(inv),
                                      user_id=user.get("id"))
    name = (inv.get("invoice_number") or "entwurf").replace("/", "-")
    return Response(
        content=pdf, media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{name}.pdf"',
                 **archive.headers(row)},
    )


@router.get("/{invoice_id}/einvoice/{fmt}.xml")
async def invoice_einvoice(invoice_id: str, fmt: str, user: dict = Depends(get_current_user)):
    """The issued invoice as XRechnung (UBL), EN 16931 CII or ebInterface 6.1.

    Generated from the frozen invoice and archived like the PDF on first
    request, so every later download is the same document. Structurally
    checked, not run through the official validators (see services/einvoice.py).
    """
    from services import einvoice

    if fmt not in einvoice.FORMATS:
        raise HTTPException(404, "Unknown e-invoice format")
    pro_id = await require_pro_id(user)
    inv = await repo.get(pro_id, invoice_id)
    if not inv:
        raise HTTPException(404, "Invoice not found")
    if inv.get("status") == "draft":
        raise HTTPException(409, "Eine E-Rechnung gibt es erst für eine ausgestellte Rechnung.")
    extra = await pg.fetchrow(
        """
        select o.invoice_number as storno_of_number, o.issue_date as storno_of_date,
               o.discount_pct as storno_of_discount_pct,
               j.job_number, u.email as seller_email, u.phone as seller_phone,
               c.email as buyer_email
          from invoices i
          join pro_profiles p on p.id = i.pro_id
          join users u on u.id = p.user_id
          left join invoices o on o.id = i.storno_of_id
          left join jobs j on j.id = i.job_id
          left join customers c on c.id = i.customer_id and c.pro_id = i.pro_id
         where i.id = $1 and i.pro_id = $2
        """, invoice_id, pro_id) or {}
    inv = {**inv, "storno_of_number": extra.get("storno_of_number"),
           "storno_of_date": extra.get("storno_of_date"),
           "storno_of_discount_pct": extra.get("storno_of_discount_pct"),
           "job_number": extra.get("job_number")}
    contact = {k: extra.get(k) for k in ("seller_email", "seller_phone", "buyer_email")}

    async def render() -> bytes:
        return einvoice.build(inv, fmt, contact=contact)

    try:
        data, row = await archive.document(inv, fmt, render, user_id=user.get("id"))
    except einvoice.MissingData as exc:
        raise HTTPException(422, str(exc)) from exc
    name = einvoice.FORMATS[fmt]["filename"].format(
        n=(inv.get("invoice_number") or "rechnung").replace("/", "-"))
    return Response(content=data, media_type="application/xml",
                    headers={"Content-Disposition": f'attachment; filename="{name}"',
                             "X-EInvoice-Validation": "structure-only; not checked by the "
                                                      "official validator",
                             **archive.headers(row)})
