"""Recurring service contracts and the visits they generate.

The plan calls this the highest-LTV scenario in all five trades: a
Hausverwaltung with twelve fortnightly sites is worth more than any single
renovation, and it is the case a quote-and-invoice tool without a schedule
cannot serve at all.

A contract is not a job. It is the rule that produces jobs — one per visit,
each a normal row on the spine, so a visit carries tasks, photos, a timer and
an invoice exactly like any other work. Nothing downstream needs to know it
came from a contract.
"""
from __future__ import annotations

import json

from datetime import date, datetime, time, timedelta
from typing import Any, Optional

from db import pg
from repositories import ownership
from services import local_time

# Cadences that produce dates on their own. Seasonal and on-demand do not:
# Winterdienst is triggered by snow, not by the calendar, and inventing dates
# for it would fill the planner with visits nobody will make.
AUTOMATIC = {"weekly": 7, "fortnightly": 14}
MONTHLY_STEP = {"monthly": 1, "quarterly": 3, "yearly": 12}
# Migration 084 (E25): the step is the contract's own `interval_months`.
EVERY_N = "every_n_months"


def month_step(contract: dict) -> Optional[int]:
    """Months between visits, or None for a cadence that is not monthly."""
    cadence = contract.get("cadence")
    if cadence == EVERY_N:
        n = contract.get("interval_months")
        return int(n) if n and int(n) > 0 else None
    return MONTHLY_STEP.get(cadence)


def _add_months(d: date, months: int) -> date:
    """Same day next month, clamped to the month's length.

    A contract starting on the 31st visits on the 30th in April and the 28th
    in February. Clamping rather than rolling into the next month keeps a
    monthly visit inside the month it belongs to, which is what the invoice
    period assumes.
    """
    total = (d.year * 12 + d.month - 1) + months
    year, month = divmod(total, 12)
    month += 1
    last = (date(year + (month == 12), (month % 12) + 1, 1) - timedelta(days=1)).day
    return date(year, month, min(d.day, last))


