"""Due periods become draft invoices: once per contract and period.

One engine for two sources (migration 110; the rules are in
services/period_billing.py):

    "recurring"  a tenant's Wartungsvertrag with monthly or quarterly billing
    "abo"        ServiceMarket's own Abo with a business, invoiced by the
                 owner's own business account (services/abo.py)

A draft is all this makes. Nothing here issues or sends an invoice.

Why a period cannot be drafted twice: every write locks the contract row
first, and billing_periods has a unique key per contract and period. Each
period commits on its own, so a run that is cut off, or one after days of
downtime, goes on where the last one stopped. A deleted draft leaves its
row behind (invoice_id null), so the period is not offered again until
someone asks for it (`redraft`).
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
from typing import Any, AsyncIterator, Awaitable, Callable, Optional

from db import pg
from repositories import books, invoices
from services import local_time, period_billing as rules, plan_guard

log = logging.getLogger(__name__)

COLUMN = {"recurring": "recurring_contract_id", "abo": "abo_id"}
# A typing slip in the year must not draft hundreds of invoices.
MAX_BACK_MONTHS = 24
# Nor may one put a price into the year 9999.
MAX_AHEAD_MONTHS = rules.MAX_AHEAD_MONTHS


class Conflict(ValueError):
    """The change would contradict a period that already has an invoice, or
    history that is already in force. Answered 409."""


_ready = False


async def ready() -> bool:
    """Whether migration 110 is applied. Until then contracts are billed per
    visit as before and no Abo exists."""
    global _ready
    if not _ready:
        try:
            _ready = bool(await pg.fetchval("select to_regclass('billing_periods') is not null"))
        except Exception:  # noqa: BLE001 — no database: the route's own query answers
            return False
    return _ready


# ── reading ────────────────────────────────────────────────────────────

def _term(r: dict) -> rules.Term:
    return rules.Term(valid_from=r["valid_from"], billing=r["billing"], price=r["price_month"],
                      paused=r["paused"], plan=r.get("plan"))


async def term_rows(kind: str, source_id: str) -> list[dict]:
    return await pg.fetch(
        "select id::text as id, valid_from, billing, price_month, paused, plan, created_at "
        f"from billing_terms where {COLUMN[kind]} = $1 order by valid_from", source_id)


async def terms_of(kind: str, source_id: str) -> list[rules.Term]:
    return [_term(r) for r in await term_rows(kind, source_id)]


async def period_rows(kind: str, source_id: str) -> list[dict]:
    """Every recorded period with where its invoice stands: draft, issued,
    cancelled (storniert) or deleted (the draft is gone)."""
    return await pg.fetch(
        f"""
        select b.id::text as id, b.pro_id::text as pro_id, b.period_start, b.period_end,
               b.service_start, b.service_end, b.amount_net,
               i.id::text as invoice_id, i.invoice_number,
               case when i.id is null then 'deleted'
                    when i.cancelled_at is not null then 'cancelled'
                    when i.status = 'draft' then 'draft' else 'issued' end as state
          from billing_periods b left join invoices i on i.id = b.invoice_id
         where b.{COLUMN[kind]} = $1 order by b.period_start desc
        """, source_id)


def live(rows: list[dict]) -> list[dict]:
    return [r for r in rows if r["state"] in ("draft", "issued")]


async def load(kind: str, source_id: str, *, lock: bool = False) -> Optional[dict]:
    """The contract as the engine needs it: who invoices whom, for what,
    from when to when. `blocked` names why no draft can be made."""
    tail = " for update" if lock else ""
    if kind == "recurring":
        c = await pg.fetchrow(
            "select id::text as id, pro_id::text as pro_id, customer_id::text as customer_id, "
            f"title, starts_on, ends_on, billing, active from recurring_contracts where id = $1{tail}",
            source_id)
        if not c:
            return None
        gone = await pg.fetchval(
            "select deleted_at is not null from customers where id = $1", c["customer_id"])
        return {**c, "kind": kind, "first": c["starts_on"], "last": c["ends_on"],
                "label": f"Wartungsvertrag {c['title']}", "line_kind": "labor",
                "blocked": "customer" if gone else None}
    from services import abo
    a = await pg.fetchrow(
        f"select a.*, a.id::text as id, a.pro_id::text as tenant_id from abo_subscriptions a "
        f"where a.id = $1{tail}", source_id)
    if not a:
        return None
    issuer = await abo.issuer_id()
    return {"kind": kind, "id": a["id"], "pro_id": issuer, "tenant_id": a["tenant_id"],
            "customer_id": str(a["customer_id"]) if a["customer_id"] else None,
            "first": max(a["starts_on"], a["billing_from"]) if a["billing_from"] else None,
            "last": a["ends_on"], "label": "ServiceMarket Abo", "line_kind": "other",
            "blocked": ("not_billed" if not a["billing_from"] else None if issuer else "issuer")}


def check_ahead(value: Optional[date], today: date, label: str) -> None:
    if value and value > rules.add_months(today, MAX_AHEAD_MONTHS):
        raise ValueError(f"„{label}“ liegt mehr als {MAX_AHEAD_MONTHS} Monate in der Zukunft.")


async def country_of(pro_id: Optional[str]) -> str:
    if not pro_id:
        return "AT"
    from repositories import recurring
    return await recurring.pro_country(pro_id)


async def open_periods(src: dict, *, due_only: bool, limit: int = 0,
                       recorded: Optional[list[dict]] = None,
                       today: Optional[date] = None) -> list[rules.Period]:
    if src["blocked"] == "not_billed":
        return []
    rows = recorded if recorded is not None else await period_rows(src["kind"], src["id"])
    return rules.periods(
        await terms_of(src["kind"], src["id"]), first=src["first"], last=src["last"],
        today=today or local_time.today(await country_of(src["pro_id"])),
        recorded=[(r["period_start"], r["period_end"]) for r in rows],
        due_only=due_only, limit=limit)


async def _own_visits(contract_id: str, start: date, end: date) -> int:
    """Visits inside a period that carry an invoice of their own (extra work,
    or a visit billed by hand): a reason to look twice, not to refuse."""
    return int(await pg.fetchval(
        "select count(*) from jobs j where j.recurring_contract_id = $1 and j.deleted_at is null "
        "and j.visit_date between $2 and $3 and exists (select 1 from invoices i "
        "where i.job_id = j.id and i.cancelled_at is null and i.type <> 'storno')",
        contract_id, start, end) or 0)


def _now(src: dict, terms: list[rules.Term], row: dict) -> tuple:
    """What a recorded period comes to by today's contract: first day, last
    day, amount; (None, None, 0) when nothing in it is billable."""
    segs = rules.segments(terms, row["period_start"], row["period_end"],
                          first=src["first"], last=src["last"])
    p = rules.Period(row["period_start"], row["period_end"], tuple(segs))
    return (p.service_start, p.service_end, p.amount) if segs and p.amount > 0 else (None, None, Decimal("0.00"))


def _over_on(src: dict, row: dict) -> date:
    """The last day a period can still gain: its end, or the contract's."""
    return min(row["period_end"], src["last"]) if src["last"] else row["period_end"]


