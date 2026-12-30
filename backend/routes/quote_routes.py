"""Quote endpoints (Postgres) + the public customer portal.

`router` is pro-authenticated. `public_router` is token-scoped and needs no
account: the customer never logs in, so the share token is their credential.
"""
from __future__ import annotations

import asyncio
import os
from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from auth import get_current_user
from db import pg
from repositories import jobs as jobs_repo
from repositories import quotes as repo
from services import plan_guard
from routes._pro import require_pro_id, user_uuid
from services import tax_rules

router = APIRouter(prefix="/quotes", tags=["quotes"])
public_router = APIRouter(prefix="/portal", tags=["customer-portal"])


class QuoteLineIn(BaseModel):
    position: Optional[int] = None
    kind: str = Field(default="labor", pattern="^(labor|material|travel|other)$")
    description: str = Field(min_length=1, max_length=300)
    detail: Optional[str] = None
    # Bounded. Both were unconstrained floats, so a quantity of -5 produced a
    # quote totalling -468.00 which the list rendered and the Send button was
    # happy to mail to a customer. The upper bound is the numeric(12,2)
    # column: 999999999 x 100 overflowed it and surfaced as a bare 500 with
    # an English message inside a German UI.
    qty: float = Field(default=1, ge=0, le=1_000_000)
    unit: str = "pcs"
    unit_price: float = Field(default=0, ge=0, le=10_000_000)
    # Verschnitt. Pattern-aware for tiling — diagonal and herringbone waste
    # far more than straight, and a flat guess loses money on tile one.
    waste_factor: float = Field(default=0, ge=0, le=1)
    discount_pct: float = Field(default=0, ge=0, le=100)
    # Constrained to the Postgres enum. As a free string a typo — or any of
    # the treatments the resolver refuses to honour — was accepted and then
    # silently billed at the standard rate.
    tax_treatment: Optional[str] = Field(
        default=None,
        pattern="^(standard|reduced|reduced_alt|zero|kleinunternehmer"
                "|reverse_charge_13b|intra_eu|export)$")
    vat_rate: Optional[float] = Field(default=None, ge=0, le=100)
    is_optional: bool = False
    is_selected: bool = True
    # The join back to pro_rates, and the only reason acceptance can learn what
    # this business actually charges. The repository has always stored it and
    # the estimator has always produced one per position, but this model did
    # not declare it — so Pydantic dropped it on every request that came
    # through a route. Creation survived only because the estimator writes to
    # the repository directly; the moment a quote was edited or revised, the
    # key was gone and accepting it taught nothing.
    rate_key: Optional[str] = Field(default=None, max_length=120)
    # The estimator's condition/access/substrate factor on this line's price,
    # carried through edits for the same reason as rate_key: learning divides
    # it out, and a line that lost it teaches nothing rather than teaching an
    # Altbau price as the standard rate.
    uplift: Optional[float] = Field(default=None, gt=0, le=100)
    # The catalogue job and Gewerk the line was priced from (migration 085),
    # carried through edits so a multi-trade quote keeps its Titel.
    job_key: Optional[str] = Field(default=None, max_length=120)
    trade: Optional[str] = Field(default=None, max_length=40)
    # Wave E P03 (migration 090): Einkaufspreis per unit, net, and the labour
    # rate class. Informational: no total reads them.
    ek_net: Optional[float] = Field(default=None, ge=0, le=10_000_000)
    crew_class: Optional[str] = Field(default=None, pattern="^(facharbeiter|helfer)$")
    # Wave E P02 (migration 088). Lines sharing an alt_group are alternatives
    # ("statt"); the first is the Grundposition and the server selects it and
    # writes alt_of. A Bedarfsposition (contingent) is never in the total.
    # `estimated` marks a Regie quantity as geschätzt.
    alt_group: Optional[str] = Field(default=None, max_length=40)
    contingent: bool = False
    estimated: bool = False


class QuoteIn(BaseModel):
    job_id: str
    tier: str = Field(default="standard", pattern="^(basic|standard|premium)$")
    title: Optional[str] = None
    intro: Optional[str] = None
    # Auto-inserted protective caveats, so an optimistic estimate does not
    # become a fixed-price trap when the substrate turns out to be rotten.
    assumptions: Optional[str] = None
    valid_until: Optional[date] = None
    discount_pct: float = Field(default=0, ge=0, le=100)
    lines: list[QuoteLineIn] = []


class TieredQuoteIn(BaseModel):
    job_id: str
    title: Optional[str] = None
    intro: Optional[str] = None
    assumptions: Optional[str] = None
    valid_until: Optional[date] = None
    basic: Optional[list[QuoteLineIn]] = None
    standard: Optional[list[QuoteLineIn]] = None
    premium: Optional[list[QuoteLineIn]] = None


