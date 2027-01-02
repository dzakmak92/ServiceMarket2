"""Tax reporting: USt-VA, EÜR, DATEV export.

The Mongo build inferred the VAT breakdown from a single invoice-level rate.
With per-position `vat_rate` and `tax_treatment` the return is now computed
from the positions themselves, so a mixed invoice reports correctly and
§13b turnover lands in its own box instead of being folded into standard.

Storno invoices are included with their negative amounts and net themselves
out — that is the whole point of cancelling by credit note rather than by
deletion.
"""
from __future__ import annotations

import csv
import io
from datetime import date
from decimal import Decimal
from typing import Any, Optional

from db import pg
from repositories import ownership
from services import csv_safe, klein_limit, tax_rules, uva_deadlines, ustva_de

# The five categories a tradesperson's expenses actually fall into, plus a
# catch-all. Kept short on purpose: a long list means everything lands in
# "Sonstige".
EXPENSE_CATEGORIES = [
    "Material", "Werkzeug", "Fahrzeug", "Treibstoff", "Werbung",
    "Büro", "Telefon", "Versicherung", "Miete", "Fortbildung",
    "Bewirtung", "Anlagen", "SVS-Beiträge", "Sonstige",
]

# SVS contributions booked as an expense. The SVS/ESt estimate computes its
# own SVS figure and subtracts it, so these are left out of the profit it
# starts from (otherwise SVS came off twice). The EÜR itself keeps them: they
# are Betriebsausgaben.
SVS_CATEGORY = "SVS-Beiträge"