def visit_dates(contract: dict, until: date, *, start_from: Optional[date] = None) -> list[date]:
    """Dates this contract is due, up to and including `until`.

    Pure, so it can be reasoned about and tested without a database.
    """
    cadence = contract["cadence"]
    starts_on: date = contract["starts_on"]
    ends_on: Optional[date] = contract.get("ends_on")

    horizon = min(until, ends_on) if ends_on else until
    cursor = starts_on
    weekday = contract.get("weekday")

    if cadence in AUTOMATIC and weekday is not None:
        # Shift the first visit forward to the contracted weekday. Monday is 0
        # in both Python and the column, so no translation is needed.
        cursor += timedelta(days=(weekday - cursor.weekday()) % 7)

    out: list[date] = []

    if cadence in AUTOMATIC:
        step = AUTOMATIC[cadence]
        if start_from and cursor < start_from:
            gap = (start_from - cursor).days
            cursor += timedelta(days=((gap + step - 1) // step) * step)
        delta = timedelta(days=step)
        while cursor <= horizon:
            out.append(cursor)
            cursor += delta

    elif month_step(contract):
        # Every date is measured from the anchor, never from the previous
        # visit. Stepping month by month makes clamping stick: a contract
        # starting on the 31st clamps to 28 February and then stays on the
        # 28th for the rest of the year instead of returning to the 31st.
        months = month_step(contract)
        n = 0
        while True:
            visit = _add_months(cursor, n * months)
            if visit > horizon:
                break
            if not start_from or visit >= start_from:
                out.append(visit)
            n += 1

    # seasonal / on_demand intentionally produce nothing.
    return out


async def list_for_pro(pro_id: str, *, active: Optional[bool] = None) -> dict:
    where = ["c.pro_id = $1"]
    args: list[Any] = [pro_id]
    if active is not None:
        args.append(active)
        where.append(f"c.active = ${len(args)}")
    from repositories import period_billing
    # Migration 110: the net monthly price agreed for today, or the first
    # one still to come.
    price = ("""(select t.price_month from billing_terms t where t.recurring_contract_id = c.id
                 and t.billing <> 'per_visit' order by (t.valid_from <= current_date) desc,
                 case when t.valid_from <= current_date then t.valid_from end desc, t.valid_from
                 limit 1)""" if await period_billing.ready() else "null::numeric")
    rows = await pg.fetch(
        f"""
        select c.*, cu.name as customer_name, {price} as price_per_month,
               (select count(*) from jobs j
                 where j.recurring_contract_id = c.id and j.deleted_at is null) as visits_total,
               -- The same visits /api/jobs/counts calls "wartung": a
               -- cancelled or closed visit is not one still to come.
               (select count(*) from jobs j
                 where j.recurring_contract_id = c.id and j.deleted_at is null
                   and j.visit_date >= current_date
                   and j.status not in ('closed','cancelled')) as visits_upcoming
          from recurring_contracts c
          join customers cu on cu.id = c.customer_id and cu.pro_id = c.pro_id
         where {' and '.join(where)}
         order by c.active desc, c.title
        """, *args)
    return {"contracts": rows, "total": len(rows)}


async def get(pro_id: str, contract_id: str) -> Optional[dict]:
    return await pg.fetchrow(
        "select * from recurring_contracts where id = $1 and pro_id = $2",
        contract_id, pro_id)


def _jsonb(payload: dict) -> dict:
    """checklist is a jsonb column and the pool has no JSON codec: send it as
    JSON text, or asyncpg refuses the list ("expected str") with a 500."""
    if isinstance(payload.get("checklist"), (list, dict)):
        payload["checklist"] = json.dumps(payload["checklist"], ensure_ascii=False)
    return payload


async def create(pro_id: str, data: dict) -> dict:
    payload = {k: v for k, v in data.items() if v is not None}
    await ownership.require(pro_id, customer_id=payload.get("customer_id"))
    payload["pro_id"] = pro_id
    sql, args = pg.build_insert("recurring_contracts", _jsonb(payload))
    return await pg.fetchrow(sql, *args)


async def update(pro_id: str, contract_id: str, data: dict,
                 clear: tuple = ()) -> Optional[dict]:
    """`clear`: fields sent as null on purpose (an open-ended contract again,
    no price per visit); everything else that is None is left alone."""
    payload = {k: v for k, v in data.items() if v is not None}
    payload.update({k: None for k in clear})
    if not payload:
        return await get(pro_id, contract_id)
    # Migration 084: only every_n_months carries a month count, so leaving it
    # clears it in the same statement (the check allows no other order).
    if payload.get("cadence") and payload["cadence"] != EVERY_N:
        payload["interval_months"] = None
    await ownership.require(pro_id, **ownership.changed(
        await get(pro_id, contract_id), customer_id=payload.get("customer_id")))
    sql, args = pg.build_update("recurring_contracts", _jsonb(payload),
                                "id = $1 and pro_id = $2", [contract_id, pro_id])
    return await pg.fetchrow(sql, *args)


# A contract with no agreed time still has to land somewhere on the calendar,
# or /appointments never shows it. Early morning for an hour is the commonest
# Wartung slot; the pro drags it like any other appointment.
DEFAULT_VISIT_TIME = time(8, 0)
DEFAULT_VISIT_MINUTES = 60

# How far ahead the planner is kept filled. The daily run tops it up, so the
# horizon rolls forward a day at a time.
HORIZON_DAYS = 90

# Changing any of these can move or remove visits that already exist.
SCHEDULE_FIELDS = {"cadence", "weekday", "starts_on", "ends_on", "active",
                   "visit_time", "visit_minutes", "interval_months"}

# A generated visit nobody has done anything with yet. Only these may be moved
# or removed when the contract changes: a visit that was started, finished,
# moved by hand or billed is a fact, not a forecast.
_UNTOUCHED = """
    j.status = 'scheduled' and j.started_at is null and j.completed_at is null
    and j.deleted_at is null
    and not exists (select 1 from invoices i where i.job_id = j.id)
"""


async def pro_country(pro_id: str) -> str:
    return (await pg.fetchval(
        "select coalesce(nullif(invoice_country, ''), nullif(business_country, ''), 'AT') "
        "from pro_profiles where id = $1", pro_id)) or "AT"


def visit_slot(contract: dict, visit: date, country: str) -> tuple[datetime, datetime]:
    """Start and end of one visit, in the business's own time zone.

    Built from the local wall-clock time, so a visit at 08:00 stays at 08:00
    across the change to and from summer time instead of drifting an hour.
    """
    start = datetime.combine(visit, contract.get("visit_time") or DEFAULT_VISIT_TIME,
                             tzinfo=local_time.zone(country))
    minutes = contract.get("visit_minutes") or DEFAULT_VISIT_MINUTES
    return start, start + timedelta(minutes=minutes)


async def generate(pro_id: str, contract_id: str, until: date) -> dict:
    """Materialise visits up to `until`. Safe to run repeatedly.

    Idempotence comes from a unique index on (recurring_contract_id,
    visit_date) rather than from checking first: two runs racing each other —
    a cron and a pro pressing the button — would both pass a check and both
    insert. `on conflict do nothing` cannot.

    Past dates are skipped. Generating a visit for last Tuesday would put work
    in the planner that nobody is going to do, and would bill for it.

    Each visit gets a start and end time. Without one the calendar, which is
    read by scheduled_start, never showed a visit at all.
    """
    contract = await get(pro_id, contract_id)
    if not contract:
        raise LookupError("Contract not found")
    if not contract["active"]:
        return {"created": 0, "skipped": 0, "dates": [], "reason": "contract is inactive"}

    country = await pro_country(pro_id)
    today = local_time.today(country)
    wanted = [d for d in visit_dates(dict(contract), until, start_from=today)]
    created: list[str] = []
    for visit in wanted:
        start, end = visit_slot(dict(contract), visit, country)
        row = await pg.fetchrow(
            """
            insert into jobs (pro_id, customer_id, mode, status, title,
                              description, recurring_contract_id, visit_date, source,
                              scheduled_start, scheduled_end)
            values ($1, $2, 'recurring', 'scheduled', $3, $4, $5, $6, 'repeat', $7, $8)
            on conflict do nothing
            returning id::text
            """,
            pro_id, contract["customer_id"], contract["title"],
            contract.get("description") or "", contract_id, visit, start, end)
        if row:
            created.append(visit.isoformat())

    return {"created": len(created), "skipped": len(wanted) - len(created),
            "dates": created, "horizon": until.isoformat()}


async def sync(pro_id: str, contract_id: str, *, previous: Optional[dict] = None,
               days: int = HORIZON_DAYS) -> dict:
    """Bring the planned visits in line with the contract as it now stands.

    Run on create and on every change. Generation alone only ever adds, so
    moving a contract from Wednesday to Thursday used to leave the Wednesday
    visits standing beside the new ones, and ending a contract left its future
    visits in the planner.

    Only untouched future visits are removed or retimed. A visit whose time
    the pro moved by hand keeps it: it is retimed only if it still sits in
    the slot the previous version of the contract gave it.
    """
    contract = await get(pro_id, contract_id)
    if not contract:
        raise LookupError("Contract not found")
    country = await pro_country(pro_id)
    today = local_time.today(country)
    future = await pg.fetch(
        f"""
        select j.id::text as id, j.visit_date, j.scheduled_start, j.scheduled_end
          from jobs j
         where j.recurring_contract_id = $1 and j.pro_id = $2
           and j.visit_date >= $3 and {_UNTOUCHED}
        """, contract_id, pro_id, today)
    # At least as far ahead as visits already exist. A pro who generated a
    # year ahead by hand otherwise lost everything past day 90 the moment
    # they changed only the time or length of a visit.
    until = max([today + timedelta(days=days)] + [v["visit_date"] for v in future])
    keep = set(visit_dates(dict(contract), until, start_from=today)) if contract["active"] else set()

    from services import visit_reminders
    confirmable = await visit_reminders.ready()
    removed = 0
    retimed = 0
    for v in future:
        if v["visit_date"] not in keep:
            await pg.execute(
                "update jobs set deleted_at = now() where id = $1 and pro_id = $2",
                v["id"], pro_id)
            removed += 1
            continue
        if previous is None:
            continue
        old_start, old_end = visit_slot(dict(previous), v["visit_date"], country)
        new_start, new_end = visit_slot(dict(contract), v["visit_date"], country)
        # Still in the slot the old contract gave it (start and end), so not
        # moved by hand; and the slot changed in either start or length —
        # comparing the start alone left a new duration unapplied.
        in_old_slot = v["scheduled_start"] is None or (
            v["scheduled_start"] == old_start and v["scheduled_end"] == old_end)
        if in_old_slot and (v["scheduled_start"] != new_start
                            or v["scheduled_end"] != new_end):
            # Moved by the contract, so a confirmed date is open again (114).
            reset = ", visit_confirmed_at = null" if confirmable else ""
            await pg.execute(
                f"update jobs set scheduled_start = $3, scheduled_end = $4, title = $5{reset} "
                "where id = $1 and pro_id = $2",
                v["id"], pro_id, new_start, new_end, contract["title"])
            retimed += 1

    out = await generate(pro_id, contract_id, until)
    out.update({"removed": removed, "retimed": retimed})
    return out


async def top_up_all(days: int = HORIZON_DAYS) -> dict:
    """Keep every active contract's planner filled `days` ahead.

    The scheduled run behind the page's promise that visits appear by
    themselves. Before this, visits existed only up to the day the pro last
    pressed "generate", and then quietly ran out.

    One failing contract is logged and skipped; it must not stop the rest.
    """
    import logging
    log = logging.getLogger(__name__)
    rows = await pg.fetch(
        # Only contracts whose customer is still the same business's and not
        # deleted: anything else is refused by the tenant foreign key anyway.
        "select c.id::text as id, c.pro_id::text as pro_id from recurring_contracts c "
        "join customers cu on cu.id = c.customer_id and cu.pro_id = c.pro_id "
        "and cu.deleted_at is null "
        "where c.active and c.cadence = any($1::text[])",
        list(AUTOMATIC) + list(MONTHLY_STEP) + [EVERY_N])
    created = failed = 0
    for r in rows:
        try:
            country = await pro_country(r["pro_id"])
            res = await generate(r["pro_id"], r["id"],
                                 local_time.today(country) + timedelta(days=days))
            created += res.get("created", 0)
        except Exception:  # noqa: BLE001 — one bad contract must not stop the run
            failed += 1
            log.exception("recurring top-up failed for contract %s", r["id"])
    return {"contracts": len(rows), "visits_created": created, "failed": failed}


async def visits(pro_id: str, contract_id: str, *, upcoming_only: bool = False) -> list[dict]:
    clause = "and j.visit_date >= current_date" if upcoming_only else ""
    from repositories import period_billing
    from services import visit_reminders
    mode = period_billing.visit_billing_sql("j", await period_billing.ready())
    # Migration 114: whether the date is agreed, and when the customer was
    # last written to about it.
    planned = ("""j.visit_confirmed_at,
               (select max(d.created_at) from document_deliveries d
                 where d.job_id = j.id and d.pro_id = j.pro_id and d.doc_type = 'visit'
                   and d.status not in ('failed', 'bounced')) as customer_mailed_at,"""
               if await visit_reminders.ready() else "")
    return await pg.fetch(
        f"""
        select j.id::text, j.job_number, j.visit_date, j.status, j.completed_at,
               j.scheduled_start, {planned}
               -- Billed with its month or quarter: not one to invoice alone.
               {mode} <> 'per_visit' as by_period
          from jobs j
          join recurring_contracts c on c.id = j.recurring_contract_id
         where c.id = $1 and c.pro_id = $2 and j.deleted_at is null {clause}
         order by j.visit_date
        """, contract_id, pro_id)
