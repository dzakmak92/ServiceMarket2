"""Recurring service contracts (Postgres).

A contract is the rule; the visits it generates are ordinary jobs on the
spine. That split is what lets a fortnightly Hausverwaltung site carry
tasks, photos, a timer and an invoice without any of those features knowing
recurrence exists.
"""
from __future__ import annotations

import hmac
import json
import logging
import os
from datetime import date, time, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from auth import get_current_user
from db import pg
from repositories import recurring as repo
from services import plan_guard
from routes._pro import require_pro_id
from services import estimator, local_time

router = APIRouter(prefix="/recurring", tags=["recurring"])

# yearly and every_n_months: migration 084 (E25) — a Thermenwartung comes back
# once a year, and every_n_months carries its n in `interval_months`.
CADENCE = ("^(weekly|fortnightly|monthly|quarterly|seasonal|on_demand"
           "|yearly|every_n_months)$")
BILLING = "^(per_visit|monthly|quarterly)$"
# Monthly and quarterly billing are still read (contracts saved with them keep
# showing and their visits are not billed one by one), but nothing draws up a
# period invoice yet, so a contract cannot newly take them: it would silently
# never be billed.
PERIOD_BILLING = ("monthly", "quarterly")
PERIOD_BILLING_REFUSED = ("Monatliche oder quartalsweise Abrechnung ist für Wartungsverträge "
                          "derzeit nicht verfügbar, weil ServiceMarket diese Rechnungen nicht "
                          "automatisch erstellt. Bitte „pro Termin“ wählen.")

# Twelve months is the furthest a visit is worth materialising. Beyond that
# the contract has usually changed, and a planner full of speculative visits
# is harder to read than an empty one.
MAX_HORIZON_DAYS = 366


class ContractIn(BaseModel):
    customer_id: str
    title: str = Field(min_length=1, max_length=200)
    cadence: str = Field(pattern=CADENCE)
    # 0 = Monday, matching both Python and the column.
    weekday: Optional[int] = Field(default=None, ge=0, le=6)
    price_per_visit: Optional[float] = Field(default=None, ge=0)
    billing: str = Field(default="per_visit", pattern=BILLING)
    checklist: Optional[list] = None
    starts_on: date
    ends_on: Optional[date] = None
    # Local wall-clock time and length of each visit; the calendar needs both.
    visit_time: Optional[time] = None
    visit_minutes: Optional[int] = Field(default=None, ge=15, le=720)
    # Months between visits, for cadence every_n_months only (084).
    interval_months: Optional[int] = Field(default=None, ge=1, le=60)
    # Notice / termination terms as the business words them (107); printed
    # as entered in the Vertragsübersicht.
    notice_terms: Optional[str] = Field(default=None, max_length=1000)