def _redraft_now(src: dict, terms: list[rules.Term], row: dict, today: date) -> Optional[dict]:
    """What "Neuer Entwurf" would bill now for a period without a live
    invoice. The contract may have gone on, or been cut, since the first
    draft: `changed`. `ready_on` is set while the period is not over."""
    if row["state"] in ("draft", "issued") or src["blocked"] == "not_billed":
        return None
    a, b, amount = _now(src, terms, row)
    over = _over_on(src, row)
    return {"service_start": a, "service_end": b, "amount": amount,
            "changed": (a, b, amount) != (row["service_start"], row["service_end"], row["amount_net"]),
            "ready_on": over + rules.DAY if a and over >= today else None}


async def overview(kind: str, source_id: str) -> Optional[dict]:
    """Everything a billing screen shows for one contract."""
    src = await load(kind, source_id)
    if not src:
        return None
    today = local_time.today(await country_of(src["pro_id"]))
    terms = await term_rows(kind, source_id)
    rows = await period_rows(kind, source_id)
    ahead = await open_periods(src, due_only=False, recorded=rows, today=today)
    ts = [_term(t) for t in terms]

    def is_due(p: rules.Period) -> bool:
        return (min(p.end, src["last"]) if src["last"] else p.end) < today

    async def shape(start, end, a, b, amount, **more) -> dict:
        return {"start": start, "end": end, "service_start": a, "service_end": b,
                "amount": amount,
                # Drafts carry no date, so a closed month never blocks one;
                # the service then lies in a period that is already filed.
                "locked": (await books.locked_label(src["pro_id"], b)) if src["pro_id"] else None,
                "own_visits": await _own_visits(source_id, a, b) if kind == "recurring" else 0,
                **more}

    out_rows = [await shape(r["period_start"], r["period_end"], r["service_start"],
                            r["service_end"], r["amount_net"], id=r["id"], state=r["state"],
                            invoice_id=r["invoice_id"], invoice_number=r["invoice_number"],
                            redraft=_redraft_now(src, ts, r, today))
                for r in rows]
    due = [await shape(p.start, p.end, p.service_start, p.service_end, p.amount)
           for p in ahead if is_due(p)]
    nxt = next((p for p in ahead if not is_due(p)), None)
    pro = await pg.fetchrow(
        "select is_kleinunternehmer from pro_profiles where id = $1", src["pro_id"]) if src["pro_id"] else None
    foreign = False
    if src["customer_id"] and src["pro_id"]:
        cust = await pg.fetchval("select country from customers where id = $1", src["customer_id"])
        foreign = bool(cust and cust != await country_of(src["pro_id"]))
    return {
        "terms": [{**t, "future": t["valid_from"] > today} for t in terms],
        "periods": out_rows, "due": due,
        "next": await shape(nxt.start, nxt.end, nxt.service_start, nxt.service_end, nxt.amount)
        if nxt else None,
        "blocked": src["blocked"],
        "small_business": bool((pro or {}).get("is_kleinunternehmer")),
        "foreign_customer": foreign,
    }


