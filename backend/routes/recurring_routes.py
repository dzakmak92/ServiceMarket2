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
from contextlib import asynccontextmanager
from datetime import date, time, timedelta
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from auth import get_current_user
from db import pg
from repositories import period_billing
from repositories import recurring as repo
from services import plan_guard, visit_reminders
from routes._pro import require_pro_id, user_uuid
from services import estimator, local_time

router = APIRouter(prefix="/recurring", tags=["recurring"])

# yearly and every_n_months: migration 084 (E25) — a Thermenwartung comes back
# once a year, and every_n_months carries its n in `interval_months`.
CADENCE = ("^(weekly|fortnightly|monthly|quarterly|seasonal|on_demand"
           "|yearly|every_n_months)$")
BILLING = "^(per_visit|monthly|quarterly)$"
# Monthly and quarterly need a price per month and a day from which it counts;
# repositories/period_billing.py drafts their invoices (migration 110). A
# contract saved with them before that has no monthly price: it is still read,
# and nothing is billed for it until a price is entered.
PERIOD_BILLING = ("monthly", "quarterly")
PERIOD_BILLING_NOT_READY = ("Monatliche oder quartalsweise Abrechnung ist noch nicht verfügbar "
                            "(Migration 110 fehlt). Bitte „pro Termin“ wählen.")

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
    # Monthly / quarterly billing: the net price per month (also for a
    # quarter) and the day it counts from (default: the contract's start).
    price_per_month: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    billing_from: Optional[date] = None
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
    # Migration 114: a notice in the app this many days before a visit that
    # is not scheduled yet (0: none), and the customer's e-mail about a
    # scheduled one, off unless switched on.
    remind_days: Optional[int] = Field(default=None, ge=0, le=60)
    remind_customer: Optional[bool] = None
    remind_customer_days: Optional[int] = Field(default=None, ge=1, le=30)


class ContractPatch(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    cadence: Optional[str] = Field(default=None, pattern=CADENCE)
    weekday: Optional[int] = Field(default=None, ge=0, le=6)
    price_per_visit: Optional[float] = Field(default=None, ge=0)
    billing: Optional[str] = Field(default=None, pattern=BILLING)
    price_per_month: Optional[Decimal] = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    billing_from: Optional[date] = None
    checklist: Optional[list] = None
    starts_on: Optional[date] = None
    ends_on: Optional[date] = None
    active: Optional[bool] = None
    visit_time: Optional[time] = None
    visit_minutes: Optional[int] = Field(default=None, ge=15, le=720)
    interval_months: Optional[int] = Field(default=None, ge=1, le=60)
    notice_terms: Optional[str] = Field(default=None, max_length=1000)
    # Migration 114: a notice in the app this many days before a visit that
    # is not scheduled yet (0: none), and the customer's e-mail about a
    # scheduled one, off unless switched on.
    remind_days: Optional[int] = Field(default=None, ge=0, le=60)
    remind_customer: Optional[bool] = None
    remind_customer_days: Optional[int] = Field(default=None, ge=1, le=30)


# Kept in billing_terms, not on the contract row.
TERM_FIELDS = {"price_per_month", "billing_from"}


@asynccontextmanager
async def _billing_answers():
    """What period billing refuses, in words the form can show."""
    try:
        yield
    except LookupError as e:
        raise HTTPException(404, str(e))
    except period_billing.Conflict as e:
        raise HTTPException(409, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))


REMIND_FIELDS = {"remind_days", "remind_customer", "remind_customer_days"}


