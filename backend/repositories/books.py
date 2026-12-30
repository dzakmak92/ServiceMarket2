"""Bookkeeping safety: period locks, the expense history, the data behind
the accountant export (migration 108, go-live Wave 3 package W3-BOOKS).

**Period locks.** A business closes a month or a quarter, typically once
its UVA is filed. While the lock is active nothing dated in it can be
created, changed or deleted: invoices and credit notes by issue date,
payments and refunds by payment date, expenses by expense date. The
database refuses it in every write path (triggers, SQLSTATE SMLCK); the
repositories ask `refuse_if_locked` first, inside their own transaction,
so the pro reads a German sentence naming the period rather than a driver
error. A correction goes into an open period: a Storno is dated the day it
is issued, a corrected expense is a new entry.

Locking and writing are serialised per business (an advisory lock,
migration 108): `lock` waits for writes still in flight, and a write that
starts meanwhile waits for the lock and is then refused. Two lock requests
for the same period answer "bereits gesperrt" to the second.

Only a period that has ended can be locked: locking the month one is
working in would stop today's invoices. An unlock needs an explicit
confirmation and a reason, and is kept (the lock row itself, and
audit_log).

**Expense history.** Written by the database (expenses_record_history);
`set_actor` names the user for the transaction. Read here per expense
("Verlauf") and as the list of deleted expenses (their tombstones). An
expense booked before migration 108 starts with a baseline row.

Every query is scoped to the caller's business.
"""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from typing import Any, Optional

from db import pg

LOCK_SQLSTATE = "SMLCK"
KINDS = ("month", "quarter")