# ── making drafts ──────────────────────────────────────────────────────

async def _actor(pro_id: str, user: Optional[dict]) -> dict:
    """Whose plan limits count. In the nightly run nobody is signed in: the
    business itself, and an admin's business is not limited."""
    if user is not None:
        return user
    return {"role": "admin"} if await plan_guard.owner_is_admin(pro_id) else {}


async def _draft(src: dict, period: rules.Period) -> dict:
    customer_id = src["customer_id"]
    names: dict = {}
    if src["kind"] == "abo":
        from services import abo, plan_catalog
        customer_id = await abo.ensure_customer(src["id"], src["pro_id"], src["tenant_id"])
        names = plan_catalog.names(await plan_catalog.items())
    return await invoices.create_draft(
        src["pro_id"], customer_id=customer_id,
        lines=rules.invoice_lines(src["label"], period.segments, kind=src["line_kind"],
                                  country=await country_of(src["pro_id"]), plan_names=names),
        service_date_start=period.service_start, service_date_end=period.service_end)


async def create_next(kind: str, source_id: str, user: Optional[dict] = None,
                      today: Optional[date] = None,
                      on_made: Optional[Callable[[str], Awaitable[None]]] = None) -> Optional[dict]:
    """The oldest due period's draft, or None when nothing is due. One
    transaction: the period row, its invoice and what `on_made` writes for
    the invoicing business exist together or not at all. Raises plan_guard.PlanRefused when the plan allows no new Rechnung;
    the period then stays due."""
    src = await load(kind, source_id)
    if not src or src["blocked"]:
        return None
    # Asked before the lock and the plan, so a contract with nothing due
    # costs no transaction and no refusal.
    if not await open_periods(src, due_only=True, limit=1, today=today):
        return None
    async with plan_guard.creating(await _actor(src["pro_id"], user), src["pro_id"], "rechnungen"):
        async with pg.bound_transaction():
            src = await load(kind, source_id, lock=True)
            if not src or src["blocked"]:
                return None
            due = await open_periods(src, due_only=True, limit=1, today=today)
            if not due:
                return None              # another run was faster
            p = due[0]
            row = await pg.fetchval(
                f"insert into billing_periods (pro_id, {COLUMN[kind]}, period_start, period_end, "
                "service_start, service_end, amount_net) values ($1, $2, $3, $4, $5, $6, $7) "
                "on conflict do nothing returning id", src["pro_id"], source_id, p.start, p.end,
                p.service_start, p.service_end, p.amount)
            if not row:
                return None
            inv = await _draft(src, p)
            await pg.execute("update billing_periods set invoice_id = $2 where id = $1", row, inv["id"])
            if on_made:
                await on_made(src["pro_id"])
    return {"period_id": str(row), "invoice_id": str(inv["id"]), "pro_id": src["pro_id"],
            "start": p.start, "end": p.end, "amount": p.amount}


