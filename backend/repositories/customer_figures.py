"""What each customer is worth and owes: the money columns of the Kunden list
and the Kundenakte.

Read-only. The list endpoints the screens already use (jobs, invoices,
quotes) are paged at 200 and the quote list cannot be filtered by customer,
so a per-customer sum built from them in the browser was either incomplete
or impossible. One grouped query per figure here, over every customer of the
business at once.

The figures follow the definitions the rest of the app already uses:

- "offen" is `invoices.RECEIVABLE_SQL` (issued, not paid off, not cancelled,
  not a Storno), so the Kunden list agrees with Rechnungen and Heute;
- "bezahlt {year}" is money received in that year (invoice_payments.paid_on),
  gross, which is what "Umsatz = bezahlt" means in the design;
- "laufend" is the worth of agreed jobs not yet invoiced (accepted, scheduled,
  in progress, completed), counted as `moneyFigures.jobPipeline` counts a
  won job: the contract amount, else the accepted quote's gross, plus the
  approved Nachträge. Recurring
  visits are left out, as on Aufträge.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Optional

from db import pg
from repositories.invoices import RECEIVABLE_SQL
from repositories.jobs import CHANGES_GROSS

RUNNING = ("accepted", "scheduled", "in_progress", "completed")
OPEN_QUOTE = ("sent", "viewed", "negotiating")

# The job a customer's "next step" is about: the most pressing one first.
_JOB_RANK = ("case j.status when 'in_progress' then 0 when 'completed' then 1 "
             "when 'scheduled' then 2 when 'accepted' then 3 when 'quoted' then 4 "
             "when 'lead' then 5 else 9 end")

_WORTH = ("(coalesce(nullif(j.contract_amount, 0), "
          "(select q.gross_total from quotes q where q.job_id = j.id and q.pro_id = j.pro_id "
          "and q.status = 'accepted' order by q.decided_at desc nulls last limit 1), 0) "
          f"+ {CHANGES_GROSS})")


def _blank() -> dict:
    return {
        "paid_year": 0.0, "open": 0.0, "open_n": 0, "overdue": 0.0, "overdue_n": 0,
        "running": 0.0, "running_n": 0, "pay_days": None, "pay_n": 0,
        "recurring_n": 0, "lead_n": 0, "invoice": None, "job": None, "quote": None,
    }


def _f(v: Any) -> float:
    return float(v or 0)


def _day(v: Any) -> Optional[str]:
    return v.isoformat() if v else None


async def figures(pro_id: str, *, year: Optional[int] = None,
                  customer_id: Optional[str] = None) -> dict:
    """Per customer: money in, money owed, money in the works, and the one
    thing that is next. `customer_id` narrows every query to one customer."""
    year = year or date.today().year
    # Every query takes $1 = pro, $2 = year (referenced by the payment query;
    # the others say `$2::int is not null` so the argument list stays one
    # shape) and, for one customer, $3.
    args: list[Any] = [pro_id, year]
    only = ""
    if customer_id:
        args.append(customer_id)
        only = " and {a}.customer_id = $3"

    out: dict[str, dict] = {}

    def row(cid) -> dict:
        return out.setdefault(str(cid), _blank())

    for r in await pg.fetch(
            f"""select i.customer_id, coalesce(sum(p.amount), 0) as paid
                  from invoice_payments p
                  join invoices i on i.id = p.invoice_id
                 where i.pro_id = $1 and i.customer_id is not null
                   and extract(year from p.paid_on) = $2{only.format(a='i')}
                 group by 1""", *args):
        row(r["customer_id"])["paid_year"] = _f(r["paid"])

    for r in await pg.fetch(
            f"""select customer_id,
                       coalesce(sum(outstanding), 0) as open, count(*) as open_n,
                       coalesce(sum(outstanding) filter (where due_date < current_date), 0) as overdue,
                       count(*) filter (where due_date < current_date) as overdue_n
                  from invoices
                 where pro_id = $1 and customer_id is not null and {RECEIVABLE_SQL}
                   and $2::int is not null{only.format(a='invoices')}
                 group by 1""", *args):
        x = row(r["customer_id"])
        x.update(open=_f(r["open"]), open_n=int(r["open_n"]),
                 overdue=_f(r["overdue"]), overdue_n=int(r["overdue_n"]))

    # The receivable the customer should hear about first: the one due soonest.
    for r in await pg.fetch(
            f"""select distinct on (customer_id) customer_id, id, invoice_number,
                       due_date, outstanding
                  from invoices
                 where pro_id = $1 and customer_id is not null and {RECEIVABLE_SQL}
                   and $2::int is not null{only.format(a='invoices')}
                 order by customer_id, due_date nulls last, issue_date""", *args):
        row(r["customer_id"])["invoice"] = {
            "id": str(r["id"]), "number": r["invoice_number"], "due_date": _day(r["due_date"]),
            "outstanding": _f(r["outstanding"]),
            "overdue": bool(r["due_date"] and r["due_date"] < date.today()),
        }

    # How long they take to pay: issue date to the last payment, over the
    # invoices they have paid in full.
    for r in await pg.fetch(
            f"""select customer_id, round(avg(greatest(last_paid - issue_date, 0))) as days, count(*) as n
                  from (select i.customer_id, i.issue_date, max(p.paid_on) as last_paid
                          from invoices i join invoice_payments p on p.invoice_id = i.id
                         where i.pro_id = $1 and i.customer_id is not null
                           and i.payment_state = 'paid' and i.type <> 'storno'
                           and i.issue_date is not null and i.gross_total > 0
                           and $2::int is not null{only.format(a='i')}
                         group by i.id, i.customer_id, i.issue_date) paid
                 group by 1""", *args):
        x = row(r["customer_id"])
        x.update(pay_days=int(r["days"]) if r["days"] is not None else None, pay_n=int(r["n"]))

    for r in await pg.fetch(
            f"""select j.customer_id,
                       coalesce(sum({_WORTH}) filter (where j.status in {RUNNING}), 0) as running,
                       count(*) filter (where j.status in {RUNNING}) as running_n,
                       count(*) filter (where j.status = 'lead') as lead_n
                  from jobs j
                 where j.pro_id = $1 and j.customer_id is not null and j.deleted_at is null
                   and j.mode <> 'recurring' and $2::int is not null{only.format(a='j')}
                 group by 1""", *args):
        x = row(r["customer_id"])
        x.update(running=_f(r["running"]), running_n=int(r["running_n"]), lead_n=int(r["lead_n"]))

    for r in await pg.fetch(
            f"""select distinct on (j.customer_id) j.customer_id, j.id, j.job_number, j.title,
                       j.status, j.mode, j.scheduled_start
                  from jobs j
                 where j.pro_id = $1 and j.customer_id is not null and j.deleted_at is null
                   and j.mode <> 'recurring'
                   and j.status in ('in_progress','completed','scheduled','accepted','quoted','lead')
                   and $2::int is not null{only.format(a='j')}
                 order by j.customer_id, {_JOB_RANK}, j.scheduled_start nulls last,
                          j.created_at desc""", *args):
        row(r["customer_id"])["job"] = {
            "id": str(r["id"]), "number": r["job_number"], "title": r["title"],
            "status": r["status"], "mode": r["mode"],
            "scheduled_start": r["scheduled_start"].isoformat() if r["scheduled_start"] else None,
        }

    for r in await pg.fetch(
            f"""select distinct on (customer_id) customer_id, id, quote_number, title, status,
                       sent_at, created_at, job_id
                  from quotes
                 where pro_id = $1 and customer_id is not null
                   and status in ('sent','viewed','negotiating','draft')
                   and $2::int is not null{only.format(a='quotes')}
                 order by customer_id, (status = 'draft'), coalesce(sent_at, created_at) desc""",
            *args):
        row(r["customer_id"])["quote"] = {
            "id": str(r["id"]), "number": r["quote_number"], "title": r["title"],
            "status": r["status"], "job_id": str(r["job_id"]) if r["job_id"] else None,
            "at": (r["sent_at"] or r["created_at"]).isoformat(),
        }

    for r in await pg.fetch(
            f"""select customer_id, count(*) as n from recurring_contracts
                 where pro_id = $1 and active and (ends_on is null or ends_on >= current_date)
                   and $2::int is not null{only.format(a='recurring_contracts')}
                 group by 1""", *args):
        row(r["customer_id"])["recurring_n"] = int(r["n"])

    counts = await pg.fetchrow(
        """select count(*) as total,
                  count(*) filter (where type = 'business') as business,
                  count(*) filter (where extract(year from created_at) = $2) as new_year
             from customers where pro_id = $1 and deleted_at is null""", pro_id, year)

    return {
        "year": year,
        "customers": out,
        "counts": {"total": int(counts["total"]), "business": int(counts["business"]),
                   "private": int(counts["total"]) - int(counts["business"]),
                   "new_year": int(counts["new_year"])},
    }


async def activity(pro_id: str, customer_id: str) -> dict:
    """What the Kundenakte needs that the per-customer list endpoints do not
    give: the customer's quotes, the payments received, money in by year and
    the service contracts."""
    quotes = await pg.fetch(
        """select q.id, q.job_id, q.quote_number, q.title, q.status, q.tier, q.version,
                  q.net_total, q.gross_total, q.sent_at, q.first_viewed_at, q.viewed_count,
                  q.decided_at, q.created_at, j.job_number
             from quotes q left join jobs j on j.id = q.job_id and j.pro_id = q.pro_id
            where q.pro_id = $1 and q.customer_id = $2 and q.status <> 'superseded'
            order by coalesce(q.decided_at, q.sent_at, q.created_at) desc
            limit 200""", pro_id, customer_id)
    payments = await pg.fetch(
        """select p.id, p.invoice_id, p.amount, p.method, p.paid_on, i.invoice_number,
                  i.payment_state, i.outstanding
             from invoice_payments p join invoices i on i.id = p.invoice_id
            where i.pro_id = $1 and i.customer_id = $2
            order by p.paid_on desc, p.created_at desc
            limit 200""", pro_id, customer_id)
    by_year = await pg.fetch(
        """select extract(year from p.paid_on)::int as year, sum(p.amount) as paid
             from invoice_payments p join invoices i on i.id = p.invoice_id
            where i.pro_id = $1 and i.customer_id = $2
            group by 1 order by 1""", pro_id, customer_id)
    contracts = await pg.fetch(
        """select c.id, c.title, c.cadence, c.active, c.starts_on, c.ends_on, c.price_per_visit,
                  c.billing, c.created_at,
                  (select min(j.visit_date) from jobs j
                    where j.recurring_contract_id = c.id and j.deleted_at is null
                      and j.visit_date >= current_date
                      and j.status not in ('closed','cancelled')) as next_visit
             from recurring_contracts c
            where c.pro_id = $1 and c.customer_id = $2
            order by c.active desc, c.created_at desc""", pro_id, customer_id)
    figs = await figures(pro_id, customer_id=customer_id)
    return {
        "figures": figs["customers"].get(str(customer_id)) or _blank(),
        "year": figs["year"],
        "quotes": quotes,
        "payments": payments,
        "paid_by_year": [{"year": r["year"], "paid": _f(r["paid"])} for r in by_year],
        "contracts": contracts,
    }
