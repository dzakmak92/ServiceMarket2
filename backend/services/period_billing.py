"""Billing by period: which months are due, and what they cost.

Pure: no database, no clock (the caller passes the business's `today`).
Used twice, by repositories/period_billing.py: for a tenant's
Wartungsverträge with monthly or quarterly billing, and for the Abo invoices
of ServiceMarket's own business. The rules, the simplest that are correct:

* The price is a net price per month, for both rhythms. Quarterly is one
  invoice for the three months of a calendar quarter, not another price.
* Periods are calendar months and calendar quarters. A month that is only
  partly covered (start, end, pause or price change inside it) is charged by
  the day: price x days covered / days in that month, rounded half up to the
  cent. A fully covered month costs exactly the monthly price.
* Billing is in arrears: a period is due once it is over, or once the
  contract is over inside it, so a cancellation can never leave a period
  billed too far. A pause does not make it due earlier: the contract may
  go on before the month is out.
* The rhythm of a period is the one in force on its first covered day; a
  change of rhythm inside a quarter counts from the next period.
* A month that belongs to a recorded period is never offered again.
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable, Optional

# No agreement starts later than this (the repository refuses it). Nothing
# beyond is looked at either, so a stray date in a row cannot overflow the
# calendar or keep the loop busy.
MAX_AHEAD_MONTHS = 24

PERIODIC = ("monthly", "quarterly")
CENT = Decimal("0.01")
DAY = timedelta(days=1)

MONTHS_DE = ("Jänner", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
             "September", "Oktober", "November", "Dezember")


@dataclass(frozen=True)
class Term:
    """One row of billing_terms: counts from valid_from until the next."""
    valid_from: date
    billing: str
    price: Optional[Decimal] = None
    paused: bool = False
    plan: Optional[str] = None

    @property
    def billable(self) -> bool:
        return self.billing in PERIODIC and not self.paused and self.price is not None


@dataclass(frozen=True)
class Segment:
    """Days in a row at one price: whole months, or part of one month."""
    start: date
    end: date
    price: Decimal
    months: int                  # whole months, 0 for a part
    days: int                    # days covered (a part)
    days_in_month: int
    amount: Decimal
    plan: Optional[str] = None


@dataclass(frozen=True)
class Period:
    start: date                  # first day of the first calendar month
    end: date                    # last day of the last one
    segments: tuple[Segment, ...]

    @property
    def service_start(self) -> date:
        return self.segments[0].start

    @property
    def service_end(self) -> date:
        return self.segments[-1].end

    @property
    def amount(self) -> Decimal:
        return sum((s.amount for s in self.segments), Decimal("0.00"))


def month_start(d: date) -> date:
    return d.replace(day=1)


def month_end(d: date) -> date:
    return d.replace(day=calendar.monthrange(d.year, d.month)[1])


def add_months(d: date, n: int) -> date:
    """Same day n months on, clamped to the month's length."""
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


def quarter_end(d: date) -> date:
    return month_end(add_months(month_start(d), 2 - (d.month - 1) % 3))


def money(v: Decimal) -> Decimal:
    return v.quantize(CENT, rounding=ROUND_HALF_UP)


def in_order(terms: Iterable[Term]) -> list[Term]:
    return sorted(terms, key=lambda t: t.valid_from)


def term_at(terms: Iterable[Term], day: date) -> Optional[Term]:
    """The term in force on `day`; None before the first."""
    found = None
    for t in in_order(terms):
        if t.valid_from > day:
            break
        found = t
    return found


def visit_billing(terms: Iterable[Term], day: date, stored: str) -> str:
    """How a visit on `day` is billed: per_visit, or with its period. Before
    the first term counts what the first term says; a contract without terms
    is what its own `billing` column says."""
    ts = in_order(terms)
    if not ts:
        return stored
    return (term_at(ts, day) or ts[0]).billing


def segments(terms: Iterable[Term], start: date, end: date, *,
             first: Optional[date] = None, last: Optional[date] = None) -> list[Segment]:
    """What is billable between `start` and `end` (inclusive), clipped to
    the contract's `first` and `last` day."""
    if first:
        start = max(start, first)
    if last:
        end = min(end, last)
    ts = in_order(terms)
    runs: list[list] = []            # [start, end, price, plan] inside one month
    for i, t in enumerate(ts):
        if not t.billable:
            continue
        a = max(start, t.valid_from)
        b = min(end, ts[i + 1].valid_from - DAY) if i + 1 < len(ts) else end
        while a <= b:
            stop = min(b, month_end(a))
            prev = runs[-1] if runs else None
            if (prev and prev[1] + DAY == a and prev[0].month == a.month
                    and prev[2] == t.price and prev[3] == t.plan):
                prev[1] = stop       # the same price went on under a new term
            else:
                runs.append([a, stop, t.price, t.plan])
            a = stop + DAY
    out: list[Segment] = []
    for a, b, price, plan in runs:
        dim = calendar.monthrange(a.year, a.month)[1]
        days = (b - a).days + 1
        prev = out[-1] if out else None
        if days == dim:
            if prev and prev.months and prev.end + DAY == a and prev.price == price \
                    and prev.plan == plan:
                n = prev.months + 1
                out[-1] = Segment(prev.start, b, price, n, 0, 0, money(price * n), plan)
            else:
                out.append(Segment(a, b, price, 1, 0, 0, money(price), plan))
        else:
            out.append(Segment(a, b, price, 0, days, dim, money(price * days / dim), plan))
    return out