async def create_due(kind: str, source_id: str, user: Optional[dict] = None) -> list[dict]:
    """Every due period of one contract. At the plan's limit the drafts made
    so far stay; a refusal before the first one is raised."""
    made: list[dict] = []
    while True:
        try:
            one = await create_next(kind, source_id, user)
        except plan_guard.PlanRefused:
            if made:
                return made
            raise
        if not one:
            return made
        made.append(one)


async def redraft(kind: str, source_id: str, period_id: str, user: Optional[dict] = None) -> dict:
    """Draft a period again whose draft was deleted or whose invoice was
    cancelled. Only ever on request."""
    src = await load(kind, source_id)
    if not src:
        raise LookupError("Vertrag nicht gefunden")
    if src["blocked"]:
        raise Conflict("Für diesen Vertrag kann derzeit kein Entwurf erstellt werden.")
    async with plan_guard.creating(await _actor(src["pro_id"], user), src["pro_id"], "rechnungen"):
        async with pg.bound_transaction():
            src = await load(kind, source_id, lock=True)
            row = next((r for r in await period_rows(kind, source_id) if r["id"] == str(period_id)), None)
            if not row:
                raise LookupError("Zeitraum nicht gefunden")
            if row["state"] in ("draft", "issued"):
                raise Conflict("Für diesen Zeitraum gibt es bereits eine Rechnung.")
            segs = rules.segments(await terms_of(kind, source_id), row["period_start"],
                                  row["period_end"], first=src["first"], last=src["last"])
            p = rules.Period(row["period_start"], row["period_end"], tuple(segs))
            over = _over_on(src, row)
            if segs and over >= local_time.today(await country_of(src["pro_id"])):
                raise Conflict(f"Der Zeitraum läuft noch bis {rules.day_de(over)}. Ein neuer Entwurf ist "
                               f"ab {rules.day_de(over + rules.DAY)} möglich.")
            if not segs or p.amount <= 0:
                raise Conflict("In diesem Zeitraum ist nach dem heutigen Stand des Vertrags "
                               "nichts zu verrechnen.")
            inv = await _draft(src, p)
            await pg.execute(
                "update billing_periods set invoice_id = $2, service_start = $3, service_end = $4, "
                "amount_net = $5 where id = $1", row["id"], inv["id"], p.service_start,
                p.service_end, p.amount)
    return {"period_id": row["id"], "invoice_id": str(inv["id"]), "amount": p.amount}