def _period(year: int, month: Optional[int] = None,
            quarter: Optional[int] = None) -> tuple[date, date]:
    if month:
        start = date(year, month, 1)
        end = date(year + (month // 12), (month % 12) + 1, 1)
    elif quarter:
        m = (quarter - 1) * 3 + 1
        start = date(year, m, 1)
        end = date(year + (1 if m + 3 > 12 else 0), ((m + 2) % 12) + 1, 1)
    else:
        start, end = date(year, 1, 1), date(year + 1, 1, 1)
    return start, end


async def ust_va(pro_id: str, year: int, *, month: Optional[int] = None,
                 quarter: Optional[int] = None) -> dict:
    """Umsatzsteuer-Voranmeldung for a period.

    Output turnover is grouped by rate from the invoice LINES. Input VAT
    comes from expenses flagged deductible — a Kassabon without a supplier
    UID above the small-amount threshold is not a valid basis for reclaim,
    which is why that flag exists rather than assuming every receipt counts.
    """
    start, end = _period(year, month, quarter)

    # Three corrections to summing the raw lines, each of which overstated
    # the output VAT:
    #
    #   · The document discount. Lines carry their amounts before it; issue()
    #     applies it per line, rounded to the cent, and so does this. Summing
    #     the raw lines reported VAT on money the customer never paid.
    #   · Abschlag and Schluss. A Schlussrechnung lists the whole job and
    #     deducts the Abschläge only from the amount due, so its lines
    #     contained revenue the Abschläge had already reported. Each
    #     Schlussrechnung here nets off, per rate, the Abschläge it deducted
    #     (issued on or before it and not cancelled by then — the same set
    #     issue() deducted), and the Storno of a Schlussrechnung adds them
    #     back, so cancelling a final invoice does not take the Abschläge'
    #     VAT out of the return with it.
    #   · Stornos are counted with their negative amounts in their own
    #     period, as before; the cancelled original stays in its period.
    rows = await pg.fetch(
        """
        with scope as (
          select i.* from invoices i
           where i.pro_id = $1 and i.status <> 'draft'
             and i.issue_date >= $2 and i.issue_date < $3
        ),
        own as (
          select l.vat_rate, l.tax_treatment::text as treatment,
                 round(l.net_amount * (1 - coalesce(i.discount_pct, 0) / 100.0), 2) as net,
                 round(l.vat_amount * (1 - coalesce(i.discount_pct, 0) / 100.0), 2) as vat
            from scope i join invoice_lines l on l.invoice_id = i.id
        ),
        finals as (
          -- Schlussrechnungen in the period (+1) and Stornos of one (-1).
          select s.job_id, s.issue_date as final_date,
                 case when i.type = 'storno' then -1 else 1 end as sign
            from scope i
            join invoices s on s.id = case when i.type = 'storno'
                                           then i.storno_of_id else i.id end
           where s.type = 'schluss' and s.job_id is not null
        ),
        netted as (
          select l.vat_rate, l.tax_treatment::text as treatment,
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
        select vat_rate, treatment, sum(net) as net, sum(vat) as vat
          from (select * from own union all select * from netted) x
         group by vat_rate, treatment
        having sum(net) <> 0 or sum(vat) <> 0
         order by vat_rate desc, treatment
        """,
        pro_id, start, end)

    out_net = sum(Decimal(str(r["net"])) for r in rows)
    out_vat = sum(Decimal(str(r["vat"])) for r in rows)

    inp = await pg.fetchrow(
        """
        select coalesce(sum(net_amount), 0) as net,
               coalesce(sum(vat_amount), 0) as vat
          from expenses
         where pro_id = $1 and vat_deductible
           and expense_date >= $2 and expense_date < $3
        """,
        pro_id, start, end)
    in_vat = Decimal(str(inp["vat"]))
    # A Kleinunternehmer may not reclaim input VAT (§ 12 Abs. 10 / § 6 Abs. 1
    # Z 27 AT, § 19 Abs. 1 DE). Subtracting their receipts' VAT showed a
    # refund that does not exist.
    pro = await pg.fetchrow(
        "select is_kleinunternehmer, invoice_country from pro_profiles where id = $1",
        pro_id) or {}
    klein = bool(pro.get("is_kleinunternehmer"))
    country = (pro.get("invoice_country") or "AT").upper()
    if klein:
        in_vat = Decimal(0)

    # §13b turnover is reported by the supplier but carries no VAT — it needs
    # its own line on the return, not silent inclusion in the standard band.
    reverse_charge_net = sum(
        Decimal(str(r["net"])) for r in rows if r["treatment"] == "reverse_charge_13b")
    zero_rated_net = sum(
        Decimal(str(r["net"])) for r in rows
        if r["treatment"] in ("intra_eu", "export"))

    out = {
        "country": country,
        "period": {"year": year, "month": month, "quarter": quarter,
                   "from": start.isoformat(), "to": end.isoformat()},
        "by_rate": [
            {"vat_rate": float(r["vat_rate"]), "treatment": r["treatment"],
             "net": float(r["net"]), "vat": float(r["vat"]),
             "gross": float(Decimal(str(r["net"])) + Decimal(str(r["vat"])))}
            for r in rows
        ],
        "output_net": float(out_net),
        "output_vat": float(out_vat),
        "output_gross": float(out_net + out_vat),
        "reverse_charge_net": float(reverse_charge_net),
        "zero_rated_net": float(zero_rated_net),
        "input_net": float(inp["net"]),
        "input_vat": float(in_vat),
        "input_vat_deductible": not klein,
        "payable": float(out_vat - in_vat),
    }
    # A German business files the UStVA by Kennzahl, by a different deadline,
    # and not at all as a Kleinunternehmer; it was shown the Austrian screen.
    # The Austrian output above stays exactly as it was.
    # The due date for this period, by the pro's country: AT the 15th of the
    # second following month (§ 21 Abs. 1 UStG 1994), DE the 10th of the
    # following month (§ 18 Abs. 1 UStG).
    due = uva_deadlines.deadline(country, year, month=month, quarter=quarter)
    out["deadline"] = due.isoformat() if due else None
    if country == "DE":
        out.update(ustva_de.kennzahlen(rows, input_vat=in_vat, payable=out_vat - in_vat))
        out["filing_required"] = not klein
    return out


async def kleinunternehmer_watch(pro_id: str, year: int) -> dict:
    """Turnover of `year` against the Kleinunternehmer limits.

    Austria counts what was invoiced: the net sum ust_va() reports, by issue
    date, with document discounts, Stornos and Abschläge already netted.
    Germany counts what was received (Abschn. 19.2 Abs. 1 UStAE): the EÜR's
    net income, by payment date. Read only: the flag is the business's own
    answer and nothing here changes it.
    """
    pro = await pg.fetchrow(
        "select is_kleinunternehmer, invoice_country from pro_profiles where id = $1",
        pro_id) or {}
    country = (pro.get("invoice_country") or "AT").upper()
    if not pro.get("is_kleinunternehmer") or country not in klein_limit.LIMITS:
        return {"applies": False, "country": country, "year": year}

    async def turnover(y: int) -> Decimal:
        if klein_limit.LIMITS[country]["basis"] == "received":
            return (await _income(pro_id, *_period(y)))[1]
        return Decimal(str((await ust_va(pro_id, y))["output_net"])).quantize(CENT)

    return klein_limit.assess(country, year, await turnover(year), await turnover(year - 1))


async def pro_country(pro_id: str) -> str:
    return ((await pg.fetchval(
        "select invoice_country from pro_profiles where id = $1", pro_id)) or "AT").upper()


CENT = Decimal("0.01")


def _net_part(paid: Decimal, due_net: Decimal, due_gross: Decimal) -> Decimal:
    """The net share of `paid` euros received on an invoice asking for
    `due_gross`, of which `due_net` is net."""
    if not due_gross:
        return paid
    from decimal import ROUND_HALF_UP
    return (paid * due_net / due_gross).quantize(CENT, rounding=ROUND_HALF_UP)


def income_from_payments(payments: list[dict], start: date, end: date
                         ) -> tuple[Decimal, Decimal]:
    """Gross and net income from the payments received in [start, end).

    Each payment is netted by the invoice it pays, never by a ratio over
    other invoices. Netting every euro received by the year's overall
    net/gross ratio gave a figure that moved whenever an unrelated invoice
    was issued or cancelled, and a 20 % invoice paid in a year that also
    billed 10 % work was netted at neither rate.

    What an invoice asks for is gross_total − prior_payments_gross, of which
    net_total − prior_payments_net is net: for a Schlussrechnung that is the
    Restbetrag after the Abschläge it deducted (each Abschlag is netted by
    its own payments), for everything else the whole invoice. A part payment
    pays every rate on the invoice in proportion. A Kleinunternehmer's or a
    reverse-charge invoice has no VAT in it, so net is what was paid.

    The net is taken on the running total paid on the invoice and differenced,
    so the payments that settle an invoice add up to its net exactly, to the
    cent — two halves of 156,66 do not round to 133,34 when the invoice says
    133,33. A refund (a negative row) runs the same total back down.

    `payments` holds, per invoice, every payment received before `end` in the
    order received, each with `invoice_id`, `amount`, `paid_on`, `due_net`
    and `due_gross`.
    """
    gross = net = Decimal(0)
    for _p, amount, part in payment_nets(payments, start, end):
        gross += amount
        net += part
    return gross, net


def payment_nets(payments: list[dict], start: date, end: date):
    """(payment, gross, net) for each payment received in [start, end), netted
    exactly as income_from_payments nets them, so a per-payment journal adds
    up to the EÜR's figures to the cent. Same input as income_from_payments."""
    cum: dict = {}
    for p in payments:
        key = p["invoice_id"]
        amount = Decimal(str(p["amount"]))
        due_net, due_gross = Decimal(str(p["due_net"])), Decimal(str(p["due_gross"]))
        before = cum.get(key, Decimal(0))
        after = before + amount
        cum[key] = after
        if start <= p["paid_on"] < end:
            yield p, amount, (_net_part(after, due_net, due_gross)
                              - _net_part(before, due_net, due_gross))


async def _income(pro_id: str, start: date, end: date) -> tuple[Decimal, Decimal]:
    payments = await pg.fetch(
        """
        select p.invoice_id, p.amount, p.paid_on,
               i.net_total - i.prior_payments_net as due_net,
               i.gross_total - i.prior_payments_gross as due_gross
          from invoice_payments p
          join invoices i on i.id = p.invoice_id
         where i.pro_id = $1 and p.paid_on < $3
           and p.invoice_id in (
             select q.invoice_id from invoice_payments q
              where q.paid_on >= $2 and q.paid_on < $3)
         order by p.invoice_id, p.paid_on, p.created_at, p.id
        """, pro_id, start, end)
    return income_from_payments([dict(p) for p in payments], start, end)


async def _open_credits(pro_id: str) -> list[dict]:
    """Money received on an invoice that has since been cancelled.

    A Storno takes the invoice's VAT out of the USt-VA, but the customer's
    money is still in the account. Until it is paid back (Rückzahlung, a
    negative payment row booked on the day it leaves) it is income without
    an invoice behind it, and the EÜR and the USt-VA cannot agree. Listed so
    the pro sees it and can book the repayment; not limited to the year,
    because a credit from last December is still owed.

    Also lists payments that legacy data booked on a Storno credit note
    itself — record_payment() refuses those now — so they can be checked.
    """
    rows = await pg.fetch(
        """
        select i.id, i.invoice_number, i.type::text as type, i.paid_total,
               i.cancelled_at, s.invoice_number as storno_number,
               coalesce(nullif(c.company_name, ''), c.name) as customer
          from invoices i
          left join invoices s on s.id = i.cancelled_by_storno_id
          left join customers c on c.id = i.customer_id and c.pro_id = i.pro_id
         where i.pro_id = $1 and i.status <> 'draft' and i.paid_total <> 0
           and (i.cancelled_at is not null or i.type = 'storno')
         order by i.issue_date, i.invoice_number
        """, pro_id)
    return [{
        "invoice_id": str(r["id"]),
        "invoice_number": r["invoice_number"],
        "kind": "payment_on_storno" if r["type"] == "storno" else "refund_due",
        "amount": float(r["paid_total"]),
        "storno_number": r["storno_number"],
        "customer": r["customer"],
    } for r in rows]


async def invoice_counts(pro_id: str, year: int) -> dict[int, int]:
    """Issued invoices per quarter, by issue date. A Storno is a correction,
    not another invoice, and is not counted."""
    start, end = _period(year)
    rows = await pg.fetch(
        """
        select extract(quarter from issue_date)::int as q, count(*) as n
          from invoices
         where pro_id = $1 and status <> 'draft' and type <> 'storno'
           and issue_date >= $2 and issue_date < $3
         group by 1
        """, pro_id, start, end)
    found = {r["q"]: int(r["n"]) for r in rows}
    return {q: found.get(q, 0) for q in (1, 2, 3, 4)}


async def eur(pro_id: str, year: int) -> dict:
    """Einnahmen-Ausgaben-Rechnung (AT) / EÜR (DE) — cash-basis P&L.

    Income is what was actually PAID in the year, not what was invoiced.
    A tradesperson on cash-basis accounting who reports issued invoices
    overstates a year in which a December invoice is settled in January.

    Each payment is netted by the invoice it pays (income_from_payments).
    Money paid back on a cancelled invoice is a negative payment in the year
    it leaves; what is still held on one is listed in `open_credits`.
    """
    start, end = _period(year)

    income_gross, income_net = await _income(pro_id, start, end)
    open_credits = await _open_credits(pro_id)

    expenses = await pg.fetch(
        """
        select category, coalesce(sum(net_amount), 0) as net,
               coalesce(sum(gross_amount), 0) as gross, count(*) as n
          from expenses
         where pro_id = $1 and expense_date >= $2 and expense_date < $3
         group by category order by 2 desc
        """, pro_id, start, end)

    exp_net = sum(Decimal(str(e["net"])) for e in expenses)
    exp_gross = sum(Decimal(str(e["gross"])) for e in expenses)
    svs_paid = sum(Decimal(str(e["net"])) for e in expenses
                   if e["category"] == SVS_CATEGORY)
    return {
        "year": year,
        "svs_paid_net": float(svs_paid),
        "income_gross": float(income_gross),
        "income_net": float(income_net),
        # The VAT inside the money received: what the USt-VA reports on the
        # same invoices, once they are paid in full and every open credit
        # below has been repaid.
        "income_vat": float(income_gross - income_net),
        "open_credits": open_credits,
        "expenses_net": float(exp_net),
        "expenses_gross": float(exp_gross),
        "profit": float(round(income_net - exp_net, 2)),
        "by_category": [
            {"category": e["category"], "net": float(e["net"]),
             "gross": float(e["gross"]), "count": int(e["n"])}
            for e in expenses
        ],
    }


async def datev_settings(pro_id: str) -> dict:
    from services import datev
    raw = await pg.fetchval(
        "select datev_settings from pro_profiles where id = $1", pro_id)
    if isinstance(raw, str):
        import json
        raw = json.loads(raw or "null")
    return datev.normalise_settings(raw)


async def save_datev_settings(pro_id: str, data: dict) -> dict:
    import json

    from services import datev
    s = datev.normalise_settings(data)
    await pg.execute(
        "update pro_profiles set datev_settings = $2::jsonb where id = $1",
        pro_id, json.dumps(s))
    return s


async def _datev_invoices(pro_id: str, start: date, end: date) -> list[dict]:
    rows = await pg.fetch(
        """
        select i.id, i.invoice_number, i.type::text as type, i.issue_date,
               i.service_date_start, i.due_date, i.invoice_country,
               i.discount_pct, i.prior_payments_gross, i.prior_abschlaege,
               o.invoice_number as storno_of_number, o.type::text as storno_of_type,
               o.discount_pct as storno_of_discount_pct,
               o.prior_payments_gross as storno_of_prior_gross,
               o.prior_abschlaege as storno_of_prior_abschlaege,
               coalesce(nullif(c.company_name, ''), c.name, '') as customer
          from invoices i
          left join customers c on c.id = i.customer_id and c.pro_id = i.pro_id
          left join invoices o on o.id = i.storno_of_id
         where i.pro_id = $1 and i.status <> 'draft'
           and i.issue_date >= $2 and i.issue_date < $3
         order by i.issue_date, i.invoice_number
        """, pro_id, start, end)
    if not rows:
        return []
    lines = await pg.fetch(
        """
        select invoice_id, tax_treatment::text as tax_treatment, vat_rate,
               net_amount, vat_amount
          from invoice_lines where invoice_id = any($1::uuid[])
         order by invoice_id, position
        """, [r["id"] for r in rows])
    by_inv: dict = {}
    for l in lines:
        by_inv.setdefault(str(l["invoice_id"]), []).append(l)
    import json
    out = []
    for r in rows:
        r = dict(r)
        r["lines"] = by_inv.get(str(r["id"]), [])
        for k in ("prior_abschlaege", "storno_of_prior_abschlaege"):
            pa = r.get(k)
            r[k] = json.loads(pa) if isinstance(pa, str) else (pa or [])
        out.append(r)
    return out


async def datev_needed_classes(pro_id: str, year: int) -> list[str]:
    """The tax classes the year's invoices book to, for the settings form."""
    from services import datev
    start, end = _period(year)
    seen: list[str] = []
    for inv in await _datev_invoices(pro_id, start, end):
        for cls in datev.invoice_amounts(inv):
            if cls not in seen:
                seen.append(cls)
    return seen


async def datev_extf(pro_id: str, year: int, quarter: Optional[int] = None) -> bytes:
    """DATEV EXTF Buchungsstapel of the period's issued invoices.

    The format, and everything the old export got wrong, is described in
    services/datev.py. Raises datev.MissingAccounts when a tax class has no
    revenue account, rather than writing a booking DATEV would refuse.
    """
    from datetime import timedelta

    from services import datev
    start, end = _period(year, quarter=quarter)
    settings = await datev_settings(pro_id)
    rows = datev.bookings(await _datev_invoices(pro_id, start, end), settings)
    label = f"Rechnungsausgang {year}" + (f" Q{quarter}" if quarter else "")
    return datev.render(rows, settings=settings, start=start,
                        end=end - timedelta(days=1), label=label)


# ── Expenses ───────────────────────────────────────────────────────────
EXPENSE_FIELDS = {
    "job_id", "expense_date", "vendor", "category", "description",
    "net_amount", "vat_rate", "vat_amount", "gross_amount", "payment_method",
    "vat_deductible", "storage_ref", "filename", "ocr_confidence", "ocr_raw",
    "needs_review",
}

# Below this the OCR parse is shown to the pro for confirmation rather than
# silently trusted. A confidently wrong receipt quietly corrupts the books.
OCR_REVIEW_THRESHOLD = 0.75


async def _check_expense_links(pro_id: str, payload: dict,
                               current: Optional[dict] = None) -> None:
    links = ownership.changed(current, job_id=payload.get("job_id"),
                              storage_ref=payload.get("storage_ref"))
    await ownership.require(pro_id, job_id=links.get("job_id"))
    # A receipt behind an expense is kept for seven years (§132 BAO); it has
    # to be this business's upload in the receipts or documents bucket, and
    # it has to exist.
    await ownership.require_stored_file(pro_id, links.get("storage_ref"),
                                        ("receipts", "documents"))


async def create_expense(pro_id: str, data: dict, *,
                         user_id: Optional[str] = None) -> dict:
    """Write an expense. The history row (migration 108) is written by the
    database in the same transaction, naming `user_id`; a date in a locked
    period is refused (repositories/books.py)."""
    from repositories import books
    from services import local_time
    payload = {k: v for k, v in data.items() if k in EXPENSE_FIELDS and v is not None}
    await _check_expense_links(pro_id, payload)
    payload["pro_id"] = pro_id
    # The business's own day, not the database's UTC one: it decides the
    # period the expense is booked in, and whether that period is locked.
    if not payload.get("expense_date"):
        payload["expense_date"] = local_time.today(await pro_country(pro_id))
    await books.refuse_if_locked(pro_id, payload["expense_date"], "Die Ausgabe")

    # Derive whichever of net/vat/gross was not supplied.
    gross = Decimal(str(payload.get("gross_amount") or 0))
    net = Decimal(str(payload.get("net_amount") or 0))
    if payload.get("vat_rate") is None:
        # The pro's own country decides, as on the invoices; this defaulted
        # to Austria's 20 % for everyone.
        payload["vat_rate"] = tax_rules.standard_rate(await pro_country(pro_id))
    rate = Decimal(str(payload["vat_rate"]))
    if gross and not net:
        net = (gross / (1 + rate / 100)).quantize(Decimal("0.01"))
        payload["net_amount"] = net
    elif net and not gross:
        gross = (net * (1 + rate / 100)).quantize(Decimal("0.01"))
        payload["gross_amount"] = gross
    if "vat_amount" not in payload:
        payload["vat_amount"] = (gross - net).quantize(Decimal("0.01"))

    conf = payload.get("ocr_confidence")
    if conf is not None and float(conf) < OCR_REVIEW_THRESHOLD:
        payload["needs_review"] = True

    sql, args = pg.build_insert("expenses", payload)
    async with pg.transaction() as con:
        await books.set_actor(con, user_id)
        return dict(await con.fetchrow(sql, *args))


async def list_expenses(pro_id: str, *, year: Optional[int] = None,
                        category: Optional[str] = None, needs_review: Optional[bool] = None,
                        limit: int = 100, offset: int = 0) -> dict:
    where = ["pro_id = $1"]
    args: list[Any] = [pro_id]
    if year:
        args.extend([date(year, 1, 1), date(year + 1, 1, 1)])
        where.append(f"expense_date >= ${len(args)-1} and expense_date < ${len(args)}")
    if category:
        args.append(category)
        where.append(f"category = ${len(args)}")
    if needs_review is not None:
        where.append("needs_review" if needs_review else "not needs_review")
    clause = " and ".join(where)
    # The sums are of the whole selection, not of the rows on this page.
    agg = await pg.fetchrow(
        "select count(*) as n, coalesce(sum(gross_amount), 0) as gross, "
        "coalesce(sum(vat_amount) filter (where vat_deductible), 0) as input_vat "
        f"from expenses where {clause}", *args)
    args.extend([limit, offset])
    rows = await pg.fetch(
        f"select * from expenses where {clause} order by expense_date desc "
        f"limit ${len(args)-1} offset ${len(args)}", *args)
    return {"expenses": rows, "total": int(agg["n"]),
            "sum_gross": float(agg["gross"]), "sum_input_vat": float(agg["input_vat"])}


async def update_expense(pro_id: str, expense_id: str, data: dict, *,
                         user_id: Optional[str] = None) -> Optional[dict]:
    """Change an expense. Refused when its current date or its new one lies
    in a locked period; the database keeps the before and after values."""
    from repositories import books
    payload = {k: v for k, v in data.items() if k in EXPENSE_FIELDS and v is not None}
    if not payload:
        return await pg.fetchrow(
            "select * from expenses where id = $1 and pro_id = $2", expense_id, pro_id)
    cur = await pg.fetchrow(
        "select job_id, storage_ref, expense_date from expenses "
        "where id = $1 and pro_id = $2", expense_id, pro_id)
    if not cur:
        return None
    await books.refuse_if_locked(pro_id, cur["expense_date"], "Die Ausgabe")
    if payload.get("expense_date"):
        await books.refuse_if_locked(pro_id, payload["expense_date"], "Die Ausgabe")
    await _check_expense_links(pro_id, payload, cur)
    # Any manual edit means a human has looked at it.
    payload["needs_review"] = False

    # Re-derive net/vat/gross whenever any of the three moved. Writing only
    # the supplied column left the other two at their old figures — change a
    # net from 100 to 200 and vat_amount stayed 20, which then fed the input
    # VAT on the USt-VA and the by-category totals on the EÜR. The current row
    # supplies whatever the caller did not send.
    if {"net_amount", "gross_amount", "vat_rate"} & set(payload):
        cur = await pg.fetchrow(
            "select net_amount, gross_amount, vat_rate from expenses "
            "where id = $1 and pro_id = $2", expense_id, pro_id)
        if not cur:
            return None
        rate = Decimal(str(payload.get("vat_rate", cur["vat_rate"] or 0)))
        # Net wins when both are sent; the gross is the derived figure on a
        # receipt a pro is correcting from the paper in their hand.
        if "net_amount" in payload:
            net = Decimal(str(payload["net_amount"]))
            gross = (net * (1 + rate / 100)).quantize(Decimal("0.01"))
        elif "gross_amount" in payload:
            gross = Decimal(str(payload["gross_amount"]))
            net = (gross / (1 + rate / 100)).quantize(Decimal("0.01"))
        else:
            net = Decimal(str(cur["net_amount"] or 0))
            gross = (net * (1 + rate / 100)).quantize(Decimal("0.01"))
        payload["net_amount"] = net
        payload["gross_amount"] = gross
        payload["vat_amount"] = (gross - net).quantize(Decimal("0.01"))

    sql, args = pg.build_update("expenses", payload, "id = $1 and pro_id = $2",
                                [expense_id, pro_id])
    async with pg.transaction() as con:
        await books.set_actor(con, user_id)
        row = await con.fetchrow(sql, *args)
    return dict(row) if row else None


async def delete_expense(pro_id: str, expense_id: str, *,
                         user_id: Optional[str] = None) -> bool:
    """Delete an expense. The database keeps the whole row as a tombstone in
    expense_history (migration 108); a locked period refuses the delete."""
    from repositories import books
    cur = await pg.fetchrow(
        "select expense_date from expenses where id = $1 and pro_id = $2",
        expense_id, pro_id)
    if not cur:
        return False
    await books.refuse_if_locked(pro_id, cur["expense_date"], "Die Ausgabe")
    async with pg.transaction() as con:
        await books.set_actor(con, user_id)
        row = await con.fetchrow(
            "delete from expenses where id = $1 and pro_id = $2 returning id",
            expense_id, pro_id)
    return row is not None


async def dashboard(pro_id: str, year: int) -> dict:
    """Headline numbers for the tax page."""
    e = await eur(pro_id, year)
    # Receivables, not turnover, so the two exclusions are different from the
    # ones used for lifetime value: a cancelled invoice cannot be collected,
    # and a Storno is a credit note rather than a debt. Counting the Storno
    # while dropping the invoice it cancels made outstanding go negative.
    open_inv = await pg.fetchrow(
        """
        select coalesce(sum(outstanding), 0) as outstanding, count(*) as n
          from invoices
         where pro_id = $1 and status <> 'draft' and cancelled_at is null
           and type <> 'storno'
           and payment_state in ('unpaid','partial','overdue')
        """, pro_id)
    review = await pg.fetchval(
        "select count(*) from expenses where pro_id = $1 and needs_review", pro_id)

    # The quarter the pro is standing in, and what it currently owes. The
    # screen showed "Quartal undefined" because nothing here supplied it.
    q = (date.today().month - 1) // 3 + 1
    this_q = await ust_va(pro_id, year, quarter=q)
    klein = await pg.fetchval(
        "select is_kleinunternehmer from pro_profiles where id = $1", pro_id)
    expenses_gross = sum(c["gross"] for c in e["by_category"])

    return {
        **e,
        "outstanding": float(open_inv["outstanding"]),
        "open_invoices": int(open_inv["n"]),
        "receipts_needing_review": int(review or 0),
        # The names the tax dashboard reads. It asked for `revenue_brutto`,
        # `outstanding_brutto`, `expenses_brutto`, `profit_eur`,
        # `ust_due_this_quarter`, `current_quarter` and `is_kleinunternehmer`;
        # this returned none of them, so every tile on the screen read
        # EUR 0,00 for a business with real turnover, and the USt line read
        # "Quartal undefined". Supplied here rather than translated in the
        # component, so the two cannot drift apart again.
        "revenue_brutto": float(e["income_gross"]),
        "outstanding_brutto": float(open_inv["outstanding"]),
        "expenses_brutto": float(expenses_gross),
        # The EÜR's own figure, net against net. This subtracted gross
        # expenses from net income, so the dashboard's Gewinn was lower than
        # the EÜR tab's by the input VAT and the two screens disagreed.
        "profit_eur": float(e["profit"]),
        "current_quarter": f"Q{q}",
        "ust_due_this_quarter": float(this_q["payable"]),
        "is_kleinunternehmer": bool(klein),
        # Which country's screens apply (UStVA vs UVA, SVS or not).
        "country": this_q.get("country") or "AT",
    }


# ── Fahrtenbuch ────────────────────────────────────────────────────────
# The Austrian Kilometergeld rate. Stated as a constant with its year so a
# stale figure shows up in a diff instead of hiding inside an expression.
KM_RATE_EUR = 0.50
KM_RATE_YEAR = 2026


async def mileage(pro_id: str, year: int) -> dict:
    """Travel billed on work that was actually finished this year.

    Built from the `travel` positions on accepted quotes rather than from a
    separate log, because a separate log is a thing nobody fills in. What a pro
    charged for getting there is already recorded on every quote they sent, and
    it is the same figure the Finanzamt would want to see substantiated.

    The kilometres are derived, not measured, and labelled as such. A
    Fahrtenbuch that satisfies §16 EStG needs date, destination, purpose and
    odometer readings; this has the first three and infers the fourth from the
    money. It is a starting point for an accountant, not a substitute for the
    book — and the response says so rather than letting the number look
    authoritative.
    """
    start, end = _period(year)
    rows = await pg.fetch(
        """
        select j.completed_at::date as trip_date, j.title, j.site_city,
               j.site_postal_code, q.quote_number,
               sum(l.net_amount) as travel_net
          from quote_lines l
          join quotes q on q.id = l.quote_id
          join jobs j on j.id = q.job_id and j.pro_id = q.pro_id
         where q.pro_id = $1 and q.status = 'accepted'
           and l.kind = 'travel' and l.is_selected
           and j.completed_at >= $2 and j.completed_at < $3
           and j.deleted_at is null
         group by j.completed_at, j.title, j.site_city, j.site_postal_code,
                  q.quote_number
        having sum(l.net_amount) > 0
         order by j.completed_at
        """, pro_id, start, end)

    trips = [{
        "date": r["trip_date"],
        "job_title": r["title"],
        "destination": " ".join(filter(None, [r["site_postal_code"], r["site_city"]])),
        "reference": r["quote_number"],
        "travel_net_eur": float(r["travel_net"]),
        "implied_km": round(float(r["travel_net"]) / KM_RATE_EUR, 1),
    } for r in rows]
    total = round(sum(t["travel_net_eur"] for t in trips), 2)
    return {
        "year": year,
        "km_rate_eur": KM_RATE_EUR,
        "km_rate_year": KM_RATE_YEAR,
        "trip_count": len(trips),
        "total_net_eur": total,
        "implied_km": round(total / KM_RATE_EUR, 1) if total else 0,
        "trips": trips,
        "basis": "Aus den Anfahrts-Positionen angenommener Angebote zu "
                 "abgeschlossenen Aufträgen.",
        "caveat": "Die Kilometer sind aus dem verrechneten Betrag abgeleitet, "
                  "nicht gemessen. Ein Fahrtenbuch nach § 16 EStG verlangt "
                  "zusätzlich Kilometerstände; diese Aufstellung ersetzt es "
                  "nicht.",
    }


# ── CSV exports ────────────────────────────────────────────────────────
def _csv(header: list[str], rows: list[list]) -> str:
    """Semicolon-separated with a UTF-8 BOM.

    Both are for Excel in a German locale, which is where these files go. A
    comma-separated file opens as one column per row, and without the BOM
    every umlaut in a supplier name arrives mangled. Neither is a detail an
    accountant will debug — they will just say the export is broken.
    """
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_MINIMAL,
                   lineterminator="\r\n")
    w.writerow(header)
    for r in rows:
        # Names and descriptions are user text; see services.csv_safe.
        w.writerow(csv_safe.row(r))
    return "\ufeff" + buf.getvalue()


def _de(v) -> str:
    """1234.5 -> "1234,50". German decimal comma, no thousands separator —
    a separator would need quoting and accountants import these raw."""
    return f"{float(v or 0):.2f}".replace(".", ",")


async def revenue_csv(pro_id: str, year: int) -> str:
    """Every issued document of the year, each with the revenue it adds.

    Netto/USt/Brutto are what the document itself contributes, so the column
    sums equal the USt-VA and DATEV, which book a Schlussrechnung at its
    Restbetrag. A Schlussrechnung restates the whole job and deducts the
    Abschläge already listed on their own rows; listing it at its full total
    counted every Abschlag twice. The full figure and the deduction are in
    the last two columns, so nothing on the printed invoice is hidden. A
    Storno mirrors the document it cancels.
    """
    start, end = _period(year)
    rows = await pg.fetch(
        """
        select i.issue_date, i.invoice_number, i.type::text as type,
               -- A Storno mirrors the document it cancels, read from that
               -- one: a Storno of a Schlussrechnung issued before its
               -- deduction was reversed carries none of its own, and the
               -- USt-VA mirrors the original as well.
               case when o.id is not null then -(o.net_total - o.prior_payments_net)
                    else i.net_total - i.prior_payments_net end as net,
               case when o.id is not null
                    then -(o.vat_total - (o.prior_payments_gross - o.prior_payments_net))
                    else i.vat_total - (i.prior_payments_gross - i.prior_payments_net) end as vat,
               case when o.id is not null then -(o.gross_total - o.prior_payments_gross)
                    else i.gross_total - i.prior_payments_gross end as gross,
               i.gross_total,
               case when o.id is not null then -o.prior_payments_gross
                    else i.prior_payments_gross end as prior_payments_gross,
               i.status, c.name as customer, c.country
          from invoices i
          left join invoices o on o.id = i.storno_of_id and i.type = 'storno'
          left join customers c on c.id = i.customer_id and c.pro_id = i.pro_id
         where i.pro_id = $1 and i.status <> 'draft'
           and i.issue_date >= $2 and i.issue_date < $3
         order by i.issue_date, i.invoice_number
        """, pro_id, start, end)
    kinds = {"standard": "Rechnung", "abschlag": "Abschlagsrechnung",
             "schluss": "Schlussrechnung", "storno": "Stornorechnung"}
    return _csv(
        ["Belegdatum", "Rechnungsnummer", "Kunde", "Land", "Netto", "USt",
         "Brutto", "Status", "Art", "Rechnungsbetrag brutto",
         "abzgl. Abschläge brutto"],
        [[r["issue_date"].strftime("%d.%m.%Y"), r["invoice_number"] or "",
          r["customer"] or "", r["country"] or "", _de(r["net"]),
          _de(r["vat"]), _de(r["gross"]), r["status"],
          kinds.get(r["type"], r["type"]), _de(r["gross_total"]),
          _de(r["prior_payments_gross"])]
         for r in rows])


async def expenses_csv(pro_id: str, year: int) -> str:
    start, end = _period(year)
    rows = await pg.fetch(
        """
        select expense_date, vendor, category, description, net_amount,
               vat_rate, vat_amount, gross_amount, vat_deductible, filename
          from expenses
         where pro_id = $1 and expense_date >= $2 and expense_date < $3
         order by expense_date
        """, pro_id, start, end)
    return _csv(
        ["Belegdatum", "Lieferant", "Kategorie", "Bezeichnung", "Netto",
         "USt-Satz", "USt", "Brutto", "Vorsteuerabzug", "Beleg"],
        [[r["expense_date"].strftime("%d.%m.%Y"), r["vendor"] or "",
          r["category"], r["description"] or "", _de(r["net_amount"]),
          _de(r["vat_rate"]), _de(r["vat_amount"]), _de(r["gross_amount"]),
          "ja" if r["vat_deductible"] else "nein", r["filename"] or ""]
         for r in rows])