class PeriodLocked(Exception):
    """A write into a locked period. Answered 409 with
    {code: period_locked, detail, period} (api/index.py)."""

    code = "period_locked"

    def __init__(self, message: str, period: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.period = period

    def body(self) -> dict:
        return {"code": self.code, "detail": self.message, "period": self.period}


_ready = False


async def ready() -> bool:
    """Whether migration 108 is applied. Before it, nothing is locked (and
    the history is simply not written): code deployed ahead of the
    migration must not turn every expense save into a 500."""
    global _ready
    if not _ready:
        try:
            _ready = bool(await pg.fetchval(
                "select to_regclass('books_period_locks') is not null"))
        except Exception:  # noqa: BLE001 - no database: the write itself answers
            return False
    return _ready


async def set_actor(con: Any, user_id: Optional[str]) -> None:
    """Name the user for the history rows this transaction writes. Local to
    the transaction: a pooled connection does not carry it further."""
    await con.execute("select set_config('app.user_id', $1, true)",
                      str(user_id) if user_id else "")


# ── periods ─────────────────────────────────────────────────────────────

def bounds(kind: str, year: int, number: int) -> tuple[date, date]:
    """[start, end) of month `number` or quarter `number` of `year`."""
    if kind == "month":
        if not 1 <= number <= 12:
            raise ValueError("Monat 1 bis 12.")
        start = date(year, number, 1)
        end = date(year + (number == 12), number % 12 + 1, 1)
    elif kind == "quarter":
        if not 1 <= number <= 4:
            raise ValueError("Quartal 1 bis 4.")
        m = (number - 1) * 3 + 1
        start = date(year, m, 1)
        end = date(year + (number == 4), (m + 2) % 12 + 1, 1)
    else:
        raise ValueError("Zeitraum: Monat oder Quartal.")
    return start, end


def label(kind: str, start: date) -> str:
    """As the screen and the database name it: 03/2026, Q1/2026."""
    if kind == "quarter":
        return f"Q{(start.month - 1) // 3 + 1}/{start.year}"
    return f"{start.month:02d}/{start.year}"


def message(what: str, day: date, period: str) -> str:
    """The same sentence the database trigger raises (migration 108)."""
    return (f"{what} vom {day:%d.%m.%Y} fällt in den gesperrten Zeitraum {period}. "
            "In einem gesperrten Zeitraum kann nichts angelegt, geändert oder "
            "gelöscht werden. Bitte die Korrektur in einem offenen Zeitraum "
            "erfassen (Storno oder neuer Eintrag).")


async def locked_label(pro_id: str, day: Optional[date], con: Any = None) -> Optional[str]:
    if day is None or not await ready():
        return None
    q = con or pg
    return await q.fetchval("select books_lock_label($1::uuid, $2::date)", str(pro_id), day)


async def refuse_if_locked(pro_id: str, day: Optional[date], what: str,
                           con: Any = None) -> None:
    """Raise PeriodLocked when `day` lies in an active lock of the business."""
    period = await locked_label(pro_id, day, con)
    if period:
        raise PeriodLocked(message(what, day, period), period)


def _lock_row(r: dict) -> dict:
    return {
        "id": str(r["id"]),
        "kind": r["period_kind"],
        "label": label(r["period_kind"], r["period_start"]),
        "start": r["period_start"].isoformat(),
        # Inclusive, as a person reads a period.
        "end": date.fromordinal(r["period_end"].toordinal() - 1).isoformat(),
        "note": r.get("note"),
        "locked_at": r["locked_at"],
        "locked_by": r.get("locked_by_name"),
        "unlocked_at": r.get("unlocked_at"),
        "unlocked_by": r.get("unlocked_by_name"),
        "unlock_reason": r.get("unlock_reason"),
        "active": r.get("unlocked_at") is None,
        "kleinunternehmer": r.get("kleinunternehmer"),
    }


LOCK_SELECT = """
    select l.*, coalesce(nullif(lu.name, ''), lu.email::text) as locked_by_name,
           coalesce(nullif(uu.name, ''), uu.email::text) as unlocked_by_name
      from books_period_locks l
      left join users lu on lu.id = l.locked_by
      left join users uu on uu.id = l.unlocked_by
"""


async def list_locks(pro_id: str) -> dict:
    """Active locks and the history (unlocked ones), newest period first."""
    if not await ready():
        return {"locks": [], "history": [], "available": False}
    rows = await pg.fetch(
        LOCK_SELECT + " where l.pro_id = $1 order by l.period_start desc, l.locked_at desc",
        pro_id)
    out = [_lock_row(r) for r in rows]
    return {"locks": [r for r in out if r["active"]],
            "history": [r for r in out if not r["active"]],
            "available": True}


async def _audit(con: Any, pro_id: str, user_id: Optional[str], lock_id: str,
                 action: str, detail: dict) -> None:
    from services.invoice_archive import audit
    await audit(con, pro_id=pro_id, user_id=user_id, entity_id=lock_id,
                action=action, detail=detail, entity="books_period")


async def lock(pro_id: str, *, kind: str, year: int, number: int,
               note: Optional[str], user_id: Optional[str], today: date) -> dict:
    """Close a month or a quarter. ValueError for a period that has not
    ended or is already locked; RuntimeError before migration 108."""
    if not await ready():
        raise RuntimeError("Die Sperre von Zeiträumen ist noch nicht eingerichtet.")
    start, end = bounds(kind, year, number)
    name = label(kind, start)
    if end > today:
        raise ValueError(
            f"Der Zeitraum {name} ist noch nicht zu Ende. Gesperrt werden kann ein "
            "Monat oder Quartal erst nach seinem letzten Tag.")
    already = f"Der Zeitraum {name} ist bereits gesperrt."
    async with pg.transaction() as con:
        # Waits for writes of this business still in flight, and makes a
        # second lock request (double click, two tabs) wait for this one
        # and then find it (migration 108, books_period_mutex).
        await con.execute("select books_period_mutex($1::uuid)", str(pro_id))
        if await con.fetchval(
                "select 1 from books_period_locks where pro_id = $1 and period_kind = $2 "
                "and period_start = $3 and unlocked_at is null", pro_id, kind, start):
            raise ValueError(already)
        row = await con.fetchrow(
            "insert into books_period_locks (pro_id, period_kind, period_start, period_end, "
            "note, locked_by, kleinunternehmer) "
            "select $1, $2, $3, $4, $5, $6, coalesce(p.is_kleinunternehmer, false) "
            "  from pro_profiles p where p.id = $1 "
            "on conflict (pro_id, period_kind, period_start) where unlocked_at is null "
            "do nothing returning id",
            pro_id, kind, start, end, (note or "").strip()[:500] or None, user_id)
        if not row:
            raise ValueError(already)
        await _audit(con, pro_id, user_id, str(row["id"]), "period_locked",
                     {"period": name, "kind": kind, "start": start, "end": end,
                      "note": note})
        full = await con.fetchrow(LOCK_SELECT + " where l.id = $1", row["id"])
    return _lock_row(dict(full))


async def unlock(pro_id: str, lock_id: str, *, reason: str,
                 user_id: Optional[str]) -> dict:
    """Open a locked period again. LookupError when there is no such active
    lock of this business."""
    if not await ready():
        raise LookupError("Sperre nicht gefunden")
    async with pg.transaction() as con:
        row = await con.fetchrow(
            "select * from books_period_locks where id::text = $1 and pro_id = $2 "
            "and unlocked_at is null for update", str(lock_id), pro_id)
        if not row:
            raise LookupError("Sperre nicht gefunden")
        await con.execute(
            "update books_period_locks set unlocked_at = now(), unlocked_by = $2, "
            "unlock_reason = $3 where id = $1", row["id"], user_id, reason.strip()[:500])
        name = label(row["period_kind"], row["period_start"])
        await _audit(con, pro_id, user_id, str(row["id"]), "period_unlocked",
                     {"period": name, "kind": row["period_kind"],
                      "start": row["period_start"], "reason": reason.strip()[:500],
                      "locked_at": row["locked_at"]})
        full = await con.fetchrow(LOCK_SELECT + " where l.id = $1", row["id"])
    return _lock_row(dict(full))


# ── expense history ─────────────────────────────────────────────────────

def _json(v: Any) -> Any:
    if isinstance(v, str):
        try:
            return json.loads(v)
        except ValueError:
            return v
    return v


def _history_row(r: dict) -> dict:
    return {
        "id": r["id"],
        "expense_id": str(r["expense_id"]),
        "action": r["action"],
        "at": r["changed_at"],
        "by": r.get("by_name"),
        "before": _json(r.get("before")),
        "after": _json(r.get("after")),
        "receipt_changed": bool(r.get("receipt_changed")),
        # The starting values of an expense booked before the history began.
        "baseline": bool(r.get("baseline")),
    }


HISTORY_SELECT = """
    select h.*, coalesce(nullif(u.name, ''), u.email::text) as by_name
      from expense_history h
      left join users u on u.id = h.changed_by
"""


async def expense_history(pro_id: str, expense_id: str) -> Optional[list[dict]]:
    """The "Verlauf" of one expense, oldest first. An empty list for an
    expense of this business that has no rows (one written while the
    history trigger was off, say); None only when the business has neither
    the expense nor any history of one."""
    exists = await pg.fetchval(
        "select 1 from expenses where pro_id = $1 and id::text = $2", pro_id, str(expense_id))
    if not await ready():
        return [] if exists else None
    rows = await pg.fetch(
        HISTORY_SELECT + " where h.pro_id = $1 and h.expense_id::text = $2 order by h.id",
        pro_id, str(expense_id))
    if not rows and not exists:
        return None
    return [_history_row(r) for r in rows]


async def deleted_expenses(pro_id: str, year: Optional[int] = None) -> list[dict]:
    """The tombstones: each deleted expense as it was, with who deleted it."""
    if not await ready():
        return []
    args: list[Any] = [pro_id]
    extra = ""
    if year:
        args.extend([str(date(year, 1, 1)), str(date(year + 1, 1, 1))])
        extra = (" and (h.before->>'expense_date') >= $2"
                 " and (h.before->>'expense_date') < $3")
    rows = await pg.fetch(
        HISTORY_SELECT + " where h.pro_id = $1 and h.action = 'deleted'" + extra
        + " order by h.changed_at desc limit 500", *args)
    return [_history_row(r) for r in rows]


# ── accountant export: the period's records ─────────────────────────────

INVOICE_RATES_SQL = """
    -- The USt-VA's own computation (repositories/tax.ust_va), per document:
    -- each line after the document discount, and a Schlussrechnung (or the
    -- Storno of one) netting off the Abschläge it deducted. Summed over all
    -- documents this is the USt-VA's by_rate, to the cent.
    with scope as (
      select i.* from invoices i
       where i.pro_id = $1 and i.status <> 'draft'
         and i.issue_date >= $2 and i.issue_date < $3
    ),
    own as (
      select i.id as invoice_id, l.vat_rate, l.tax_treatment::text as treatment,
             round(l.net_amount * (1 - coalesce(i.discount_pct, 0) / 100.0), 2) as net,
             round(l.vat_amount * (1 - coalesce(i.discount_pct, 0) / 100.0), 2) as vat
        from scope i join invoice_lines l on l.invoice_id = i.id
    ),
    finals as (
      select i.id as doc_id, s.job_id, s.issue_date as final_date,
             case when i.type = 'storno' then -1 else 1 end as sign
        from scope i
        join invoices s on s.id = case when i.type = 'storno'
                                       then i.storno_of_id else i.id end
       where s.type = 'schluss' and s.job_id is not null
    ),
    netted as (
      select f.doc_id as invoice_id, l.vat_rate, l.tax_treatment::text as treatment,
             -f.sign * round(l.net_amount * (1 - coalesce(a.discount_pct, 0) / 100.0), 2) as net,
             -f.sign * round(l.vat_amount * (1 - coalesce(a.discount_pct, 0) / 100.0), 2) as vat
        from finals f
        join invoices a on a.job_id = f.job_id and a.pro_id = $1
                       and a.type = 'abschlag' and a.status <> 'draft'
                       and a.issue_date <= f.final_date
                       and (a.cancelled_at is null
                            or a.cancelled_at::date > f.final_date)
        join invoice_lines l on l.invoice_id = a.id
    )
    select invoice_id, vat_rate, treatment, sum(net) as net, sum(vat) as vat
      from (select * from own union all select * from netted) x
     group by invoice_id, vat_rate, treatment
    having sum(net) <> 0 or sum(vat) <> 0
"""


async def export_records(pro_id: str, start: date, end: date) -> dict:
    """Everything the accountant ZIP lists for [start, end): the issued
    documents with their per-rate amounts, the payments with their net
    share, the expenses. Business-scoped throughout."""
    from repositories import tax

    invoices = await pg.fetch(
        """
        select i.id, i.invoice_number, i.type::text as type, i.status::text as status,
               i.issue_date, i.service_date_start, i.service_date_end, i.due_date,
               i.gross_total, i.prior_payments_gross, i.cancelled_at,
               o.invoice_number as storno_of_number,
               coalesce(nullif(c.company_name, ''), c.name, '') as customer,
               c.country as customer_country
          from invoices i
          left join invoices o on o.id = i.storno_of_id and o.pro_id = i.pro_id
          left join customers c on c.id = i.customer_id and c.pro_id = i.pro_id
         where i.pro_id = $1 and i.status <> 'draft'
           and i.issue_date >= $2 and i.issue_date < $3
         order by i.issue_date, i.invoice_number
        """, pro_id, start, end)
    rates = await pg.fetch(INVOICE_RATES_SQL + " order by invoice_id, vat_rate desc, treatment",
                           pro_id, start, end)
    by_inv: dict[str, list[dict]] = {}
    for r in rates:
        by_inv.setdefault(str(r["invoice_id"]), []).append(r)
    for inv in invoices:
        inv["rates"] = by_inv.get(str(inv["id"]), [])
        inv["net"] = sum((Decimal(str(r["net"])) for r in inv["rates"]), Decimal(0))
        inv["vat"] = sum((Decimal(str(r["vat"])) for r in inv["rates"]), Decimal(0))

    raw = await pg.fetch(
        """
        select p.id, p.invoice_id, p.amount, p.paid_on, p.method::text as method,
               p.reference, p.note, i.invoice_number,
               i.net_total - i.prior_payments_net as due_net,
               i.gross_total - i.prior_payments_gross as due_gross
          from invoice_payments p
          join invoices i on i.id = p.invoice_id
         where i.pro_id = $1 and p.paid_on < $3
           and p.invoice_id in (
             select q.invoice_id from invoice_payments q
               join invoices qi on qi.id = q.invoice_id
              where qi.pro_id = $1 and q.paid_on >= $2 and q.paid_on < $3)
         order by p.invoice_id, p.paid_on, p.created_at, p.id
        """, pro_id, start, end)
    payments = [{**p, "gross": amount, "net": net}
                for p, amount, net in tax.payment_nets([dict(r) for r in raw], start, end)]
    payments.sort(key=lambda p: (p["paid_on"], p.get("invoice_number") or "", str(p["id"])))

    expenses = await pg.fetch(
        """
        select id, expense_date, vendor, category, description, net_amount, vat_rate,
               vat_amount, gross_amount, vat_deductible, payment_method::text as payment_method,
               storage_ref, filename
          from expenses
         where pro_id = $1 and expense_date >= $2 and expense_date < $3
         order by expense_date, created_at, id
        """, pro_id, start, end)
    return {"invoices": invoices, "payments": payments, "expenses": expenses}


async def period_lock_state(pro_id: str, start: date, end: date) -> list[dict]:
    """The active locks that overlap [start, end), for the export's notes."""
    if not await ready():
        return []
    rows = await pg.fetch(
        LOCK_SELECT + " where l.pro_id = $1 and l.unlocked_at is null "
        "and l.period_start < $3 and l.period_end > $2 order by l.period_start",
        pro_id, start, end)
    return [_lock_row(r) for r in rows]