async def run_due(progress: Optional[dict] = None) -> dict:
    """The nightly run over every contract and Abo. One that fails is logged
    and skipped. A backlog is worked off oldest first, period by period."""
    out = progress if progress is not None else {}
    out.update(period_drafts=0, period_blocked=0, period_failed=0)
    if not await ready():
        return out
    rows = await pg.fetch(
        "select distinct 'recurring' as kind, recurring_contract_id::text as id from billing_terms "
        "where recurring_contract_id is not null and billing <> 'per_visit' and not paused "
        "union all select 'abo', id::text from abo_subscriptions where billing_from is not null "
        "order by 1, 2")
    # Each business's one message of this run: how many drafts, and its id.
    # Written with every draft, so a run cut off has told what it made.
    told: dict[str, tuple[int, Optional[str]]] = {}
    for r in rows:
        try:
            while True:
                new: dict = {}

                async def tell(pro_id: str, new: dict = new) -> None:
                    n, note = told.get(pro_id, (0, None))
                    new[pro_id] = (n + 1, await _tell(pro_id, n + 1, note))

                if not await create_next(r["kind"], r["id"], on_made=tell):
                    break
                out["period_drafts"] += 1
                told.update(new)
        except plan_guard.PlanRefused:
            out["period_blocked"] += 1          # stays due; the screen says so
        except Exception:  # noqa: BLE001 — one bad contract must not stop the run
            out["period_failed"] += 1
            log.exception("period billing failed for %s %s", r["kind"], r["id"])
    return out


async def _tell(pro_id: str, n: int, note: Optional[str]) -> Optional[str]:
    """In the app only: the drafts wait there. The first draft of a run
    makes the message, the next ones raise its count."""
    title = "1 neuer Rechnungsentwurf" if n == 1 else f"{n} neue Rechnungsentwürfe"
    try:
        # A savepoint: a message that fails must not undo the draft.
        async with pg.bound_transaction():
            if note:
                await pg.execute("update notifications set title = $2 where id = $1", note, title)
                return note
            return await pg.fetchval(
                "insert into notifications (user_id, kind, title, body, link_to) "
                "select user_id, 'period_drafts', $2, $3, '/my-invoices' from pro_profiles where id = $1 "
                "returning id::text", pro_id, title,
                "Aus Ihren Verträgen mit monatlicher oder quartalsweiser Abrechnung. "
                "Bitte prüfen und selbst ausstellen; gesendet wurde nichts.")
    except Exception:  # noqa: BLE001
        log.exception("period billing: notification failed")
        return note


# ── changing terms and dates ───────────────────────────────────────────

def _fix(row: dict) -> str:
    return ("Bitte zuerst den Entwurf löschen." if row["state"] == "draft"
            else "Bitte zuerst die Rechnung stornieren.")


@asynccontextmanager
async def guarded(contract_id: str) -> AsyncIterator[dict]:
    """Wrap every change to a Wartungsvertrag's dates, prices or pause. Holds
    the contract's lock, and afterwards refuses the change when

    * a period with a live invoice would now come to other days or another
      amount, or
    * a visit that already has its own invoice, or could have had one, would
      now be billed with its period as well.

    Yields the contract as it was."""
    async with pg.bound_transaction():
        old = await load("recurring", contract_id, lock=True)
        if not old:
            raise LookupError("Vertrag nicht gefunden")
        was = await terms_of("recurring", contract_id)
        yield old
        new = await load("recurring", contract_id)
        now = await terms_of("recurring", contract_id)
        for r in live(await period_rows("recurring", contract_id)):
            if _now(old, was, r) != _now(new, now, r):
                span = rules.span_de(r["service_start"], r["service_end"])
                raise Conflict(f"Der Zeitraum {span} ist bereits verrechnet und würde sich dadurch "
                               f"ändern. {_fix(r)}")

        def with_period(ts: list[rules.Term], day: date) -> bool:
            # A paused day counts: its visits had no invoice of their own.
            t = rules.term_at(ts, day) or (ts[0] if ts else None)
            return bool(t and t.billing in rules.PERIODIC and t.price is not None)

        if now == was:
            return
        for v in await pg.fetch(
                "select j.visit_date as day from jobs j where j.recurring_contract_id = $1 "
                "and j.deleted_at is null and j.visit_date is not null and exists (select 1 from invoices i "
                "where i.job_id = j.id and i.cancelled_at is null and i.type <> 'storno') "
                "order by j.visit_date desc", contract_id):
            t = rules.term_at(now, v["day"])
            if t and t.billable and not with_period(was, v["day"]):
                raise Conflict(f"Der Termin vom {rules.day_de(v['day'])} hat bereits eine eigene Rechnung. "
                               "Die Abrechnung nach Zeitraum ist erst ab dem Tag danach möglich, sonst würde "
                               "dieselbe Leistung zweimal verrechnet.")