def periods(terms: Iterable[Term], *, today: date, first: Optional[date] = None,
            last: Optional[date] = None,
            recorded: Iterable[tuple[date, date]] = (),
            due_only: bool = True, limit: int = 0) -> list[Period]:
    """The periods not recorded yet, oldest first.

    due_only: only those that ended before `today`; else also the one
    running now or coming next (at most one that is not due).
    A period that costs nothing is passed over.
    """
    ts = in_order(terms)
    if not ts:
        return []
    done = {m for a, b in recorded for m in _months(a, b)}
    m = month_start(max(ts[0].valid_from, first) if first else ts[0].valid_from)
    stop = month_end(add_months(
        max(today, min(ts[-1].valid_from, add_months(today, MAX_AHEAD_MONTHS))), 3))
    if last:
        stop = min(stop, last)
    out: list[Period] = []
    while m <= stop:
        nxt = add_months(m, 1)
        if m in done:
            m = nxt
            continue
        here = segments(ts, m, month_end(m), first=first, last=last)
        if not here:
            m = nxt
            continue
        rhythm = term_at(ts, here[0].start).billing
        end = quarter_end(m) if rhythm == "quarterly" else month_end(m)
        # A recorded month ends the period before it.
        for k in _months(nxt, end) if end > month_end(m) else ():
            if k in done:
                end = k - DAY
                break
        segs = segments(ts, m, end, first=first, last=last)
        p = Period(m, end, tuple(segs))
        m = end + DAY
        due = (min(p.end, last) if last else p.end) < today
        if p.amount <= 0:
            continue
        if due or not due_only:
            out.append(p)
        if not due or (limit and len(out) >= limit):
            break
    return out


def _months(a: date, b: date) -> list[date]:
    out, m = [], month_start(a)
    while m <= b:
        out.append(m)
        m = add_months(m, 1)
    return out


# ── the Abo's term ─────────────────────────────────────────────────────

def contract_month_end(starts_on: date, n: int) -> date:
    """The last day of the n-th contract month. An Abo from the 15th ends on
    a 14th; one from the 31st ends on the last day of a shorter month."""
    d = add_months(starts_on, n)
    return d if d.day < starts_on.day else d - DAY


def minimum_end(starts_on: date, min_term_months: Optional[int]) -> Optional[date]:
    return contract_month_end(starts_on, min_term_months) if min_term_months else None


def earliest_end(starts_on: date, min_term_months: Optional[int],
                 notice_months: Optional[int], cancelled_on: date) -> Optional[date]:
    """The earliest regular end for a cancellation given on `cancelled_on`:
    without a minimum term the end of a calendar month, as the terms of use
    say; with one, the first end of a contract month that is not before the
    end of the minimum term. Both leave the whole notice period. None while
    the notice period is open."""
    if notice_months is None:
        return None
    free = add_months(max(cancelled_on, starts_on), notice_months)
    floor = minimum_end(starts_on, min_term_months)
    if floor is None:
        return month_end(free)
    if floor > free:
        free = floor
    n = max(1, (free.year - starts_on.year) * 12 + free.month - starts_on.month)
    while contract_month_end(starts_on, n) < free:
        n += 1
    while n > 1 and contract_month_end(starts_on, n - 1) >= free:
        n -= 1
    return contract_month_end(starts_on, n)


# ── the words on the invoice ───────────────────────────────────────────

def day_de(d: date) -> str:
    return d.strftime("%d.%m.%Y")


def span_de(a: date, b: date, country: str = "AT") -> str:
    """"März 2027", "Jänner bis März 2027", or the days when it is a part."""
    if a.day == 1 and b == month_end(b):
        name = lambda d: "Januar" if d.month == 1 and country != "AT" else MONTHS_DE[d.month - 1]  # noqa: E731
        if month_start(a) == month_start(b):
            return f"{name(a)} {a.year}"
        if a.year == b.year:
            return f"{name(a)} bis {name(b)} {b.year}"
        return f"{name(a)} {a.year} bis {name(b)} {b.year}"
    return f"{day_de(a)} bis {day_de(b)}"


def invoice_lines(label: str, segs: Iterable[Segment], *, kind: str,
                  country: str = "AT", plan_names: Optional[dict] = None) -> list[dict]:
    """The draft's positions: whole months as quantity x monthly price, a
    part of a month as one amount that says how it was reckoned."""
    out = []
    label = label[:160]          # the editor takes 300 characters a position
    for s in segs:
        head = label
        if s.plan:
            head = f"{label} {(plan_names or {}).get(s.plan, s.plan)}"
        text = f"{head}, {span_de(s.start, s.end, country)}"
        if s.months:
            line = {"qty": Decimal(s.months), "unit": "Monat", "unit_price": s.price}
        else:
            text += (f" (anteilig {s.days} von {s.days_in_month} Tagen, "
                     f"Monatspreis {eur(s.price)})")
            line = {"qty": Decimal(1), "unit": "pauschal", "unit_price": s.amount}
        out.append({"position": len(out) + 1, "kind": kind, "description": text[:300], **line})
    return out


def eur(v: Decimal) -> str:
    return f"{v:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")