async def _check_reminders(fields: dict) -> None:
    if REMIND_FIELDS & set(fields) and not await visit_reminders.ready():
        raise HTTPException(422, "Erinnerungen an Wartungstermine sind noch nicht verfügbar "
                                 "(Migration 114 fehlt).")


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
        raise HTTPException(400, "Das Ende des Vertrags liegt vor dem Beginn.")
    if body.cadence in ("weekly", "fortnightly") and body.weekday is None:
        # Without it the visit day is whatever weekday starts_on happens to
        # fall on, which is rarely what was agreed.
        raise HTTPException(400, "weekly and fortnightly contracts need a weekday")
    _check_interval(body.cadence, body.interval_months)
    if body.billing in PERIOD_BILLING and not await period_billing.ready():
        raise HTTPException(422, PERIOD_BILLING_NOT_READY)
    await _check_reminders(body.model_dump(exclude_none=True))
    async with _billing_answers(), plan_guard.creating(user, pro_id, "wartung"), \
            pg.bound_transaction():
        row = await repo.create(pro_id, body.model_dump(exclude_none=True, exclude=TERM_FIELDS))
        if body.billing in PERIOD_BILLING:
            await period_billing.set_contract_billing(
                str(row["id"]), billing=body.billing, price=body.price_per_month,
                valid_from=body.billing_from, user_id=await user_uuid(user), new=True)
            row["price_per_month"] = body.price_per_month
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
    patch = body.model_dump(exclude_none=True, exclude=TERM_FIELDS)
    await _check_reminders(patch)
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
        raise HTTPException(400, "Das Ende des Vertrags liegt vor dem Beginn.")
    if patch.get("cadence", previous["cadence"]) in ("weekly", "fortnightly") \
            and patch.get("weekday", previous["weekday"]) is None:
        raise HTTPException(400, "weekly and fortnightly contracts need a weekday")
    # A new cadence brings its own n (or none); otherwise the stored one stands.
    _check_interval(patch.get("cadence", previous["cadence"]),
                    patch.get("interval_months",
                              None if "cadence" in patch else previous.get("interval_months")))
    if not await period_billing.ready():
        if patch.get("billing") in PERIOD_BILLING and patch["billing"] != previous.get("billing"):
            raise HTTPException(422, PERIOD_BILLING_NOT_READY)
        row = await repo.update(pro_id, contract_id, patch, clear=clear)
    else:
        # The rhythm and the monthly price go to the history first, which
        # may refuse; the contract and its billing change together or not.
        billing = patch.pop("billing", None)
        async with _billing_answers(), period_billing.guarded(contract_id) as held:
            await period_billing.check_dates("recurring", contract_id, start=starts, end=ends,
                                             old_end=held["ends_on"])
            row = await repo.update(pro_id, contract_id, patch, clear=clear)
            by = await user_uuid(user)
            if starts:
                await period_billing.move_start(contract_id, starts)
            if billing or body.price_per_month is not None:
                await period_billing.set_contract_billing(
                    contract_id, billing=billing or previous["billing"], price=body.price_per_month,
                    valid_from=body.billing_from, user_id=by)
            if "active" in patch and patch["active"] != held["active"]:
                await period_billing.set_contract_paused(contract_id, not patch["active"], by,
                                                         ended_on=held["ends_on"])
            row = await repo.get(pro_id, contract_id)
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


@router.get("/{contract_id}/billing")
async def contract_billing(contract_id: str, user: dict = Depends(get_current_user)):
    """Billing by period: the agreed rhythm and price with their history,
    every drafted period and where its invoice stands, and what is due."""
    pro_id = await require_pro_id(user)
    contract = await repo.get(pro_id, contract_id)
    if not contract:
        raise HTTPException(404, "Contract not found")
    if not await period_billing.ready():
        return {"billing": contract["billing"], "terms": [], "periods": [], "due": [], "next": None}
    return period_billing.as_json({"billing": contract["billing"],
                                   **await period_billing.overview("recurring", contract_id)})


async def _own(pro_id: str, contract_id: str) -> None:
    if not await repo.get(pro_id, contract_id):
        raise HTTPException(404, "Contract not found")
    if not await period_billing.ready():
        raise HTTPException(422, PERIOD_BILLING_NOT_READY)


@router.post("/{contract_id}/billing/drafts")
async def create_period_drafts(contract_id: str, user: dict = Depends(get_current_user)):
    """Draft every due period now instead of waiting for the night. Pressed
    twice it makes nothing twice."""
    await _own(await require_pro_id(user), contract_id)
    async with _billing_answers():
        made = await period_billing.create_due("recurring", contract_id, user)
    return period_billing.as_json({"created": len(made), "drafts": made})


@router.post("/{contract_id}/billing/periods/{period_id}/redraft", status_code=201)
async def redraft_period(contract_id: str, period_id: str, user: dict = Depends(get_current_user)):
    """A period whose draft was deleted or whose invoice was cancelled."""
    await _own(await require_pro_id(user), contract_id)
    async with _billing_answers():
        return period_billing.as_json(
            await period_billing.redraft("recurring", contract_id, period_id, user))


@router.delete("/{contract_id}/billing/terms/{term_id}")
async def remove_billing_term(contract_id: str, term_id: str, user: dict = Depends(get_current_user)):
    """Take back a price or rhythm that is not in force yet."""
    await _own(await require_pro_id(user), contract_id)
    async with _billing_answers():
        await period_billing.remove_contract_term(contract_id, term_id)
    return {"ok": True}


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
    if await period_billing.ready():
        contract = {**contract, "price_per_month": await period_billing.price_today(contract_id)}
    from services import contract_pdf
    pdf = contract_pdf.render(contract, customer, business)
    return Response(content=pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'inline; filename="{contract_pdf.filename(contract.get("title"))}"',
        "Cache-Control": "no-store"})


@router.get("/{contract_id}/visits")
async def contract_visits(contract_id: str, upcoming: bool = False,
                          user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    if not await repo.get(pro_id, contract_id):
        raise HTTPException(404, "Contract not found")
    return {"visits": await repo.visits(pro_id, contract_id, upcoming_only=upcoming)}


@router.post("/{contract_id}/visits/{job_id}/confirm")
async def confirm_visit(contract_id: str, job_id: str, user: dict = Depends(get_current_user)):
    """"Termin steht": the date of this visit is agreed with the customer.
    The visit then counts as scheduled (services/visit_reminders)."""
    pro_id = await require_pro_id(user)
    if not await visit_reminders.ready():
        raise HTTPException(503, "Migration 114 fehlt.")
    row = await visit_reminders.confirm(pro_id, contract_id, job_id)
    if not row:
        raise HTTPException(404, "Visit not found")
    return row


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