async def move_start(contract_id: str, start: date) -> None:
    """The contract now begins earlier: what was agreed first counts from
    there, or the added months would never be billed. Inside `guarded`."""
    rows = await term_rows("recurring", contract_id)
    if not rows or rows[0]["valid_from"] <= start:
        return
    today = local_time.today(await country_of((await load("recurring", contract_id))["pro_id"]))
    if _term(rows[0]).billable and start < rules.add_months(today, -MAX_BACK_MONTHS):
        raise ValueError(f"Der Beginn liegt mehr als {MAX_BACK_MONTHS} Monate zurück. So weit wird nicht "
                         "nach Zeitraum verrechnet.")
    await pg.execute("update billing_terms set valid_from = $2 where id = $1", rows[0]["id"], start)


async def check_dates(kind: str, source_id: str, *, start: date, end: Optional[date],
                      old_end: Optional[date]) -> None:
    """Refuse a start or end that contradicts a period that has an invoice."""
    for r in live(await period_rows(kind, source_id)):
        span = rules.span_de(r["service_start"], r["service_end"])
        fix = _fix(r)
        if start > r["service_start"] or (end and end < r["service_end"]):
            raise Conflict(f"Der Zeitraum {span} ist bereits verrechnet. {fix}")
        # The old end cut this period short: moving it would leave days of
        # the same month that no later period could bill.
        if old_end and end != old_end and r["period_start"] <= old_end < r["period_end"]:
            raise Conflict(f"Der letzte Zeitraum ({span}) ist mit dem bisherigen Ende verrechnet. {fix}")


async def add_term(kind: str, source_id: str, term: rules.Term, *, user_id: Optional[str],
                   today: date, end: Optional[date] = None) -> None:
    """Append to the history (the same start day replaces that entry). The
    caller holds the contract's lock."""
    v = term.valid_from
    if v < rules.add_months(today, -MAX_BACK_MONTHS):
        raise ValueError(f"„Gilt ab“ liegt mehr als {MAX_BACK_MONTHS} Monate zurück.")
    check_ahead(v, today, "Gilt ab")
    if end and v > end:
        raise ValueError("„Gilt ab“ liegt nach dem Ende des Vertrags.")
    rows = await term_rows(kind, source_id)
    if rows and rows[-1]["valid_from"] > v:
        raise Conflict(f"Es gibt bereits eine Vereinbarung ab {rules.day_de(rows[-1]['valid_from'])}. "
                       "Eine frühere Änderung ist nicht möglich"
                       + ("; entfernen Sie die vorgemerkte zuerst." if rows[-1]["valid_from"] > today
                          else "."))
    billed = max((r["period_end"] for r in live(await period_rows(kind, source_id))), default=None)
    if billed and v <= billed:
        raise Conflict(f"Bis {rules.day_de(billed)} ist bereits verrechnet. Die Änderung ist ab "
                       f"{rules.day_de(billed + rules.DAY)} möglich.")
    await pg.execute(
        f"insert into billing_terms ({COLUMN[kind]}, valid_from, billing, price_month, paused, plan, "
        "created_by) values ($1, $2, $3, $4, $5, $6, $7) "
        f"on conflict ({COLUMN[kind]}, valid_from) do update set billing = excluded.billing, "
        "price_month = excluded.price_month, paused = excluded.paused, plan = excluded.plan, "
        "created_by = excluded.created_by, created_at = now()",
        source_id, v, term.billing, term.price, term.paused, term.plan, user_id)