class LinesIn(BaseModel):
    lines: list[QuoteLineIn]


class RejectIn(BaseModel):
    reason: str = Field(default="", max_length=500)
    # "Verloren": the short reason the business picked (repo.LOST_REASONS);
    # the free text is `reason`. Both optional.
    lost_reason: Optional[str] = Field(
        default=None, pattern="^(price|competitor|timing|no_reply|scope|other)$")


class ReopenIn(BaseModel):
    # A quote past its date comes back with a new one: this, or as many
    # days from today as it originally ran (repo.REOPEN_VALID_UNTIL_SQL).
    valid_until: Optional[date] = None


class PlanItemIn(BaseModel):
    label: str = Field(default="", max_length=80)
    pct: float = Field(gt=0, le=100)
    due: str = Field(default="progress", pattern="^(order|start|progress|acceptance)$")


class QuoteHeaderPatch(BaseModel):
    valid_until: Optional[date] = None
    subject_to_site_visit: Optional[bool] = None
    # Migration 080: verbindlicher / unverbindlicher Kostenvoranschlag.
    kva_binding: Optional[bool] = None
    # Wave E P02 (calc_tool-11/-12/-14/-15, buyer_vu-01; migration 088).
    title: Optional[str] = Field(default=None, max_length=200)
    intro: Optional[str] = Field(default=None, max_length=4000)
    assumptions: Optional[str] = Field(default=None, max_length=4000)
    exclusions: Optional[str] = Field(default=None, max_length=4000)
    execution_period: Optional[str] = Field(default=None, max_length=200)
    discount_pct: Optional[float] = Field(default=None, ge=0, le=100)
    pricing_mode: Optional[str] = Field(default=None, pattern="^(einheitspreis|pauschal|regie)$")
    skonto_pct: Optional[float] = Field(default=None, gt=0, lt=100)
    skonto_days: Optional[int] = Field(default=None, ge=1, le=180)
    payment_plan: Optional[list[PlanItemIn]] = Field(default=None, max_length=8)
    consumer_building_contract: Optional[bool] = None
    subject_to_funding: Optional[bool] = None
    funding_condition: Optional[str] = Field(default=None, pattern="^(aufschiebend|aufloesend)$")


class DuplicateIn(BaseModel):
    """Angebot kopieren (calc_tool-17): a new draft from an existing quote,
    on the same job or on another of the business's jobs."""
    job_id: Optional[str] = None


class SiteIn(BaseModel):
    address: Optional[str] = Field(default=None, max_length=200)
    postal_code: Optional[str] = Field(default=None, max_length=20)
    city: Optional[str] = Field(default=None, max_length=100)
    # The Route button prefers coordinates: a geocoder handed
    # "Bahnhofstraße 12" finds *a* Bahnhofstraße 12, and Austria alone has
    # several hundred.
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)


class ConvertIn(BaseModel):
    # `recurring` is deliberately not offered here. A recurring contract is
    # created from its own screen with a cadence; reaching it through a
    # one-off quote would produce a contract with no schedule rule.
    mode: str = Field(default="simple", pattern="^(simple|project)$")
    scheduled_start: Optional[datetime] = None
    scheduled_end: Optional[datetime] = None
    site: Optional[SiteIn] = None


class AcceptIn(BaseModel):
    """Verbal on-site acceptance still needs a name against it."""
    accepted_by: Optional[str] = None


def _lines(items) -> list[dict]:
    return [i.model_dump(exclude_none=True) for i in (items or [])]