class ContractPatch(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    cadence: Optional[str] = Field(default=None, pattern=CADENCE)
    weekday: Optional[int] = Field(default=None, ge=0, le=6)
    price_per_visit: Optional[float] = Field(default=None, ge=0)
    billing: Optional[str] = Field(default=None, pattern=BILLING)
    checklist: Optional[list] = None
    starts_on: Optional[date] = None
    ends_on: Optional[date] = None
    active: Optional[bool] = None
    visit_time: Optional[time] = None
    visit_minutes: Optional[int] = Field(default=None, ge=15, le=720)
    interval_months: Optional[int] = Field(default=None, ge=1, le=60)
    notice_terms: Optional[str] = Field(default=None, max_length=1000)


def _check_interval(cadence: Optional[str], interval: Optional[int]) -> None:
    """every_n_months needs its n; no other cadence takes one (the check
    in migration 084 refuses both, so say it in words first)."""
    if cadence == "every_n_months" and not interval:
        raise HTTPException(400, "every_n_months needs interval_months")
    if cadence != "every_n_months" and interval:
        raise HTTPException(400, "interval_months is only for every_n_months")


@router.get("")
async def list_contracts(active: Optional[bool] = None,
                         user: dict = Depends(get_current_user)):
    return await repo.list_for_pro(await require_pro_id(user), active=active)


@router.post("", status_code=201)
async def create_contract(body: ContractIn, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    if body.ends_on and body.ends_on < body.starts_on:
        raise HTTPException(400, "ends_on is before starts_on")
    if body.cadence in ("weekly", "fortnightly") and body.weekday is None:
        # Without it the visit day is whatever weekday starts_on happens to
        # fall on, which is rarely what was agreed.
        raise HTTPException(400, "weekly and fortnightly contracts need a weekday")
    _check_interval(body.cadence, body.interval_months)
    if body.billing in PERIOD_BILLING:
        raise HTTPException(422, PERIOD_BILLING_REFUSED)
    async with plan_guard.creating(user, pro_id, "wartung"):
        row = await repo.create(pro_id, body.model_dump(exclude_none=True))
    # The visits exist the moment the contract does. Before, nothing appeared
    # until the pro found and pressed "generate", although the page promised
    # the appointments would arrive by themselves.
    row["schedule"] = await repo.sync(pro_id, str(row["id"]))
    return row


def _cron_authorised(request: Request) -> None:
    """Same shared secret and headers as /api/me/purge-due (see there): Vercel
    Cron only sends GET with `Authorization: Bearer`. Fails closed when the
    secret is not configured."""
    secret = os.environ.get("CRON_SECRET") or os.environ.get("PURGE_SECRET")
    if not secret:
        raise HTTPException(503, "CRON_SECRET is not configured.")
    supplied = (request.headers.get("x-purge-secret")
                or (request.headers.get("authorization") or "").removeprefix("Bearer ").strip())
    # Bytes: compare_digest raises on a non-ASCII str (a 500, not a 403).
    if not hmac.compare_digest((supplied or "").encode("utf-8", "surrogatepass"),
                               secret.encode("utf-8", "surrogatepass")):
        raise HTTPException(403, "Forbidden")


# Declared before /{contract_id}, which would otherwise read "top-up" as an id.
@router.api_route("/top-up", methods=["GET", "POST"])
async def top_up(request: Request):
    """Keep every active contract's visits generated 90 days ahead.

    Also run nightly as the recurring_top_up job (services/cron_jobs,
    /api/cron/recurring_top_up), so it needs no schedule of its own; this
    route exists to trigger it by hand or from another cron.
    """
    _cron_authorised(request)
    return await repo.top_up_all()


@router.get("/suggest")
async def suggest_contract(quote_id: str = Query(...), user: dict = Depends(get_current_user)):
    """A Wartungsvertrag pre-filled from an accepted quote (E25, cov-09).

    Creates nothing. One suggestion per recurring job on the quote (the
    catalogue's `recurrence`, read from the estimate snapshots stored with
    the quote, else from its `ai_sources`); the Wartungsverträge screen opens
    with it and the pro saves it with POST /recurring as any other contract.
    """
    from services import recurring_offer
    from repositories import quotes as quotes_repo
    pro_id = await require_pro_id(user)
    quote = await quotes_repo.get(pro_id, quote_id)
    if not quote:
        raise HTTPException(404, "Quote not found")
    if quote.get("status") != "accepted":
        # Offered once the customer has said yes, not before.
        return {"quote_id": quote_id, "status": quote.get("status"), "suggestions": []}
    rows = await pg.fetch(
        "select job_key, answers, lines from job_estimates "
        "where quote_id = $1 and pro_id = $2 order by created_at", quote_id, pro_id)
    positions = []
    for r in rows:
        answers = r["answers"]
        if isinstance(answers, str):
            answers = json.loads(answers or "{}")
        lines = r["lines"]
        if isinstance(lines, str):
            lines = json.loads(lines or "[]")
        positions.append({"job_key": r["job_key"], "answers": answers or {},
                          "net": estimator.printed_net(lines or [])})
    if not positions:
        positions = [{"job_key": k, "answers": {}, "net": None}
                     for k in (quote.get("ai_sources") or [])
                     if estimator.get_job(k)]
    country = await repo.pro_country(pro_id)
    return {"quote_id": quote_id, "status": quote.get("status"),
            "suggestions": recurring_offer.suggest(dict(quote), positions,
                                                   today=local_time.today(country),
                                                   country=country)}


@router.get("/{contract_id}")
async def get_contract(contract_id: str, user: dict = Depends(get_current_user)):
    row = await repo.get(await require_pro_id(user), contract_id)
    if not row:
        raise HTTPException(404, "Contract not found")
    return row


@router.patch("/{contract_id}")
async def patch_contract(contract_id: str, body: ContractPatch,
                         user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    patch = body.model_dump(exclude_none=True)
    # ends_on / price_per_visit sent as null clear the field (the contract
    # runs on, or has no fixed price); other nulls change nothing.
    clear = tuple(f for f in ("ends_on", "price_per_visit", "notice_terms")
                  if f in body.model_fields_set and getattr(body, f) is None)
    previous = await repo.get(pro_id, contract_id)
    if not previous:
        raise HTTPException(404, "Contract not found")
    starts = patch.get("starts_on", previous["starts_on"])
    ends = None if "ends_on" in clear else patch.get("ends_on", previous["ends_on"])
    if ends and starts and ends < starts:
        raise HTTPException(400, "ends_on is before starts_on")
    if patch.get("cadence", previous["cadence"]) in ("weekly", "fortnightly") \
            and patch.get("weekday", previous["weekday"]) is None:
        raise HTTPException(400, "weekly and fortnightly contracts need a weekday")
    # A contract already on period billing may be saved with it unchanged
    # (the edit form sends every field); switching to it is refused.
    if patch.get("billing") in PERIOD_BILLING and patch["billing"] != previous.get("billing"):
        raise HTTPException(422, PERIOD_BILLING_REFUSED)
    # A new cadence brings its own n (or none); otherwise the stored one stands.
    _check_interval(patch.get("cadence", previous["cadence"]),
                    patch.get("interval_months",
                              None if "cadence" in patch else previous.get("interval_months")))
    row = await repo.update(pro_id, contract_id, patch, clear=clear)
    if not row:
        raise HTTPException(404, "Contract not found")
    # A changed weekday, cadence, end date or time moves the planned visits
    # with it; generation alone only ever added, so the old ones stayed.
    if repo.SCHEDULE_FIELDS & (set(patch) | set(clear)):
        try:
            row["schedule"] = await repo.sync(pro_id, contract_id, previous=dict(previous))
        except Exception:  # noqa: BLE001 — the contract change itself is saved
            logging.getLogger(__name__).exception("visit sync failed for %s", contract_id)
    return row


@router.get("/{contract_id}/overview.pdf")
async def contract_overview_pdf(contract_id: str, user: dict = Depends(get_current_user)):
    """Vertragsübersicht (W3-DATA): the contract's own fields on one page,
    nothing added. Customer and business are read by the same pro_id."""
    pro_id = await require_pro_id(user)
    contract = await repo.get(pro_id, contract_id)
    if not contract:
        raise HTTPException(404, "Contract not found")
    customer = await pg.fetchrow(
        "select name, company_name, address, postal_code, city from customers "
        "where id = $1 and pro_id = $2", contract["customer_id"], pro_id) or {}
    business = await pg.fetchrow(
        "select business_name, business_address, business_postal_code, business_city, vat_id "
        "from pro_profiles where id = $1", pro_id) or {}
    from services import contract_pdf
    pdf = contract_pdf.render(contract, customer, business)
    name = "".join(ch if ch.isalnum() else "-" for ch in (contract.get("title") or "vertrag"))[:60]
    return Response(content=pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'inline; filename="vertragsuebersicht-{name}.pdf"',
        "Cache-Control": "no-store"})


@router.get("/{contract_id}/visits")
async def contract_visits(contract_id: str, upcoming: bool = False,
                          user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    if not await repo.get(pro_id, contract_id):
        raise HTTPException(404, "Contract not found")
    return {"visits": await repo.visits(pro_id, contract_id, upcoming_only=upcoming)}


@router.post("/{contract_id}/generate")
async def generate_visits(contract_id: str,
                          days: int = Query(default=90, ge=1, le=MAX_HORIZON_DAYS),
                          user: dict = Depends(get_current_user)):
    """Materialise upcoming visits. Safe to call repeatedly and concurrently.

    Reports created and skipped separately so a second run is visibly a no-op
    rather than looking like a failure.
    """
    pro_id = await require_pro_id(user)
    try:
        country = await repo.pro_country(pro_id)
        return await repo.generate(pro_id, contract_id,
                                   local_time.today(country) + timedelta(days=days))
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