async def remove_term(kind: str, source_id: str, term_id: str, *, today: date) -> dict:
    """Take back a change that is not in force yet. The caller holds the lock."""
    rows = await term_rows(kind, source_id)
    row = next((r for r in rows if r["id"] == str(term_id)), None)
    if not row:
        raise LookupError("Vereinbarung nicht gefunden")
    if row["valid_from"] <= today or row is rows[0]:
        raise Conflict("Nur eine vorgemerkte Änderung kann entfernt werden.")
    await pg.execute(f"delete from billing_terms where id = $1 and {COLUMN[kind]} = $2", term_id, source_id)
    return row


# ── the Wartungsvertrag's side ─────────────────────────────────────────

async def _store_billing(contract_id: str) -> None:
    """recurring_contracts.billing repeats what the newest term says, so the
    lists and the edit form need no join."""
    await pg.execute(
        "update recurring_contracts c set billing = t.billing from (select billing from billing_terms "
        "where recurring_contract_id = $1 order by valid_from desc limit 1) t "
        "where c.id = $1 and c.billing <> t.billing", contract_id)


async def set_contract_billing(contract_id: str, *, billing: str, price: Optional[Decimal],
                               valid_from: Optional[date], user_id: Optional[str],
                               new: bool = False) -> bool:
    """Agree a rhythm and price from a day on. False when nothing changes
    (the edit form sends every field). Runs in the caller's transaction, for
    an existing contract inside `guarded`."""
    async with pg.bound_transaction():
        c = await load("recurring", contract_id, lock=True)
        rows = await term_rows("recurring", contract_id)
        today = local_time.today(await country_of(c["pro_id"]))
        periodic = billing in rules.PERIODIC
        latest = rows[-1] if rows else None
        if latest:
            same = latest["billing"] == billing and (
                not periodic or price is None or price == latest["price_month"])
        else:
            # A contract from before migration 110 without a monthly price
            # may be saved unchanged; it stays unbilled and the screen says so.
            same = billing == c["billing"] and not (periodic and price is not None) and not new
        if valid_from is not None:
            valid_from = max(valid_from, c["starts_on"])
        moved = None
        if same and latest and valid_from and valid_from != latest["valid_from"]:
            # The same agreement, asked for from another day.
            if len(rows) > 1 and latest["valid_from"] > today:
                moved = latest           # noted only: it moves
                price = latest["price_month"]
            else:
                # In force from that day anyway: nothing to do. Else
                # add_term says why the past cannot be changed.
                known = [_term(r) for r in rows]
                first = rules.term_at(known, valid_from)
                same = all(t.billing == billing and t.price == latest["price_month"]
                           for t in known if first is None or t.valid_from >= first.valid_from)
                price = latest["price_month"]
        if (same and not moved) or (not rows and not periodic and new):
            return False
        if periodic and price is None:
            raise ValueError("Bitte den Preis pro Monat eintragen.")
        if valid_from is None:
            if not new:
                raise ValueError("Bitte angeben, ab wann die neue Abrechnung gilt.")
            valid_from = c["starts_on"]
        if moved:
            await pg.execute("delete from billing_terms where id = $1", moved["id"])
        if not rows and valid_from > c["starts_on"]:
            # What counted until now is history too. Periodic without a price
            # was never billed here, and stays that way.
            legacy = c["billing"] in rules.PERIODIC
            await pg.execute(
                "insert into billing_terms (recurring_contract_id, valid_from, billing, paused, created_by) "
                "values ($1, $2, $3, $4, $5)", contract_id, c["starts_on"], c["billing"], legacy, user_id)
        await add_term("recurring", contract_id,
                       rules.Term(valid_from, billing, price if periodic else None, not c["active"]),
                       user_id=user_id, today=today, end=c["ends_on"])
        await _store_billing(contract_id)
        return True