@router.get("")
async def list_quotes(job_id: Optional[str] = None, status: Optional[str] = None,
                      limit: int = Query(default=50, le=200), offset: int = 0,
                      user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    # Past its date an open quote reads "abgelaufen" here too, not only
    # after the nightly run, and its job leaves 'quoted' (migration 099).
    await repo.expire_stale(pro_id)
    return await repo.list_for_pro(pro_id, job_id=job_id, status=status,
                                   limit=limit, offset=offset)


@router.post("", status_code=201)
async def create_quote(body: QuoteIn, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    data = body.model_dump(exclude={"lines", "job_id", "tier"}, exclude_none=True)
    try:
        async with plan_guard.creating(user, pro_id, "angebote"):
            return await repo.create(pro_id, body.job_id, lines=_lines(body.lines),
                                     tier=body.tier, **data)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/tiered", status_code=201)
async def create_tiered(body: TieredQuoteIn, user: dict = Depends(get_current_user)):
    """Basic / Standard / Premium in one call — the escape from pure price
    comparison when eight firms are quoting the same lead."""
    pro_id = await require_pro_id(user)
    tiers = {t: _lines(getattr(body, t)) for t in ("basic", "standard", "premium")
             if getattr(body, t)}
    if not tiers:
        raise HTTPException(400, "Provide lines for at least one tier")
    data = body.model_dump(exclude={"basic", "standard", "premium", "job_id"}, exclude_none=True)
    try:
        async with plan_guard.creating(user, pro_id, "angebote"):
            return {"quotes": await repo.create_tiers(pro_id, body.job_id, tiers, **data)}
    except LookupError as e:
        raise HTTPException(404, str(e))


@router.get("/{quote_id}")
async def get_quote(quote_id: str, user: dict = Depends(get_current_user)):
    q = await repo.get(await require_pro_id(user), quote_id)
    if not q:
        raise HTTPException(404, "Quote not found")
    return q


@router.put("/{quote_id}/lines")
async def replace_lines(quote_id: str, body: LinesIn, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    try:
        return await repo.replace_lines(pro_id, quote_id, _lines(body.lines))
    except LookupError as e:
        raise HTTPException(404, str(e))
    except PermissionError as e:
        raise HTTPException(409, str(e))


@router.patch("/{quote_id}")
async def patch_quote(quote_id: str, body: QuoteHeaderPatch,
                      user: dict = Depends(get_current_user)):
    """A draft's header: validity date, "unverbindlich" flag, and the Wave E
    document fields. `valid_until: null` clears the date; omitting a field
    leaves it alone."""
    pro_id = await require_pro_id(user)
    try:
        return await repo.update_draft(pro_id, quote_id, body.model_dump(exclude_unset=True))
    except LookupError as e:
        raise HTTPException(404, str(e))
    except PermissionError as e:
        raise HTTPException(409, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/{quote_id}/duplicate", status_code=201)
async def duplicate(quote_id: str, body: DuplicateIn = DuplicateIn(),
                    user: dict = Depends(get_current_user)):
    """Copy a quote into a new draft (version 1, no number, no customer
    decision) on the same job or on another one. The lines are re-taxed for
    the target job's customer."""
    pro_id = await require_pro_id(user)
    try:
        async with plan_guard.creating(user, pro_id, "angebote"):
            return await repo.duplicate(pro_id, quote_id, job_id=body.job_id)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/{quote_id}/revise", status_code=201)
async def revise(quote_id: str, body: LinesIn, user: dict = Depends(get_current_user)):
    """A change creates version N+1 as a draft; version N is superseded when
    N+1 is sent, never rewritten."""
    pro_id = await require_pro_id(user)
    try:
        return await repo.revise(pro_id, quote_id, lines=_lines(body.lines))
    except LookupError as e:
        raise HTTPException(404, str(e))
    except PermissionError as e:
        raise HTTPException(409, str(e))
    except tax_rules.TreatmentRefused as e:
        raise HTTPException(400, str(e))


async def _aufmass_sheets(quote_id: str) -> list[dict]:
    """Wave E P01: the Aufmaß of each position of this quote, from the
    position snapshots (migration 087), for the Aufmaßblatt annex. A database
    without the column yet prints no annex rather than no PDF."""
    import json as _json

    from services import estimator as _est
    try:
        rows = await pg.fetch(
            "select job_key, trade, position_label, aufmass from job_estimates "
            "where quote_id = $1 and aufmass is not null order by created_at, id", quote_id)
    except Exception:  # noqa: BLE001 — annex only
        return []
    out = []
    for r in rows:
        a = _json.loads(r["aufmass"]) if isinstance(r["aufmass"], str) else (r["aufmass"] or {})
        job = _est.get_job(r["job_key"]) or {}
        out.append({**a, "trade": r["trade"], "label": r.get("position_label"),
                    "job_label": job.get("label_de") or r["job_key"]})
    return out


@router.get("/{quote_id}/pdf")
async def quote_pdf(quote_id: str, request: Request, user: dict = Depends(get_current_user)):
    """The branded Angebot the customer actually receives."""
    from fastapi.responses import Response

    from services.quote_pdf import render_quote_pdf

    pro_id = await require_pro_id(user)
    quote = await repo.get(pro_id, quote_id)
    if not quote:
        raise HTTPException(404, "Quote not found")

    pro = await pg.fetchrow("select * from pro_profiles where id = $1", pro_id)
    customer = await pg.fetchrow(
        "select * from customers where id = $1 and pro_id = $2",
        quote.get("customer_id"), pro_id) \
        if quote.get("customer_id") else {}

    pro = dict(pro or {})
    # The letterhead needs a phone number and an e-mail address, which live on
    # the user, not on the business profile.
    owner = await pg.fetchrow("select name, email, phone from users where id = $1",
                              pro.get("user_id")) if pro.get("user_id") else None
    if owner:
        pro["contact_person"] = pro.get("contact_person") or owner.get("name")
        pro["phone"] = pro.get("phone") or owner.get("phone")
        pro["email"] = pro.get("email") or (str(owner["email"]) if owner.get("email") else None)

    # A QR code to the customer's page, but only once the quote is on it:
    # the portal lists sent quotes, so a draft's code would open a page that
    # does not show this offer.
    portal_url = None
    if quote.get("share_token") and quote.get("status") in ("sent", "viewed", "negotiating"):
        base = (os.environ.get("FRONTEND_URL") or str(request.base_url)).rstrip("/")
        portal_url = f"{base}/p/{quote['share_token']}"

    quote = dict(quote)
    quote["aufmass_sheets"] = await _aufmass_sheets(quote_id)
    # The business's logo in the letterhead, when there is one; a missing or
    # unreadable file leaves the initials badge (pdf_logo never raises).
    from services import pdf_logo
    logo = await pdf_logo.load(pro.get("logo_file_id"))
    # Drawn in a worker thread like the invoice: decoding a logo and laying
    # out the pages must not hold up the event loop for other requests.
    pdf = await asyncio.to_thread(render_quote_pdf, quote, pro=pro, customer=dict(customer or {}),
                                  portal_url=portal_url, logo=logo)
    name = f"Angebot-{quote.get('quote_number') or quote_id[:8]}.pdf"
    return Response(
        content=pdf, media_type="application/pdf",
        # inline: a tradesperson checks it on the phone before sending, and a
        # forced download makes that two taps and a file manager.
        headers={"Content-Disposition": f'inline; filename="{name}"'},
    )


@router.post("/{quote_id}/send")
async def send_quote(quote_id: str, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    try:
        q = await repo.mark_sent(pro_id, quote_id)
    except PermissionError as e:
        raise HTTPException(409, str(e))
    if not q:
        raise HTTPException(404, "Quote not found or already decided")
    job = await pg.fetchrow("select share_token from jobs where id = $1", q["job_id"])
    return {"quote": q, "share_token": (job or {}).get("share_token")}


@router.post("/{quote_id}/accept")
async def accept_quote(quote_id: str, request: Request, body: AcceptIn = AcceptIn(),
                       user: dict = Depends(get_current_user)):
    """Pro-side acceptance, for when the customer says yes on the doorstep.

    The name the pro enters for the customer is kept with the acceptance;
    it was accepted by the model and then thrown away.
    """
    pro_id = await require_pro_id(user)
    try:
        return await repo.accept(
            quote_id, pro_id=pro_id,
            make_evidence=_quote_evidence(request, "accepted", body.accepted_by, channel="pro"))
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))


@router.post("/{quote_id}/convert")
async def convert_quote(quote_id: str, body: ConvertIn,
                        user: dict = Depends(get_current_user)):
    """Accept a quote and make it an Auftrag or a Projekt, in one transaction.

    The alternative — accept, then set the mode, then set the address, then
    set the time — is four requests from a phone standing in a stairwell, and
    any gap between them leaves a quote accepted against a job that has none
    of the rest. Same reason `PATCH /{job_id}/schedule` refuses a
    non-quarter-hour: the grid cannot draw what the API let through.
    """
    pro_id = await require_pro_id(user)
    start, end = body.scheduled_start, body.scheduled_end
    if bool(start) != bool(end):
        raise HTTPException(400, "give both scheduled_start and scheduled_end, or neither")
    if start and end:
        if end <= start:
            raise HTTPException(400, "scheduled_end must be after scheduled_start")
        for t in (start, end):
            if t.minute % 15 or t.second or t.microsecond:
                raise HTTPException(400, "times must fall on a quarter hour")
    # Accepted as a project, the quote's job becomes a Projekt (a plain job
    # made from a project, an Auftrag): the plan decides, as on PATCH /jobs.
    job_id = await pg.fetchval(
        "select job_id::text from quotes where id::text = $1 and pro_id = $2", quote_id, pro_id)
    joins = await plan_guard.job_section(pro_id, job_id, body.mode) if job_id else None
    try:
        async with plan_guard.creating(user, pro_id, joins):
            return await repo.convert(
                quote_id, pro_id, mode=body.mode,
                scheduled_start=start, scheduled_end=end,
                site=body.site.model_dump() if body.site else None)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))


@router.post("/{quote_id}/reject")
async def reject_quote(quote_id: str, body: RejectIn, user: dict = Depends(get_current_user)):
    """Verloren: the business marks a quote lost, with an optional short
    reason and free text. Undone with /reopen."""
    pro_id = await require_pro_id(user)
    try:
        return await repo.reject(quote_id, body.reason, pro_id=pro_id,
                                 lost_reason=body.lost_reason, lost_by=await user_uuid(user))
    except repo.QuoteAlreadyExpired as e:
        # Passed its date while the dialog was open: say that, not "not found".
        raise HTTPException(409, detail={"code": "quote_expired", "message": str(e)})
    except LookupError as e:
        raise HTTPException(404, str(e))


@router.post("/{quote_id}/reopen")
async def reopen_quote(quote_id: str, body: Optional[ReopenIn] = None,
                       user: dict = Depends(get_current_user)):
    """Undo a decision. See `quotes.reopen` for what is unwound and what is not.

    409 rather than 400 when the job has already moved on: the request is
    well-formed and the caller is allowed, the state of the world is what
    refuses it, and the interface needs to tell the pro that rather than that
    they did something wrong.
    """
    pro_id = await require_pro_id(user)
    try:
        return await repo.reopen(quote_id, pro_id=pro_id,
                                 valid_until=body.valid_until if body else None)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except PermissionError as e:
        raise HTTPException(409, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.delete("/{quote_id}", status_code=204)
async def delete_quote(quote_id: str, user: dict = Depends(get_current_user)):
    """Delete a draft. See `quotes.delete_draft` for why only a draft.

    409 for anything else, on the same reasoning as `reopen`: the request is
    well-formed and the caller owns the quote — the state of the document is
    what refuses it, and the sentence says so.
    """
    pro_id = await require_pro_id(user)
    try:
        await repo.delete_draft(quote_id, pro_id)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except PermissionError as e:
        raise HTTPException(409, str(e))


@router.post("/expire-stale")
async def expire_stale(user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    return {"expired": await repo.expire_stale(pro_id)}


# ── Quote → Invoice ───────────────────────────────────────────────────
invoice_router = APIRouter(prefix="/jobs", tags=["quotes"])


@invoice_router.get("/{job_id}/invoice-preview")
async def invoice_preview(job_id: str, user: dict = Depends(get_current_user)):
    """What the invoice would inherit, without creating anything."""
    pro_id = await require_pro_id(user)
    # The document discount too: the editor showed the undiscounted sum as
    # the net, and the draft it then created billed 10 % less.
    return {"lines": await repo.to_invoice_lines(pro_id, job_id),
            "discount_pct": await repo.accepted_discount_pct(pro_id, job_id)}


@invoice_router.post("/{job_id}/complete", status_code=201)
async def complete_job(job_id: str,
                       invoice_type: str = Query(default="standard",
                                                 pattern="^(standard|abschlag|schluss)$"),
                       user: dict = Depends(get_current_user)):
    """Mark the work done and draw up the invoice, in that order.

    Two steps that are one decision: a pro who says "finished" means "and now
    it gets billed". Split across two buttons on two screens, the second one
    is the one that gets forgotten, and unbilled finished work is the most
    expensive kind of forgetting there is.

    Ordered deliberately. The status moves first, because it is the claim
    about reality; the invoice follows, because it is the paperwork about the
    claim. If the invoice cannot be drawn — no accepted quote, nothing to
    inherit — the job stays `completed` and the reason comes back, rather
    than the completion being rolled back because the billing failed. That is
    a state the pro can act on: the work really is finished.
    """
    pro_id = await require_pro_id(user)
    try:
        job = await jobs_repo.set_status(pro_id, job_id, "completed")
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))
    # A visit of a monthly or quarterly Wartungsvertrag is billed with its
    # period, not on its own; a draft per visit would bill it twice. New
    # contracts cannot take period billing any more (nothing draws up the
    # period invoice), but contracts saved with it are still read here, and
    # the pro is told the period invoice is theirs to write.
    contract = await repo.recurring_contract_of(pro_id, job)
    if contract and contract["billing"] in ("monthly", "quarterly"):
        return {"job": job, "invoice": None,
                "invoice_error": "Termin erledigt. Dieser Vertrag ist auf "
                                 + ("monatliche" if contract["billing"] == "monthly"
                                    else "quartalsweise")
                                 + " Abrechnung gestellt, nicht pro Termin. Die Rechnung "
                                   "für den Zeitraum erstellt ServiceMarket nicht automatisch; "
                                   "bitte selbst anlegen."}
    # The work is finished whatever the plan says; only a new draft invoice
    # is a new Rechnung. At the trial's limit the job is completed and the
    # refusal comes back in place of the invoice (plan_refusal: the 402 body).
    new = not await repo.open_draft_for_job(pro_id, job_id, invoice_type)
    try:
        async with plan_guard.creating(user, pro_id, "rechnungen" if new else None):
            invoice = await repo.draft_invoice_from_job(pro_id, job_id,
                                                        invoice_type=invoice_type)
    except plan_guard.PlanRefused as e:
        body = e.refusal.body()
        return {"job": job, "invoice": None, "invoice_error": body["detail"],
                "plan_refusal": body}
    except (LookupError, ValueError) as e:
        return {"job": job, "invoice": None, "invoice_error": str(e)}
    # Only once the invoice has something on it. `completed -> invoiced` is a
    # real transition and claiming it without a document would be a lie the
    # ledger then has to live with — and a job with no quote now gets an empty
    # draft for the pro to fill in, which is not a document yet either.
    if invoice.get("lines"):
        try:
            job = await jobs_repo.set_status(pro_id, job_id, "invoiced")
        except ValueError:
            pass
    return {"job": job, "invoice": invoice, "invoice_error": None}


@invoice_router.post("/{job_id}/draft-invoice", status_code=201)
async def draft_invoice(job_id: str,
                        invoice_type: str = Query(default="standard",
                                                  pattern="^(standard|abschlag|schluss)$"),
                        user: dict = Depends(get_current_user)):
    """Create a draft invoice pre-filled from the accepted quote + Nachträge.

    Every accepted line is inherited with its kind and tax treatment intact,
    so the §35a split and per-position VAT survive the hand-off. Approved
    change orders are pulled in and flipped to `invoiced` so they cannot be
    billed twice.
    """
    pro_id = await require_pro_id(user)
    # "Weiter bearbeiten" lands here too and gets the open draft back: that
    # creates nothing, so only a new draft is a new Rechnung for the plan.
    new = not await repo.open_draft_for_job(pro_id, job_id, invoice_type)
    try:
        async with plan_guard.creating(user, pro_id, "rechnungen" if new else None):
            return await repo.draft_invoice_from_job(pro_id, job_id, invoice_type=invoice_type)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


class AbschlagIn(BaseModel):
    # One or the other. A percentage of the contract is how a Bauvertrag
    # usually words it; a round amount is how the pro says it on the phone.
    percent: Optional[float] = Field(default=None, gt=0, le=100)
    amount_gross: Optional[float] = Field(default=None, gt=0, le=10_000_000)
    # Wave E P02 (calc_tool-12): or an instalment of the accepted quote's
    # Zahlungsplan, by its number (1-based), at its share and under its name.
    plan_step: Optional[int] = Field(default=None, ge=1, le=8)


@invoice_router.get("/{job_id}/payment-plan")
async def job_payment_plan(job_id: str, user: dict = Depends(get_current_user)):
    """The accepted quote's Zahlungsplan with amounts and what is billed."""
    pro_id = await require_pro_id(user)
    try:
        return await repo.payment_plan_for_job(pro_id, job_id)
    except LookupError as e:
        raise HTTPException(404, str(e))


@invoice_router.post("/{job_id}/abschlag-invoice", status_code=201)
async def draft_abschlag(job_id: str, body: AbschlagIn,
                         user: dict = Depends(get_current_user)):
    """Draft an Abschlagsrechnung for a share of the contract.

    The "Zahlungsanfragen" form used to post a partial payment request to a
    route that does not exist and lose what was typed. A request for part of
    the money on a contract is an Abschlagsrechnung, and this draws one up —
    split across the contract's VAT rates — for the pro to check and issue.
    """
    pro_id = await require_pro_id(user)
    try:
        async with plan_guard.creating(user, pro_id, "rechnungen"):
            return await repo.draft_abschlag_from_job(
                pro_id, job_id, percent=body.percent, amount_gross=body.amount_gross,
                plan_step=body.plan_step)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except PermissionError as e:
        raise HTTPException(409, str(e))
    except tax_rules.TreatmentRefused as e:
        raise HTTPException(400, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


# ══════════════════════════════════════════════════════════════════════
# Customer portal — no account, share token is the credential
# ══════════════════════════════════════════════════════════════════════

# German first: the portal is addressed to the customer of an Austrian or
# German business, and these sentences are shown to them as they are.
MSG_LINK_INVALID = "Dieser Link ist nicht mehr gültig."
MSG_ALREADY_DECIDED = ("Über dieses Angebot wurde bereits entschieden. "
                       "Die Seite zeigt jetzt den aktuellen Stand.")


async def _is_own_preview(request: Request, job: dict) -> bool:
    """The business opening its own customer's link ("Vorschau").

    Every open marked the quotes viewed, so the pro checking the page before
    sending it told themselves the customer had read it. Decided by the
    session cookie of the job's own pro; anybody else, logged in or not, is
    the customer.
    """
    from auth import get_current_user_optional
    user = await get_current_user_optional(request)
    if not user or user.get("role") != "tradesperson":
        return False
    try:
        pro_id = await require_pro_id(user)
    except HTTPException:
        return False
    return str(pro_id) == str(job.get("pro_id"))


@public_router.get("/{share_token}")
async def portal_view(share_token: str, request: Request):
    data = await repo.get_by_share_token(share_token)
    if not data:
        raise HTTPException(404, MSG_LINK_INVALID)
    preview = await _is_own_preview(request, dict(data["job"]))
    if not preview:
        for q in data["quotes"]:
            await repo.mark_viewed(str(q["id"]))
    out = _public_portal(data)
    out["preview"] = preview
    return out


# Internal ids the link holder has no use for. The customer id in particular
# was the key to another tenant's CRM record (see repositories/ownership.py);
# the page needs only the quote ids it posts decisions against. How sure the
# estimator was of its own price, and which catalogue rows and rate keys it
# drew on, are the business's working notes, not part of the offer.
_PORTAL_JOB_HIDDEN = ("id", "pro_id", "customer_id")
_PORTAL_QUOTE_HIDDEN = ("pro_id", "customer_id", "job_id", "supersedes_id",
                        "template_id", "group_id", "ai_confidence", "ai_sources",
                        "legacy_id")
# `trade` stays: the page prints a multi-trade quote by Titel (E23), and the
# Gewerk is printed on the PDF anyway. The catalogue job key is a working note.
_PORTAL_LINE_HIDDEN = ("quote_id", "rate_key", "waste_factor", "uplift", "job_key")
# Wave E P03: the Einkaufspreis is the business's margin, and the crew class
# its internal costing (migration 090).
_PORTAL_LINE_HIDDEN += ("ek_net", "crew_class")


def _public_quote(q):
    if not q:
        return q
    out = {k: v for k, v in dict(q).items() if k not in _PORTAL_QUOTE_HIDDEN}
    if out.get("lines") is not None:
        out["lines"] = [{k: v for k, v in dict(l).items() if k not in _PORTAL_LINE_HIDDEN}
                        for l in out["lines"]]
    return out


def _public_portal(data: dict) -> dict:
    out = dict(data)
    out["job"] = {k: v for k, v in dict(data["job"]).items() if k not in _PORTAL_JOB_HIDDEN}
    out["quotes"] = [_public_quote(q) for q in data["quotes"]]
    return out


async def _tell_pro_about_quote(q: dict, job: dict, *, accepted: bool,
                                reason: str = "") -> None:
    """In-app notice and mail to the pro; see services/notify."""
    from services.notify import NEUTRAL_HINT, eur, notify_pro
    number = q.get("quote_number") or "Angebot"
    if accepted:
        title = f"Angebot {number} angenommen"
        body = (f"Ihr Kunde hat das Angebot {number} für „{job.get('title') or ''}“ "
                f"über {eur(q.get('gross_total'))} angenommen.")
    else:
        title = f"Angebot {number} abgelehnt"
        body = (f"Ihr Kunde hat das Angebot {number} für „{job.get('title') or ''}“ abgelehnt."
                + (f"\nBegründung: {reason}" if reason else ""))
    # For an address the business has not confirmed: the number only, no
    # job title, amount or reason (services/notify).
    verb = "angenommen" if accepted else "abgelehnt"
    safe = (title, f"Das Angebot {number} wurde {verb}. Die Einzelheiten sehen Sie in der App."
                   + NEUTRAL_HINT)
    await notify_pro(str(q["pro_id"]), kind="quote_accepted" if accepted else "quote_rejected",
                     title=title, body=body, link_to=f"/quotes/{q['id']}",
                     job_id=str(q["job_id"]) if q.get("job_id") else None,
                     mail_without_pii=safe)


@public_router.get("/{share_token}/invoices/{invoice_id}/pdf")
async def portal_invoice_pdf(share_token: str, invoice_id: str):
    """The invoice PDF, for the customer whose job it is.

    Scoped by the share token: only an issued invoice on this job, never a
    draft and never another job's. Same renderer as the pro's download, so
    the customer gets the document the pro sees.
    """
    from fastapi.responses import Response

    from repositories import invoices as invoices_repo
    from services import invoice_archive as archive

    try:
        row = await pg.fetchrow(
            """
            select i.id::text as id, i.pro_id::text as pro_id
              from invoices i join jobs j on j.id = i.job_id
             where i.id = $1::uuid and j.share_token = $2 and j.deleted_at is null
               and i.status <> 'draft'
            """, invoice_id, share_token)
    except Exception:  # a malformed id is a 404, not a 500
        row = None
    if not row:
        raise HTTPException(404, "Diese Rechnung ist über diesen Link nicht verfügbar.")
    inv = await invoices_repo.get(row["pro_id"], row["id"])
    # The archived copy: the customer gets the document as it was issued.
    pdf, _ = await archive.document(inv, "pdf", archive.pdf_renderer(inv))
    name = (inv.get("invoice_number") or "rechnung").replace("/", "-")
    return Response(content=pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{name}.pdf"',
                             "Cache-Control": "private, no-store"})


class PortalAcceptIn(BaseModel):
    # The typed name is the signature. Required: an acceptance nobody put a
    # name to is not evidence of anything (see migration 045). Stripped
    # before the length check, or three spaces passed as a name.
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=200)
    # What the customer was looking at when they pressed "Annehmen". If the
    # business changed the offer since, the "yes" must not bind them to the
    # new price. Optional: the lines of a sent quote are frozen, so the
    # version alone already pins it; the current portal sends both.
    version: Optional[int] = Field(default=None, ge=1)
    gross_total: Optional[float] = None
    # The optional positions the customer ticked (line ids). None leaves the
    # business's own preselection as it is; a list is the customer's choice,
    # and the accepted total is recomputed from it on the server.
    options: Optional[list[str]] = Field(default=None, max_length=200)
    # The Alternativposition the customer chose per group (alt_group -> line
    # id). A group not named keeps the business's Grundposition.
    alternatives: Optional[dict[str, str]] = Field(default=None, max_length=100)