async def set_contract_paused(contract_id: str, paused: bool, user_id: Optional[str],
                              ended_on: Optional[date] = None) -> None:
    """Pausing a contract stops its period billing from today; resuming
    starts it again today. The days between cost nothing. One that was over
    already (`ended_on`, its end before this change) is paused from the day
    after its end, so clearing the end later bills none of the days since.
    Inside `guarded`."""
    async with pg.bound_transaction():
        c = await load("recurring", contract_id, lock=True)
        rows = await term_rows("recurring", contract_id)
        today = local_time.today(await country_of(c["pro_id"]))
        if not rows:
            return
        day = today
        if paused and ended_on and ended_on < today:
            day = ended_on + rules.DAY
        now = [r for r in rows if r["valid_from"] <= day]
        if now and now[-1]["paused"] != paused and (now[-1]["price_month"] is not None
                                                    or now[-1]["billing"] == "per_visit"):
            await pg.execute(
                "insert into billing_terms (recurring_contract_id, valid_from, billing, price_month, "
                "paused, created_by) values ($1, $2, $3, $4, $5, $6) "
                "on conflict (recurring_contract_id, valid_from) do update set paused = excluded.paused",
                contract_id, day, now[-1]["billing"], now[-1]["price_month"], paused, user_id)
        await pg.execute(
            "update billing_terms set paused = $3 where recurring_contract_id = $1 and valid_from > $2 "
            "and (price_month is not null or billing = 'per_visit')", contract_id, day, paused)


async def remove_contract_term(contract_id: str, term_id: str) -> None:
    async with guarded(contract_id) as c:
        await remove_term("recurring", contract_id, term_id,
                          today=local_time.today(await country_of(c["pro_id"])))
        await _store_billing(contract_id)


async def price_today(contract_id: str) -> Optional[Decimal]:
    """The net monthly price in force today, else the first one to come."""
    c = await load("recurring", contract_id)
    ts = [t for t in await terms_of("recurring", contract_id) if t.price is not None]
    now = rules.term_at(ts, local_time.today(await country_of(c["pro_id"]))) if c else None
    return (now or (ts[0] if ts else None)).price if ts else None


async def visit_mode(contract: dict, day: Optional[date]) -> str:
    """per_visit, monthly or quarterly: how a visit on `day` is billed."""
    if not day or not await ready():
        return contract["billing"]
    return rules.visit_billing(await terms_of("recurring", str(contract["id"])), day, contract["billing"])


def visit_billing_sql(job: str, has_terms: bool) -> str:
    """The same as visit_mode in SQL, for a jobs row aliased `job`: null for
    a job that is no visit."""
    stored = f"(select c.billing from recurring_contracts c where c.id = {job}.recurring_contract_id)"
    if not has_terms:
        return stored
    pick = ("(select t.billing from billing_terms t where t.recurring_contract_id = "
            f"{job}.recurring_contract_id {{}} limit 1)")
    return ("coalesce(" + pick.format(f"and t.valid_from <= {job}.visit_date order by t.valid_from desc")
            + ", " + pick.format("order by t.valid_from") + f", {stored})")


def as_json(o: Any) -> Any:
    """Decimals as numbers with two places, the way the other routes answer."""
    if isinstance(o, dict):
        return {k: as_json(v) for k, v in o.items()}
    if isinstance(o, list):
        return [as_json(v) for v in o]
    return float(o) if isinstance(o, Decimal) else o