class PortalRejectIn(BaseModel):
    reason: str = Field(default="", max_length=500)
    name: Optional[str] = Field(default=None, max_length=200)


def _quote_evidence(request: Request, decision: str, name: Optional[str], channel="portal"):
    from services.decisions import evidence, quote_document

    def make(q: dict, lines: list) -> dict:
        return evidence(request, subject="quote", subject_id=str(q["id"]),
                        job_id=str(q["job_id"]), decision=decision, typed_name=name,
                        document=quote_document(q, lines),
                        document_ref=q.get("quote_number"), channel=channel)
    return make


@public_router.post("/{share_token}/quotes/{quote_id}/accept")
async def portal_accept(share_token: str, quote_id: str, body: PortalAcceptIn,
                        request: Request):
    data = await repo.get_by_share_token(share_token)
    if not data:
        raise HTTPException(404, MSG_LINK_INVALID)
    if not any(str(q["id"]) == quote_id for q in data["quotes"]):
        # Revised since the page was loaded: the version on the customer's
        # screen is superseded. Say that, rather than "link not valid".
        replaced = await pg.fetchval(
            "select 1 from quotes where id = $1 and job_id = $2 and status = 'superseded'",
            quote_id, data["job"]["id"])
        if replaced:
            raise HTTPException(409, repo.STALE_QUOTE)
        raise HTTPException(404, MSG_LINK_INVALID)
    before = next(q for q in data["quotes"] if str(q["id"]) == quote_id)
    try:
        row = await repo.accept(
            quote_id, portal=True,
            expected=body.model_dump(include={"version", "gross_total"}, exclude_none=True),
            options=body.options, alternatives=body.alternatives,
            make_evidence=_quote_evidence(request, "accepted", body.name))
    except repo.QuoteExpired as e:
        # Recorded as expired, so the page and the pro's list agree with the
        # refusal instead of offering the same button again.
        await pg.execute(
            "update quotes set status = 'expired' where id = $1 "
            "and status in ('sent','viewed','negotiating')", quote_id)
        await jobs_repo.sync_quote_outcome(None, data["job"]["id"])
        raise HTTPException(409, str(e))
    except (LookupError, ValueError) as e:
        raise HTTPException(409, str(e))
    if before["status"] != "accepted":
        await _tell_pro_about_quote(dict(row), dict(data["job"]), accepted=True)
    return _public_quote(row)


@public_router.post("/{share_token}/quotes/{quote_id}/reject")
async def portal_reject(share_token: str, quote_id: str, body: PortalRejectIn,
                        request: Request):
    from services.decisions import CLOSED_JOB, MSG_JOB_CLOSED
    data = await repo.get_by_share_token(share_token)
    if not data:
        raise HTTPException(404, MSG_LINK_INVALID)
    if not any(str(q["id"]) == quote_id for q in data["quotes"]):
        # Declined or replaced since this page loaded (a second tab, a double
        # tap): say so, not that the whole link is dead.
        if await pg.fetchval("select 1 from quotes where id::text = $1 and job_id = $2",
                             quote_id, data["job"]["id"]):
            raise HTTPException(409, MSG_ALREADY_DECIDED)
        raise HTTPException(404, MSG_LINK_INVALID)
    if data["job"]["status"] in CLOSED_JOB:
        raise HTTPException(409, MSG_JOB_CLOSED)
    try:
        row = await repo.reject(quote_id, body.reason,
                                make_evidence=_quote_evidence(request, "rejected", body.name))
    except LookupError:
        # Decided already (here or by the business) since the page loaded.
        raise HTTPException(409, MSG_ALREADY_DECIDED) from None
    await _tell_pro_about_quote(dict(row), dict(data["job"]), accepted=False,
                                reason=(body.reason or "").strip()[:500])
    return _public_quote(row)
