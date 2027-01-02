"""Invoices.

The database enforces the hard rules (gap-free numbering, immutability,
mandatory Leistungszeitpunkt). This layer enforces the ones that need
business context: which tax treatment applies, what a Schlussrechnung nets
off, and what a Storno mirrors.

Issuing runs inside a single transaction. That is not decoration — the
number is allocated by a trigger during the same statement, so if anything
later in the transaction fails, the counter rolls back with it and the
series stays gap-free. Splitting this across transactions is precisely the
defect the MongoDB build shipped.
"""
from __future__ import annotations

import json
from decimal import Decimal, ROUND_HALF_UP

# Money is rounded per line and then summed, which is the convention every
# other total in this system follows — the quote trigger, the invoice_lines
# generated columns, the PDF's per-rate table and the USt-VA grouping all
# agree on it.
CENT = Decimal("0.01")
from datetime import date, timedelta
from typing import Any, Optional

from db import pg
from repositories import customers as customers_repo
from repositories import ownership
from services import tax_rules

LINE_FIELDS = {
    "position", "kind", "description", "qty", "unit", "unit_price",
    "discount_pct", "tax_treatment", "vat_rate",
    "source_quote_line_id", "source_change_order_id",
}


def _d(v: Any) -> Decimal:
    return Decimal(str(v or 0))


class ForeignSite(ValueError):
    """issue() refused: the work site is in another country than the pro's
    (see tax_rules.foreign_site_refusal)."""


# What "offen" means wherever money owed is counted: issued, not paid off,
# not cancelled, and not itself a credit note. Werkzeuge (via
# /api/jobs/counts) and Meine Rechnungen (via /api/invoices/stats) counted it
# two different ways — one with cancelled invoices and Stornos, one without,
# one over every year and one over the current year only — so the same pro
# was told "8 offen" on one screen and "6 Rechn." on the next. Both read this.
RECEIVABLE_SQL = (
    "status <> 'draft' and payment_state in ('unpaid','partial','overdue') "
    "and outstanding > 0 and cancelled_at is null and type <> 'storno'")


async def receivables(pro_id: str, *, year: Optional[int] = None) -> dict:
    """Money issued and still owed, gross: the count and the sum.

    Over every year unless one is asked for. An invoice from December that is
    still unpaid in January is still owed; scoping it to the current year made
    it vanish from "offen" on New Year's Day.
    """
    row = await pg.fetchrow(
        f"select count(*) as n, coalesce(sum(outstanding), 0) as gross "
        f"from invoices where pro_id = $1 and {RECEIVABLE_SQL} "
        f"and ($2::int is null or extract(year from issue_date) = $2::int)",
        pro_id, year)
    return {"count": int(row["n"] or 0), "gross": _d(row["gross"] or 0)}


async def _site_country(inv) -> Optional[str]:
    if not inv["job_id"]:
        return None
    job = await pg.fetchrow(
        "select site_address, site_postal_code, site_city, site_country "
        "from jobs where id = $1", inv["job_id"])
    return tax_rules.site_country_of(job)


async def _site_refusal(fetchrow, inv) -> Optional[str]:
    if not inv["job_id"]:
        return None
    job = await fetchrow(
        "select site_address, site_postal_code, site_city, site_country "
        "from jobs where id = $1", inv["job_id"])
    return tax_rules.foreign_site_refusal(
        inv["invoice_country"], tax_rules.site_country_of(dict(job) if job else None))


class IncompleteInvoice(ValueError):
    """issue() refused: mandatory invoice fields are missing.

    `missing` carries the codes from tax_rules.MISSING_LABELS so the screen
    can say exactly what to fill in.
    """

    def __init__(self, missing: list[str]):
        self.missing = missing
        super().__init__(tax_rules.missing_message(missing))


class AlreadyInvoiced(ValueError):
    """issue() refused: the job already has a live standard or final invoice.

    A second one on top bills the customer twice for the same work. It is
    not forbidden — a forgotten extra can be billed on its own — but it has
    to be asked for (`confirm_additional`), not happen because the editor
    offered an empty form after the first invoice.
    """

    def __init__(self, existing: dict):
        self.existing = existing
        n = existing.get("invoice_number") or ""
        day = existing.get("issue_date")
        when = f" am {day.strftime('%d.%m.%Y')}" if day else ""
        gross = _eur_de(_d(existing.get("gross_total")))
        super().__init__(
            f"Für diesen Auftrag wurde{when} bereits die Rechnung {n} über "
            f"{gross} € ausgestellt. Eine weitere Rechnung würde den Kunden "
            "doppelt belasten. Wenn Sie wirklich eine zusätzliche Rechnung "
            "ausstellen möchten, bestätigen Sie das bitte ausdrücklich. "
            f"(Invoice {n} has already been issued for this job.)")

    def detail(self) -> dict:
        e = self.existing
        return {"code": "job_already_invoiced", "message": str(self),
                "invoice_id": str(e.get("id")) if e.get("id") else None,
                "invoice_number": e.get("invoice_number"),
                "issue_date": e["issue_date"].isoformat() if e.get("issue_date") else None,
                "gross_total": str(_d(e.get("gross_total")))}


async def _already_invoiced(con, inv, lines) -> Optional[dict]:
    """The live standard/final invoice a new standard invoice would duplicate.

    Only a `standard` draft is checked: an Abschlag after the final invoice
    and a second Schlussrechnung are refused outright elsewhere. A draft that
    carries nothing but approved Nachträge is the intended way to bill extras
    after the final invoice, and the Nachtrag check in issue() already stops
    one from being billed twice, so it needs no confirmation.
    """
    if inv["type"] != "standard" or not inv["job_id"]:
        return None
    if lines and all(l["source_change_order_id"] for l in lines):
        return None
    row = await con.fetchrow(
        """
        select id, invoice_number, issue_date, gross_total from invoices
         where job_id = $1 and id <> $2 and status <> 'draft'
           and cancelled_at is null and type in ('standard', 'schluss')
         order by issue_date desc, invoice_number desc
         limit 1
        """, inv["job_id"], inv["id"])
    return dict(row) if row else None


async def _follow_profile(con, pro_id: str, inv) -> bool:
    """Bring a draft in line with the pro's tax status as it is now.

    create_draft() wrote `invoice_country` and `is_kleinunternehmer` onto the
    draft and nothing ever looked again. An Austrian pro who drew up a draft,
    then (rightly) ticked "Kleinunternehmer" in Settings, kept a draft that
    charged 20 % and demanded a UID they do not have: readiness and issue()
    both read the stale header, so the button stayed disabled for good and
    the only way out was to delete the draft and start over.

    A draft has no legal effect yet, so it follows the profile: the header is
    updated and the lines are re-taxed the way readdress_drafts_for_job()
    re-taxes them for a new customer. An issued invoice keeps what it was
    issued with — it never reaches here — and a Storno copies its original.
    Returns whether anything changed.
    """
    if inv["status"] != "draft" or inv["type"] == "storno":
        return False
    pro = await con.fetchrow(
        "select invoice_country, is_kleinunternehmer from pro_profiles where id = $1", pro_id)
    if not pro:
        return False
    country = (pro["invoice_country"] or "AT").upper()
    ku = bool(pro["is_kleinunternehmer"])
    old_country = (inv["invoice_country"] or "AT").upper()
    if country == old_country and ku == bool(inv["is_kleinunternehmer"]):
        return False
    ctx = await _tax_context(pro_id, str(inv["customer_id"]) if inv["customer_id"] else None,
                             con=con)
    rows = await con.fetch(
        "select * from invoice_lines where invoice_id = $1 order by position", inv["id"])
    carried = []
    for l in rows:
        line = tax_rules.carried_line(dict(l))
        if country != old_country:
            # 20 % is an Austrian rate; a line moving to a German invoice
            # takes the German one for the same treatment.
            line.pop("vat_rate", None)
        carried.append(tax_rules.resolve_carried(ctx, line))
    await con.execute(
        "update invoices set invoice_country = $2, is_kleinunternehmer = $3 where id = $1",
        inv["id"], country, ku)
    await con.execute("delete from invoice_lines where invoice_id = $1", inv["id"])
    await _insert_lines(con, str(inv["id"]), carried, ctx)
    return True


async def follow_profile(pro_id: str, invoice_id: str) -> bool:
    """_follow_profile() for one draft, in its own transaction.

    Read first without one: nearly always the draft already matches, and
    every open of a draft passes through here."""
    row = await pg.fetchrow(
        """
        select 1 from invoices i join pro_profiles p on p.id = i.pro_id
         where i.id = $1 and i.pro_id = $2 and i.status = 'draft' and i.type <> 'storno'
           and (upper(coalesce(p.invoice_country, 'AT')) <> upper(coalesce(i.invoice_country, 'AT'))
                or coalesce(p.is_kleinunternehmer, false) <> coalesce(i.is_kleinunternehmer, false))
        """, invoice_id, pro_id)
    if not row:
        return False
    async with pg.transaction() as con:
        inv = await con.fetchrow(
            "select * from invoices where id = $1 and pro_id = $2 for update",
            invoice_id, pro_id)
        if not inv:
            return False
        return await _follow_profile(con, pro_id, inv)


def _money(v: Decimal) -> Decimal:
    return v.quantize(CENT, rounding=ROUND_HALF_UP)


async def prior_abschlaege(con, job_id) -> list[dict]:
    """The live Abschlagsrechnungen on a job, each split by VAT rate.

    A Schlussrechnung has to deduct each of them with its own net and tax
    (§ 14 Abs. 5 UStG DE, UStR Rz 1525 AT), not as one gross lump. The split
    is computed the way issue() computed the Abschlag's own totals — per line,
    document discount applied, each rounded to the cent — so the rows add up
    to the figures printed on the Abschlag itself.

    `con` is anything with fetch(): a transaction inside issue(), the pool
    module for the draft preview.
    """
    if not job_id:
        return []
    invs = await con.fetch(
        """
        select id, invoice_number, issue_date, discount_pct,
               net_total, vat_total, gross_total
          from invoices
         where job_id = $1 and type = 'abschlag'
           and status <> 'draft' and cancelled_at is null
         order by issue_date, invoice_number
        """, job_id)
    out = []
    for inv in invs:
        keep = Decimal(1) - _d(inv["discount_pct"]) / Decimal(100)
        rates: dict[Decimal, dict[str, Decimal]] = {}
        for l in await con.fetch(
                "select vat_rate, net_amount, vat_amount from invoice_lines "
                "where invoice_id = $1", inv["id"]):
            b = rates.setdefault(_d(l["vat_rate"]), {"net": Decimal(0), "vat": Decimal(0)})
            b["net"] += _money(_d(l["net_amount"]) * keep)
            b["vat"] += _money(_d(l["vat_amount"]) * keep)
        out.append({
            "invoice_id": str(inv["id"]),
            "invoice_number": inv["invoice_number"],
            "issue_date": inv["issue_date"].isoformat() if inv["issue_date"] else None,
            "net": str(_d(inv["net_total"])),
            "vat": str(_d(inv["vat_total"])),
            "gross": str(_d(inv["gross_total"])),
            "rates": [{"vat_rate": str(r), "net": str(b["net"]), "vat": str(b["vat"])}
                      for r, b in sorted(rates.items())],
        })
    return out


async def _live_types(con, job_id) -> set[str]:
    """Which invoice types are already issued and standing on this job."""
    if not job_id:
        return set()
    rows = await con.fetch(
        "select distinct type::text as type from invoices where job_id = $1 "
        "and status <> 'draft' and cancelled_at is null and type <> 'storno'", job_id)
    return {r["type"] for r in rows}


async def _assert_owned(pro_id: str, *, customer_id: Optional[str] = None,
                        job_id: Optional[str] = None) -> None:
    """Refuse ids belonging to another business.

    Raises LookupError, which every caller already maps to a 404 — the same
    answer a nonexistent id gets, so probing cannot distinguish "not yours"
    from "not there".
    """
    await ownership.require(pro_id, customer_id=customer_id, job_id=job_id)


async def _tax_context(pro_id: str, customer_id: Optional[str],
                       *, is_bauleistung: bool = False, con=None) -> tax_rules.TaxContext:
    # `con`: read on the caller's transaction rather than taking a second
    # pool connection while that one is held.
    db = con or pg
    pro = await db.fetchrow(
        "select invoice_country, is_kleinunternehmer from pro_profiles where id = $1", pro_id)
    cust = None
    if customer_id:
        cust = await db.fetchrow(
            "select country, type, vat_id, vat_id_validated_at, is_bauleister "
            "from customers where id = $1 and pro_id = $2", customer_id, pro_id)
    return tax_rules.TaxContext(
        supplier_country=(pro or {}).get("invoice_country") or "AT",
        customer_country=(cust or {}).get("country") or (pro or {}).get("invoice_country") or "AT",
        customer_is_business=((cust or {}).get("type") == "business"),
        customer_has_valid_vat_id=bool((cust or {}).get("vat_id_validated_at")),
        customer_is_bauleister=bool((cust or {}).get("is_bauleister")),
        supplier_is_kleinunternehmer=bool((pro or {}).get("is_kleinunternehmer")),
        is_bauleistung=is_bauleistung,
    )


async def create_draft(pro_id: str, *, job_id: Optional[str] = None,
                       customer_id: Optional[str] = None,
                       invoice_type: str = "standard",
                       lines: Optional[list[dict]] = None,
                       **fields) -> dict:
    """Create a draft and its lines. Drafts are freely editable; nothing is
    frozen and no number is consumed until issue()."""
    # Both ids come straight off the request, and the foreign keys point at
    # `customers(id)` and `jobs(id)` with nothing tying either to `pro_id`.
    # Without this check, posting another business's customer uuid returned
    # their name from the invoice list and, at issue(), froze their whole row
    # — address, email, phone, vat_id, private notes — into an immutable
    # `customer_snapshot` that erasure is then obliged to keep for ten years.
    await _assert_owned(pro_id, customer_id=customer_id, job_id=job_id)
    await ownership.require_line_sources(pro_id, lines or [])
    ctx = await _tax_context(pro_id, customer_id)
    allowed = {"service_date_start", "service_date_end", "due_date",
               "payment_terms_days", "note", "storno_of_id", "corrects_id",
               # Carried from the accepted quote by draft_invoice_from_job.
               "discount_pct",
               # Wave E P02 (migration 088): the accepted quote's Skonto.
               "skonto_pct", "skonto_days"}
    payload: dict[str, Any] = {k: v for k, v in fields.items() if k in allowed and v is not None}
    payload.update({
        "pro_id": pro_id, "job_id": job_id, "customer_id": customer_id,
        "type": invoice_type, "status": "draft",
        "invoice_country": ctx.supplier_country,
        "is_kleinunternehmer": ctx.supplier_is_kleinunternehmer,
    })

    async with pg.transaction() as con:
        cols = list(payload)
        row = await con.fetchrow(
            f"insert into invoices ({', '.join(cols)}) "
            f"values ({pg.placeholders(len(cols))}) returning *",
            *payload.values(),
        )
        if lines:
            await _insert_lines(con, str(row["id"]), lines, ctx)
        return dict(row)


async def _insert_lines(con, invoice_id: str, lines: list[dict],
                        ctx: tax_rules.TaxContext) -> None:
    for i, raw in enumerate(lines, start=1):
        line = {k: v for k, v in raw.items() if k in LINE_FIELDS}
        line.setdefault("position", i)
        line.setdefault("kind", "labor")

        treatment = tax_rules.resolve_treatment(
            ctx, requested=line.get("tax_treatment"))
        line["tax_treatment"] = treatment
        # An explicit rate wins only when it is not a zero-rated treatment;
        # letting a caller put 20% on a §13b line would produce an illegal
        # invoice.
        line["vat_rate"] = tax_rules.line_rate(treatment, line.get("vat_rate"), ctx.supplier_country)

        line["invoice_id"] = invoice_id
        cols = list(line)
        await con.execute(
            f"insert into invoice_lines ({', '.join(cols)}) "
            f"values ({pg.placeholders(len(cols))})",
            *line.values(),
        )


async def replace_lines(pro_id: str, invoice_id: str, lines: list[dict]) -> dict:
    inv = await get(pro_id, invoice_id)
    if not inv:
        raise LookupError("Invoice not found")
    if inv["status"] != "draft":
        raise PermissionError("Only a draft invoice can be edited. Issue a Storno instead.")
    await ownership.require_line_sources(pro_id, lines)
    ctx = await _tax_context(pro_id, str(inv["customer_id"]) if inv["customer_id"] else None)
    async with pg.transaction() as con:
        await con.execute("delete from invoice_lines where invoice_id = $1", invoice_id)
        await _insert_lines(con, invoice_id, lines, ctx)
    return await get(pro_id, invoice_id)


async def readdress_drafts_for_job(pro_id: str, job_id: str, customer_id: str) -> None:
    """A draft invoice written before the job had a customer takes the one
    the job now has, re-taxed for them. Without this the draft stayed
    addressed to nobody, and issue() refuses it for exactly that reason.
    Drafts that name a customer were addressed on purpose and are left be."""
    rows = await pg.fetch(
        "select id from invoices where job_id = $1 and pro_id = $2 "
        "and status = 'draft' and customer_id is null", job_id, pro_id)
    if not rows:
        return
    ctx = await _tax_context(pro_id, customer_id)
    for inv in rows:
        lines = await pg.fetch(
            "select * from invoice_lines where invoice_id = $1 order by position", inv["id"])
        carried = [tax_rules.resolve_carried(ctx, tax_rules.carried_line(dict(l)))
                   for l in lines]
        async with pg.transaction() as con:
            await con.execute(
                "update invoices set customer_id = $2 where id = $1", inv["id"], customer_id)
            await con.execute("delete from invoice_lines where invoice_id = $1", inv["id"])
            await _insert_lines(con, str(inv["id"]), carried, ctx)


# What a draft's header may be changed to. The lines have their own PUT.
DRAFT_HEADER = {"service_date_start", "service_date_end", "payment_terms_days", "note"}


async def update_draft(pro_id: str, invoice_id: str, data: dict) -> dict:
    """Edit a draft's header: the Leistungsdatum above all.

    There was no way to set it. A draft took the job's lead date (the day the
    customer first called) or, failing that, the day it was issued, and that
    date decides which VAT period the revenue falls in.

    `None` clears a field, so a wrongly prefilled end date can be removed.
    """
    inv = await pg.fetchrow(
        "select id, status, service_date_start, service_date_end from invoices "
        "where id = $1 and pro_id = $2", invoice_id, pro_id)
    if not inv:
        raise LookupError("Invoice not found")
    if inv["status"] != "draft":
        raise PermissionError("Only a draft invoice can be edited. Issue a Storno instead.")
    payload = {k: v for k, v in data.items() if k in DRAFT_HEADER}
    if not payload:
        return await get(pro_id, invoice_id)
    start = payload.get("service_date_start", inv["service_date_start"])
    end = payload.get("service_date_end", inv["service_date_end"])
    if start and end and end < start:
        raise ValueError(
            "Das Ende des Leistungszeitraums liegt vor seinem Beginn. "
            "(The service period ends before it starts.)")
    sql, args = pg.build_update("invoices", payload, "id = $1 and pro_id = $2",
                                [invoice_id, pro_id])
    await pg.execute(sql, *args)
    return await get(pro_id, invoice_id)


BANK_WARNING = (
    "Keine Bankverbindung hinterlegt: Auf der Rechnung stehen weder IBAN noch "
    "QR-Code, Ihr Kunde weiß nicht, wohin er überweisen soll.",
    "No bank details on file: the invoice will carry no IBAN and no QR code, "
    "so your customer cannot transfer the money.")


async def readiness(pro_id: str, invoice_id: str) -> dict:
    """What issue() would refuse over, asked before pressing the button.

    Same rule (tax_rules.missing_for_issue), so the screen and the server
    cannot disagree about whether a draft is complete.
    """
    # The draft follows the pro's current tax status before it is judged:
    # a Kleinunternehmer is not asked for a UID because the draft predates
    # the box being ticked.
    await follow_profile(pro_id, invoice_id)
    inv = await pg.fetchrow(
        "select * from invoices where id = $1 and pro_id = $2", invoice_id, pro_id)
    if not inv:
        raise LookupError("Invoice not found")
    lines = await pg.fetch(
        "select net_amount, vat_amount, tax_treatment, source_change_order_id "
        "from invoice_lines where invoice_id = $1", invoice_id)
    keep = Decimal(1) - _d(inv["discount_pct"] or 0) / Decimal(100)
    gross = sum(((_d(l["net_amount"]) + _d(l["vat_amount"])) * keep) for l in lines)
    pro = await pg.fetchrow(
        "select p.*, u.name from pro_profiles p join users u on u.id = p.user_id "
        "where p.id = $1", pro_id)
    cust = None
    if inv["customer_id"]:
        cust = await pg.fetchrow("select * from customers where id = $1", inv["customer_id"])
    missing = tax_rules.missing_for_issue(
        country=inv["invoice_country"],
        is_kleinunternehmer=bool(inv["is_kleinunternehmer"]),
        pro=pro, customer=cust,
        service_date_start=inv["service_date_start"],
        line_count=len(lines), gross=float(gross),
        reverse_charge=any(l["tax_treatment"] == "reverse_charge_13b" for l in lines),
    )
    blocked = await _site_refusal(pg.fetchrow, inv)
    # Not mandatory by law, so not in `missing`, but an invoice without an
    # account is one the customer cannot pay: the PDF prints no bank block
    # and no GiroCode, and that copy is frozen at issue.
    warnings = []
    if inv["type"] != "storno" and not ((pro or {}).get("bank_iban") or "").strip():
        warnings.append({"code": "supplier_bank", "de": BANK_WARNING[0], "en": BANK_WARNING[1]})
    existing = (await _already_invoiced(pg, inv, lines)
                if inv["status"] == "draft" else None)
    return {
        "ready": not missing and not blocked and inv["status"] == "draft",
        "missing": [{"code": c, "de": tax_rules.MISSING_LABELS[c][0],
                     "en": tax_rules.MISSING_LABELS[c][1]} for c in missing],
        "warnings": warnings,
        # The live invoice this one would duplicate; issuing then needs
        # `confirm_additional`.
        "already_invoiced": AlreadyInvoiced(existing).detail() if existing else None,
        # Not a missing field but a refusal: the work site is abroad.
        "blocked": blocked,
        "site_country": await _site_country(inv) if blocked else None,
    }


async def issue(pro_id: str, invoice_id: str, *,
                service_date_start=None, service_date_end=None,
                payment_terms_days: Optional[int] = None,
                user_id: Optional[str] = None,
                confirm_additional: bool = False) -> dict:
    """Freeze and issue. One transaction, so the number is consumed only if
    the whole operation succeeds.

    `confirm_additional` is the pro saying "yes, a further invoice on a job
    that already has its invoice" — without it that is refused with
    AlreadyInvoiced."""
    async with pg.transaction() as con:
        inv = await con.fetchrow(
            "select * from invoices where id = $1 and pro_id = $2 for update",
            invoice_id, pro_id)
        if not inv:
            raise LookupError("Invoice not found")
        if inv["status"] != "draft":
            raise PermissionError(f"Invoice {inv['invoice_number']} is already issued.")
        # Issued under the tax status the pro has now, not the one they had
        # when the draft was drawn up (see _follow_profile).
        if await _follow_profile(con, pro_id, inv):
            inv = await con.fetchrow(
                "select * from invoices where id = $1 and pro_id = $2", invoice_id, pro_id)

        lines = await con.fetch(
            "select * from invoice_lines where invoice_id = $1 order by position", invoice_id)
        if not lines:
            raise ValueError(
                "Eine Rechnung ohne Positionen kann nicht ausgestellt werden. "
                "Bitte mindestens eine Position eintragen.")

        # The two ways a job gets billed twice. A plain invoice on top of
        # Abschläge charges the whole contract again — it has to be the
        # Schlussrechnung, which deducts them. And an Abschlag after the final
        # or full invoice asks for money the customer has already been billed.
        live = await _live_types(con, inv["job_id"])
        if inv["type"] == "standard" and "abschlag" in live \
                and not live & {"standard", "schluss"}:
            raise ValueError(
                "Für diesen Auftrag gibt es bereits Abschlagsrechnungen. Bitte "
                "eine Schlussrechnung ausstellen — sie zieht die Abschläge ab.")
        if inv["type"] == "abschlag" and live & {"standard", "schluss"}:
            raise ValueError(
                "Dieser Auftrag ist bereits vollständig abgerechnet. Eine "
                "Abschlagsrechnung ist nicht mehr möglich.")
        # A third: an older draft still carrying the quote's positions or a
        # Nachtrag that another invoice has since billed. Drafts are no longer
        # duplicated, but one drawn up before the final invoice is still in the
        # list with an "Ausstellen" button, and issuing it billed it all again.
        if inv["type"] in ("standard", "schluss") and inv["job_id"]:
            q_ids = [l["source_quote_line_id"] for l in lines if l["source_quote_line_id"]]
            co_ids = [l["source_change_order_id"] for l in lines if l["source_change_order_id"]]
            if q_ids or co_ids:
                twice = await con.fetchval(
                    """
                    select i.invoice_number from invoice_lines l
                      join invoices i on i.id = l.invoice_id
                     where i.job_id = $1 and i.id <> $2 and i.status <> 'draft'
                       and i.cancelled_at is null and i.type in ('standard', 'schluss')
                       and (l.source_quote_line_id = any($3::uuid[])
                            or l.source_change_order_id = any($4::uuid[]))
                     limit 1
                    """, inv["job_id"], invoice_id, q_ids, co_ids)
                if twice:
                    raise ValueError(
                        f"Positionen dieses Entwurfs sind bereits mit Rechnung "
                        f"{twice} abgerechnet. Bitte den Entwurf löschen oder "
                        "diese Positionen entfernen.")
        # A fourth, and the one that happened: the job already has its
        # invoice, and a second draft with hand-typed positions (or a
        # Wartungsvertrag's price) was issued beside it — RG-0002 and RG-0003
        # for the same visit, without a word. The checks above only see
        # positions that carry a quote or Nachtrag id.
        if not confirm_additional:
            existing = await _already_invoiced(con, inv, lines)
            if existing:
                raise AlreadyInvoiced(existing)

        # The document discount, applied after each line's own. `quotes` has
        # always had one and `invoices` did not, so an offer accepted at 10 %
        # off was billed at full price — the entire discount, silently, and
        # the invoice then exceeded the `contract_amount` written at accept().
        #
        # Applied per line rather than to the total so the VAT breakdown stays
        # right: a discount taken off a mixed 20/10 invoice has to reduce each
        # rate's base in proportion, and rounding per line is the convention
        # every other total in this system already follows.
        doc_disc = _d(inv["discount_pct"] or 0) / Decimal(100)
        keep = Decimal(1) - doc_disc

        def _net(l):
            return (_d(l["net_amount"]) * keep).quantize(CENT, rounding=ROUND_HALF_UP)

        def _vat(l):
            return (_d(l["vat_amount"]) * keep).quantize(CENT, rounding=ROUND_HALF_UP)

        net = sum(_net(l) for l in lines)
        vat = sum(_vat(l) for l in lines)
        labor = sum(_net(l) for l in lines if l["kind"] == "labor")
        material = sum(_net(l) for l in lines if l["kind"] == "material")
        # Travel is kept apart from labour so neither column name lies, but
        # the §35a deductible base is labour + travel: the statute covers
        # Arbeits-, Maschinen- und Fahrtkosten and excludes only material.
        travel = sum(_net(l) for l in lines if l["kind"] == "travel")
        reverse_charge = any(l["tax_treatment"] == "reverse_charge_13b" for l in lines)

        # A Schlussrechnung nets off what was already invoiced and paid on
        # this job's Abschlagsrechnungen. Getting this wrong is the classic
        # manual error — the customer is billed twice for the same work.
        #
        # Kept per Abschlag and per rate, not only as two sums: the PDF has to
        # deduct each one with its own net and tax, and a lump "bisherige
        # Abschlagszahlungen" restated the whole VAT without taking any back.
        prior_net = prior_gross = Decimal(0)
        prior_list: list[dict] = []
        if inv["type"] == "schluss" and live & {"standard", "schluss"}:
            raise ValueError(
                "Für diesen Auftrag gibt es bereits eine Schluss- oder "
                "Gesamtrechnung. Weitere Leistungen bitte als normale Rechnung.")
        if inv["type"] == "schluss" and inv["job_id"]:
            prior_list = await prior_abschlaege(con, inv["job_id"])
            prior_net = sum((_d(p["net"]) for p in prior_list), Decimal(0))
            prior_gross = sum((_d(p["gross"]) for p in prior_list), Decimal(0))
            if prior_gross > net + vat:
                raise ValueError(
                    "Die Abschläge sind höher als die Schlussrechnung. Bitte die "
                    "Positionen prüfen oder eine Abschlagsrechnung stornieren.")

        # Counterparty details frozen as they stand now.
        pro_snap = await con.fetchrow(
            "select p.*, u.name, u.email, u.phone from pro_profiles p "
            "join users u on u.id = p.user_id where p.id = $1", pro_id)
        cust_snap = None
        if inv["customer_id"]:
            cust_snap = await con.fetchrow(
                "select * from customers where id = $1 and pro_id = $2",
                inv["customer_id"], pro_id)

        # Refused before the number is allocated. Issuing used to check only
        # that there were lines: a German pro with no UID, Steuernummer or
        # customer got RG-2026-0001, immutable from that moment, with no
        # recipient on it and nothing to repair it with but a Storno.
        service_start = service_date_start or inv["service_date_start"]
        service_end = service_date_end or inv["service_date_end"]
        if service_start and service_end and service_end < service_start:
            raise ValueError(
                "Das Ende des Leistungszeitraums liegt vor seinem Beginn. "
                "(The service period ends before it starts.)")
        missing = tax_rules.missing_for_issue(
            country=inv["invoice_country"],
            is_kleinunternehmer=bool(inv["is_kleinunternehmer"]),
            pro=dict(pro_snap) if pro_snap else None,
            customer=dict(cust_snap) if cust_snap else None,
            service_date_start=service_start,
            line_count=len(lines),
            gross=float(net + vat),
            reverse_charge=reverse_charge,
        )
        if missing:
            raise IncompleteInvoice(missing)
        refusal = await _site_refusal(con.fetchrow, inv)
        if refusal:
            raise ForeignSite(refusal)

        import json
        def _j(rec):
            return json.dumps({k: str(v) if v is not None else None
                               for k, v in dict(rec).items()}) if rec else None

        # 0 days is "sofort fällig", not a missing value.
        terms = next((v for v in (payment_terms_days, inv["payment_terms_days"])
                      if v is not None), 14)
        # The business's own calendar day. The database clock is UTC, so an
        # invoice issued in the first hour of 1 January was dated 31 December
        # and numbered in the old year's series (the number trigger takes its
        # year from issue_date).
        from services import local_time
        today = local_time.today(inv["invoice_country"])
        # The issue date is today; a closed period (migration 108) takes no
        # new invoice. The trigger would refuse it too; asking here first
        # keeps the answer a 409 with the period named.
        from repositories import books
        await books.refuse_if_locked(pro_id, today, "Die Rechnung", con)
        issued = await con.fetchrow(
            """
            update invoices set
              status = 'issued',
              issue_date = $18::date,
              -- No fallback to today: the Leistungsdatum is checked above and
              -- a guessed one decides the wrong VAT period.
              service_date_start = coalesce($3, service_date_start),
              service_date_end   = coalesce($4, service_date_end),
              due_date = $18::date + $5::int,
              payment_terms_days = $5::int,
              net_total = $6, vat_total = $7, gross_total = $8,
              labor_net = $9, material_net = $10,
              has_reverse_charge = $11,
              prior_payments_net = $12, prior_payments_gross = $13,
              pro_snapshot = $14::jsonb, customer_snapshot = $15::jsonb,
              travel_net = $16, prior_abschlaege = $17::jsonb
            where id = $1 and pro_id = $2
            returning *
            """,
            invoice_id, pro_id, service_date_start, service_date_end, terms,
            net, vat, net + vat, labor, material, reverse_charge,
            prior_net, prior_gross, _j(pro_snap), _j(cust_snap), travel,
            json.dumps(prior_list) if prior_list else None, today,
        )

        # GoBD: who issued what, when, for how much — in the same transaction,
        # so there is no issued invoice without its record.
        from services.invoice_archive import audit
        await audit(con, pro_id=pro_id, user_id=user_id, entity_id=invoice_id,
                    action="issued",
                    detail={"invoice_number": issued["invoice_number"],
                            "type": inv["type"], "gross_total": net + vat,
                            "net_total": net, "vat_total": vat})

        # A Nachtrag counts as billed only once it is on an issued invoice
        # that bills work — not when a draft is drawn up. Flipping it at draft
        # time meant an abandoned draft swallowed it, and it was never on the
        # final invoice at all. An Abschlag bills part of the contract, not
        # the extras, so it consumes none.
        if inv["type"] in ("standard", "schluss"):
            co_ids = [l["source_change_order_id"] for l in lines
                      if l["source_change_order_id"]]
            if co_ids:
                await con.execute(
                    "update change_orders set status = 'invoiced' "
                    "where id = any($1::uuid[]) and status = 'approved'", co_ids)

        # The job follows its invoice: a finished job whose standard or final
        # invoice is now issued has been billed, and leaves "Fertig – Rechnung
        # erstellen". Same transaction, so the two never disagree.
        from repositories import jobs as jobs_repo
        await jobs_repo.sync_billing_status(con, inv["job_id"])

    if issued and issued["customer_id"]:
        await customers_repo.refresh_rollups(str(issued["customer_id"]))
    if issued and issued["type"] == "abschlag" and issued["job_id"]:
        # The draft "Fertig melden" left behind is now the Schlussrechnung.
        from repositories import quotes as quotes_repo
        await quotes_repo.catch_up_draft(str(issued["job_id"]))
    return dict(issued)


async def storno(pro_id: str, invoice_id: str, reason: str, *,
                 user_id: Optional[str] = None) -> dict:
    """Issue a credit note mirroring the original with negative amounts.

    An issued invoice is never edited or deleted; it is cancelled by a
    documented Storno that nets it out. Both remain in the series.
    """
    async with pg.transaction() as con:
        orig = await con.fetchrow(
            "select * from invoices where id = $1 and pro_id = $2 for update",
            invoice_id, pro_id)
        if not orig:
            raise LookupError("Invoice not found")
        if orig["status"] == "draft":
            raise ValueError("A draft has no legal effect — delete it instead of stornoing.")
        if orig["type"] == "storno":
            raise ValueError("Cannot storno a Storno.")
        if orig["cancelled_by_storno_id"]:
            raise ValueError("This invoice has already been cancelled by a Storno.")
        if orig["type"] == "abschlag" and orig["job_id"]:
            # A live Schlussrechnung has already deducted this Abschlag. Cancel
            # the Abschlag alone and the customer is let off its amount twice:
            # once by the Storno, once by the deduction on the final invoice.
            deducted_by = await con.fetchval(
                """
                select invoice_number from invoices
                 where job_id = $1 and type = 'schluss' and status <> 'draft'
                   and cancelled_at is null and prior_payments_gross > 0
                 limit 1
                """, orig["job_id"])
            if deducted_by:
                raise ValueError(
                    f"Die Schlussrechnung {deducted_by} zieht diese Abschlagsrechnung "
                    "ab. Bitte zuerst die Schlussrechnung stornieren.")

        from services import local_time
        # The Storno is dated today, in an open period, even when the invoice
        # it cancels lies in a closed one: that is how a closed period is
        # corrected. Only a closed *current* period refuses it.
        from repositories import books
        await books.refuse_if_locked(pro_id, local_time.today(orig["invoice_country"]),
                                     "Die Stornorechnung", con)
        lines = await con.fetch(
            "select * from invoice_lines where invoice_id = $1 order by position", invoice_id)

        # A Schlussrechnung asked only for what was left after its Abschläge.
        # Its Storno mirrors it as issued: the positions negated *and* the
        # deductions reversed, so it credits exactly the amount that was asked
        # for. Crediting the full positions credited the Abschläge as well,
        # which the customer had already been billed for separately.
        prior_list = _json_list(orig.get("prior_abschlaege"))
        mirrored_prior = [{
            **a,
            "net": str(-_d(a.get("net"))), "vat": str(-_d(a.get("vat"))),
            "gross": str(-_d(a.get("gross"))),
            "rates": [{**r, "net": str(-_d(r.get("net"))), "vat": str(-_d(r.get("vat")))}
                      for r in (a.get("rates") or [])],
        } for a in prior_list]

        st = await con.fetchrow(
            """
            insert into invoices (pro_id, job_id, customer_id, type, status,
              issue_date, service_date_start, service_date_end,
              invoice_country, is_kleinunternehmer,
              net_total, vat_total, gross_total, labor_net, material_net, travel_net,
              has_reverse_charge, storno_of_id, storno_reason,
              pro_snapshot, customer_snapshot, payment_terms_days, note, discount_pct,
              prior_payments_net, prior_payments_gross, prior_abschlaege)
            values ($1,$2,$3,'storno','draft',$24::date,$4,$5,$6,$7,
                    $8,$9,$10,$11,$12,$19,$13,$14,$15,$16::jsonb,$17::jsonb,0,$18,$20,
                    $21,$22,$23::jsonb)
            returning *
            """,
            pro_id, orig["job_id"], orig["customer_id"],
            orig["service_date_start"], orig["service_date_end"],
            orig["invoice_country"], orig["is_kleinunternehmer"],
            -_d(orig["net_total"]), -_d(orig["vat_total"]), -_d(orig["gross_total"]),
            -_d(orig["labor_net"]), -_d(orig["material_net"]),
            orig["has_reverse_charge"], orig["id"], (reason or "").strip()[:500],
            orig["pro_snapshot"], orig["customer_snapshot"],
            f"Stornorechnung zu {orig['invoice_number']}", -_d(orig["travel_net"]),
            # The original's document discount, so the Storno's PDF breaks its
            # VAT down on the same discounted bases as the invoice it cancels.
            orig["discount_pct"] or 0,
            -_d(orig["prior_payments_net"]), -_d(orig["prior_payments_gross"]),
            json.dumps(mirrored_prior) if mirrored_prior else None,
            # Local date, for the same reason as issue(): it decides the
            # Storno's number year and VAT period.
            local_time.today(orig["invoice_country"]),
        )

        for l in lines:
            await con.execute(
                """
                insert into invoice_lines (invoice_id, position, kind, description,
                  qty, unit, unit_price, discount_pct, tax_treatment, vat_rate)
                values ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
                """,
                st["id"], l["position"], l["kind"], f"Storno: {l['description']}"[:300],
                l["qty"], l["unit"], -_d(l["unit_price"]), l["discount_pct"],
                l["tax_treatment"], l["vat_rate"],
            )

        # The Storno is built as a draft and issued once its lines are in,
        # because `invoice_lines_enforce_immutability` refuses an INSERT whose
        # parent is not a draft. Creating it as 'issued' — which is what this
        # did — meant the very next statement raised restrict_violation and
        # took the whole transaction with it, so no Storno was ever committed
        # and a wrong invoice could never be corrected. That is the one thing
        # GoBD and § 11 UStG absolutely require, and it had never worked.
        #
        # The number is allocated by the BEFORE trigger on this update, so the
        # Storno still lands in the same gap-free sequence.
        st = await con.fetchrow(
            "update invoices set status = 'issued' where id = $1 returning *",
            st["id"])

        # Permitted by the immutability trigger — these columns are in its
        # mutable set precisely so an invoice can be cancelled without editing.
        await con.execute(
            "update invoices set cancelled_by_storno_id = $2, cancelled_at = now(), "
            "status = 'cancelled', storno_reason = $3 where id = $1",
            invoice_id, st["id"], (reason or "").strip()[:500])

        from services.invoice_archive import audit
        await audit(con, pro_id=pro_id, user_id=user_id, entity_id=str(st["id"]),
                    action="storno_issued",
                    detail={"invoice_number": st["invoice_number"],
                            "cancels": orig["invoice_number"],
                            "gross_total": st["gross_total"], "reason": reason})
        await audit(con, pro_id=pro_id, user_id=user_id, entity_id=invoice_id,
                    action="cancelled",
                    detail={"invoice_number": orig["invoice_number"],
                            "storno_number": st["invoice_number"], "reason": reason})

        # The Nachträge it billed are unbilled again — the invoice and its
        # Storno net to zero, so leaving them `invoiced` would keep them off
        # the corrected invoice that follows.
        co_ids = [l["source_change_order_id"] for l in lines if l["source_change_order_id"]]
        if co_ids:
            await con.execute(
                "update change_orders set status = 'approved' "
                "where id = any($1::uuid[]) and status = 'invoiced'", co_ids)

        # A cancelled final invoice un-bills the job: it goes back to
        # "Fertig – Rechnung erstellen" so the corrected invoice can follow.
        from repositories import jobs as jobs_repo
        await jobs_repo.sync_billing_status(con, orig["job_id"])

    # Outside the transaction, like issue() and record_payment(). Without it
    # the customer's lifetime value keeps counting an invoice that has just
    # been cancelled — it is only ever recomputed on issue and on payment,
    # and a cancellation is neither.
    if st["customer_id"]:
        await customers_repo.refresh_rollups(str(st["customer_id"]))
    return dict(st)


async def delete_draft(pro_id: str, invoice_id: str) -> None:
    """Delete an invoice that was never issued.

    Only a draft: it has no number and no legal effect, and the database
    refuses to delete anything else anyway (invoices_enforce_immutability).
    Without this, every abandoned attempt stayed at the top of the list for
    good.

    Drafts drawn up before Nachträge were consumed at issue had already
    flipped theirs to `invoiced`. Those are handed back, unless an issued
    invoice really does carry them.
    """
    async with pg.transaction() as con:
        inv = await con.fetchrow(
            "select status from invoices where id = $1 and pro_id = $2 for update",
            invoice_id, pro_id)
        if not inv:
            raise LookupError("Invoice not found")
        if inv["status"] != "draft":
            raise PermissionError(
                "Eine ausgestellte Rechnung kann nicht gelöscht werden. "
                "Bitte stornieren.")
        await con.execute(
            """
            update change_orders c set status = 'approved'
             where c.status = 'invoiced'
               and c.id in (select source_change_order_id from invoice_lines
                             where invoice_id = $1 and source_change_order_id is not null)
               and not exists (
                 select 1 from invoice_lines l join invoices i on i.id = l.invoice_id
                  where l.source_change_order_id = c.id and i.id <> $1
                    and i.status <> 'draft' and i.cancelled_at is null)
            """, invoice_id)
        await con.execute("delete from invoices where id = $1", invoice_id)


def _json_list(v: Any) -> list:
    """jsonb arrives from asyncpg as text."""
    if isinstance(v, list):
        return v
    if isinstance(v, str) and v.strip():
        import json
        try:
            out = json.loads(v)
        except ValueError:
            return []
        return out if isinstance(out, list) else []
    return []


async def _add_35a_class(lines: list) -> None:
    """Mark the lines that are no § 35a work: the catalogue job has the class
    "none", or the line is labour done in the workshop.

    An invoice line does not hold its job; the quote line it came from does.
    Without this the invoice printed the § 35a hint for a gravestone, which
    the quote for the same work rightly left out. A line typed by hand has no
    job and stays as it is.
    """
    ids = sorted({str(l["source_quote_line_id"]) for l in lines or []
                  if l.get("source_quote_line_id")})
    if not ids:
        return
    from services import estimator
    rows = await pg.fetch(
        "select id, job_key, rate_key from quote_lines where id = any($1::uuid[])", ids)
    keys = {str(r["id"]): (r["job_key"], r.get("rate_key")) for r in rows}
    for l in lines:
        job, rate = keys.get(str(l.get("source_quote_line_id"))) or (None, None)
        if job and ((estimator.get_job(job) or {}).get("tax_35a_class") == "none"
                    or tax_rules.is_offsite(job, rate)):
            l["tax_35a_class"] = "none"


async def get(pro_id: str, invoice_id: str) -> Optional[dict]:
    inv = await pg.fetchrow(
        "select * from invoices where id = $1 and pro_id = $2", invoice_id, pro_id)
    # A draft shown is a draft as it would be issued: under the pro's current
    # tax status, so the editor's totals match what issue() will freeze.
    if inv and inv["status"] == "draft" and inv["type"] != "storno" \
            and await follow_profile(pro_id, invoice_id):
        inv = await pg.fetchrow(
            "select * from invoices where id = $1 and pro_id = $2", invoice_id, pro_id)
    if inv:
        # What a Schlussrechnung deducts. Frozen once issued; on a draft it is
        # what issue() would deduct today, so the editor can show the
        # Restbetrag before anything is final.
        if inv["type"] == "schluss":
            inv["prior_abschlaege"] = (
                await prior_abschlaege(pg, inv["job_id"]) if inv["status"] == "draft"
                else _json_list(inv.get("prior_abschlaege")))
        elif inv["type"] == "storno" and inv.get("prior_abschlaege"):
            # The reversed deductions of a stornoed Schlussrechnung.
            inv["prior_abschlaege"] = _json_list(inv.get("prior_abschlaege"))
        inv["lines"] = await pg.fetch(
            "select * from invoice_lines where invoice_id = $1 order by position", invoice_id)
        await _add_35a_class(inv["lines"])
        inv["payments"] = await pg.fetch(
            "select * from invoice_payments where invoice_id = $1 order by paid_on", invoice_id)
        inv["legal_notes"] = sorted({
            n for n in (tax_rules.legal_note(l["tax_treatment"], inv["invoice_country"])
                        for l in inv["lines"]) if n})
    return inv


# What the list may be ordered by. An allow-list because the column name is
# interpolated into the SQL — a caller-supplied ORDER BY is an injection.
SORTABLE = {
    "date": "i.issue_date",
    "invoice_number": "i.invoice_number",
    "amount": "i.gross_total",
    "customer": "c.name",
    "due_date": "i.due_date",
    # The names the screen's own <select> sends. Aliased rather than renamed
    # in the UI so a browser holding an older bundle keeps working.
    "invoice_date": "i.issue_date",
    "total_brutto": "i.gross_total",
}


async def list_for_pro(pro_id: str, *, status: Optional[str] = None,
                       payment_state: Optional[str] = None,
                       job_id: Optional[str] = None, customer_id: Optional[str] = None,
                       type: Optional[str] = None,
                       q: Optional[str] = None, year: Optional[int] = None,
                       month: Optional[int] = None, sort_by: str = "date",
                       order: str = "desc",
                       limit: int = 50, offset: int = 0) -> dict:
    """The invoice list, with the filters the screen actually offers.

    Search, year, month and sorting are here because the UI has always sent
    them and this function has always dropped them: the tab strip, the search
    box, the period picker and both sort selects were inert, and the list was
    whatever the first fifty rows happened to be.
    """
    # Before reading, so the list and its payment_state filter see today's
    # state rather than whatever the last payment left behind. A read of one
    # row is a count (the desk's tab badges ask for six at once); it skips
    # the UPDATE, because the list request of the same reload runs it.
    if limit > 1:
        await mark_overdue(pro_id)
    where = ["i.pro_id = $1"]
    args: list[Any] = [pro_id]
    # "Offen", "Teilbezahlt" and "Überfällig" ask who still owes money: the same
    # rows receivables() counts, so neither a credit note nor what it cancelled.
    # 'open' is all three together.
    if payment_state in ("open", "unpaid", "partial", "overdue"):
        where.append(f"i.id in (select id from invoices where pro_id = $1 and {RECEIVABLE_SQL})")
    if payment_state == "open":
        payment_state = None
    for col, val, cast in (("status", status, "::invoice_status"),
                           ("payment_state", payment_state, "::payment_state"),
                           ("type", type, "::invoice_type"),
                           ("job_id", job_id, ""), ("customer_id", customer_id, "")):
        if val:
            args.append(val)
            where.append(f"i.{col} = ${len(args)}{cast}")
    # A draft is created 'unpaid' but asks nobody for money: a payment
    # filter means issued documents, unless a status is asked for as well.
    if payment_state and not status:
        where.append("i.status <> 'draft'")
    if q and q.strip():
        args.append(f"%{q.strip()}%")
        i = len(args)
        where.append(f"(i.invoice_number ilike ${i} or c.name ilike ${i} "
                     f"or j.title ilike ${i})")
    if year:
        args.append(year)
        where.append(f"extract(year from i.issue_date) = ${len(args)}")
    if month:
        args.append(month)
        where.append(f"extract(month from i.issue_date) = ${len(args)}")

    clause = " and ".join(where)
    joins = ("left join customers c on c.id = i.customer_id and c.pro_id = i.pro_id "
             "left join jobs j on j.id = i.job_id and j.pro_id = i.pro_id")
    total = await pg.fetchval(
        f"select count(*) from invoices i {joins} where {clause}", *args)

    col = SORTABLE.get(sort_by, SORTABLE["date"])
    direction = "asc" if str(order).lower() == "asc" else "desc"

    # Drafts first, on the date sort.
    #
    # A draft has no issue_date — it gets one when it is issued — so
    # `order by issue_date desc nulls last` put every unfinished invoice
    # behind every finished one. With twenty rows to a page that meant a
    # pro's drafts fell off the end of the list, and the more they invoiced
    # the deeper their unbilled work was buried. Exactly backwards: an
    # unfinished invoice is the one row on this screen that still needs
    # something done to it.
    #
    # Only for the date sort. Ordering a null date is arbitrary anyway, so
    # there is nothing to override. Someone who deliberately sorts by amount
    # or by customer gets what they asked for, drafts in their proper place.
    draft_first = ""
    if col == "i.issue_date":
        draft_first = "(i.status = 'draft') desc, "
    order_sql = f"{draft_first}{col} {direction} nulls last, i.created_at desc"
    # The page is cut first and only its rows get the reminder and draft
    # total laterals (W3 performance). With the laterals in the same query
    # the planner costed them for every invoice of the business and started
    # a parallel worker to sort a few thousand rows: ~10 of the ~11 ms for a
    # business with 3 000 invoices was that worker's start.
    outer_order = order_sql.replace("c.name", "p.customer_name").replace("i.", "p.")
    args.extend([limit, offset])
    rows = await pg.fetch(
        f"""
        select p.*,
               r.level as last_reminder_level, r.sent_on as last_reminder_on,
               r.n as reminder_count,
               -- What a draft comes to so far. Its header totals stay 0.00
               -- until issue() computes them, so the list showed every draft
               -- at € 0,00 and a price typed wrong (1200,50 read as 120050)
               -- was invisible until the invoice had a number. Separate
               -- fields, so nothing that sums gross_total starts counting
               -- drafts. Discounted per line, as issue() does.
               dl.net as draft_net, dl.gross as draft_gross
          from (
            select i.*, c.name as customer_name, j.job_number, j.title as job_title,
                   -- For "teilen": the customer's portal link and the number to
                   -- send it to, read with the customer's own country.
                   j.share_token, c.phone as customer_phone, c.country as customer_country
              from invoices i {joins}
             where {clause}
             order by {order_sql}
             limit ${len(args)-1} offset ${len(args)}
          ) p
          left join lateral (
            select level, sent_on, count(*) over () as n from invoice_reminders
             where invoice_id = p.id order by sent_on desc, created_at desc limit 1
          ) r on true
          left join lateral (
            select coalesce(sum(round(l.net_amount * (1 - coalesce(p.discount_pct, 0) / 100), 2)), 0) as net,
                   coalesce(sum(round(l.net_amount * (1 - coalesce(p.discount_pct, 0) / 100), 2)
                              + round(l.vat_amount * (1 - coalesce(p.discount_pct, 0) / 100), 2)), 0) as gross
              from invoice_lines l
             where l.invoice_id = p.id and p.status = 'draft'
          ) dl on true
         order by {outer_order}
        """, *args)
    return {"invoices": rows, "total": total}


async def record_payment(pro_id: str, invoice_id: str, data: dict, *,
                         user_id: Optional[str] = None) -> dict:
    """Record money received against an issued invoice.

    Every payment row counts as income in the EÜR and moves the invoice's
    payment state, so what is accepted here is what the books will say. It
    took anything: a negative amount, ten times the invoice, a payment on an
    invoice already cancelled, or on the Storno credit note itself — and each
    of those was then booked as revenue.

    Locked for update so two payments racing for the last open euro cannot
    both pass the outstanding check.
    """
    from datetime import date, timedelta

    amount = _d(data.get("amount"))
    if amount <= 0:
        raise ValueError("Der Betrag muss größer als 0 sein.")
    paid_on = data.get("paid_on")
    # A day of slack: the server runs on UTC and the pro may be an hour
    # ahead of it just after midnight.
    if paid_on and paid_on > date.today() + timedelta(days=1):
        raise ValueError("Das Zahlungsdatum liegt in der Zukunft.")

    async with pg.transaction() as con:
        inv = await con.fetchrow(
            "select id, status, type, cancelled_at, outstanding, customer_id, job_id, "
            "invoice_country from invoices where id = $1 and pro_id = $2 for update",
            invoice_id, pro_id)
        if not inv:
            raise LookupError("Invoice not found")
        if inv["status"] == "draft":
            raise ValueError(
                "Die Rechnung ist noch ein Entwurf. Bitte zuerst ausstellen, "
                "dann die Zahlung erfassen.")
        # Dated by the business's own day when no date is given (the
        # column's default is the database's UTC day), and refused in a
        # closed period (migration 108).
        from repositories import books
        from services import local_time
        day = paid_on or local_time.today(inv["invoice_country"])
        await books.refuse_if_locked(pro_id, day, "Die Zahlung", con)
        if inv["type"] == "storno":
            raise ValueError(
                "Eine Stornorechnung ist eine Gutschrift — darauf wird keine "
                "Zahlung erfasst.")
        if inv["cancelled_at"] or inv["status"] == "cancelled":
            raise ValueError(
                "Diese Rechnung ist storniert. Zahlungen bitte auf der "
                "korrigierten Rechnung erfassen.")
        outstanding = _d(inv["outstanding"])
        if amount > outstanding:
            raise ValueError(
                f"Der Betrag ist höher als der offene Betrag "
                f"({_eur_de(outstanding)} €).")

        allowed = {"amount", "method", "paid_on", "reference", "note", "beleg_ref", "psp_session_id"}
        payload = {k: v for k, v in data.items() if k in allowed and v is not None}
        payload["amount"] = amount
        payload["invoice_id"] = invoice_id
        payload["paid_on"] = day
        sql, args = pg.build_insert("invoice_payments", payload)
        pay = dict(await con.fetchrow(sql, *args))
        from services.invoice_archive import audit
        await audit(con, pro_id=pro_id, user_id=user_id, entity_id=invoice_id,
                    action="payment_recorded",
                    detail={"payment_id": pay.get("id"), "amount": amount,
                            "method": pay.get("method"), "paid_on": pay.get("paid_on")})
        # Paid in full and nothing else open on the job: it is closed. The
        # payment trigger has already rolled payment_state up in this
        # transaction, so the job reads the state the payment produced.
        from repositories import jobs as jobs_repo
        await jobs_repo.sync_billing_status(con, inv["job_id"])

    if inv["customer_id"]:
        await customers_repo.refresh_rollups(str(inv["customer_id"]))
    return pay


async def record_refund(pro_id: str, invoice_id: str, data: dict, *,
                        user_id: Optional[str] = None) -> dict:
    """Book money paid back to the customer on a cancelled invoice.

    A Storno cancels the invoice and its VAT, but whatever the customer had
    paid on it stayed booked as income with nothing to undo it: the EÜR kept
    the money while the USt-VA dropped the tax. The repayment is a negative
    payment row on the cancelled invoice, dated the day the money left, so
    the cash-basis EÜR takes it off in that year, netted at the invoice's own
    rate — exactly what was counted when it came in.

    Where the money was not paid back but kept against the corrected invoice,
    the same step books it: refunded here and received there, on one date.

    Only on a cancelled invoice and only up to what is still held on it.
    """
    from datetime import date, timedelta

    amount = _d(data.get("amount"))
    if amount <= 0:
        raise ValueError("Der Betrag muss größer als 0 sein.")
    paid_on = data.get("paid_on")
    if paid_on and paid_on > date.today() + timedelta(days=1):
        raise ValueError("Das Datum der Rückzahlung liegt in der Zukunft.")

    async with pg.transaction() as con:
        inv = await con.fetchrow(
            "select id, status, type, cancelled_at, paid_total, customer_id, invoice_number, "
            "invoice_country from invoices where id = $1 and pro_id = $2 for update",
            invoice_id, pro_id)
        if not inv:
            raise LookupError("Invoice not found")
        if inv["type"] == "storno":
            raise ValueError(
                "Die Rückzahlung wird auf der stornierten Rechnung erfasst, "
                "nicht auf der Stornorechnung.")
        if not inv["cancelled_at"]:
            raise ValueError(
                "Eine Rückzahlung wird nur auf einer stornierten Rechnung erfasst.")
        held = _d(inv["paid_total"])
        if held <= 0:
            raise ValueError("Auf dieser Rechnung ist kein Guthaben des Kunden offen.")
        if amount > held:
            raise ValueError(
                f"Der Betrag ist höher als das Guthaben des Kunden ({_eur_de(held)} €).")

        from repositories import books
        from services import local_time
        day = paid_on or local_time.today(inv["invoice_country"])
        await books.refuse_if_locked(pro_id, day, "Die Rückzahlung", con)
        payload = {
            "invoice_id": invoice_id,
            "amount": -amount,
            "method": data.get("method") or "transfer",
            "note": (data.get("note") or "").strip()[:500] or "Rückzahlung",
            "paid_on": day,
        }
        if data.get("reference"):
            payload["reference"] = data["reference"]
        sql, args = pg.build_insert("invoice_payments", payload)
        pay = dict(await con.fetchrow(sql, *args))
        from services.invoice_archive import audit
        await audit(con, pro_id=pro_id, user_id=user_id, entity_id=invoice_id,
                    action="refund_recorded",
                    detail={"payment_id": pay.get("id"), "amount": -amount,
                            "invoice_number": inv["invoice_number"],
                            "method": pay.get("method"), "paid_on": pay.get("paid_on")})

    if inv["customer_id"]:
        await customers_repo.refresh_rollups(str(inv["customer_id"]))
    return pay


def _eur_de(v: Decimal) -> str:
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


async def delete_payment(pro_id: str, invoice_id: str, payment_id: str, *,
                         user_id: Optional[str] = None) -> bool:
    from repositories import books
    from services.invoice_archive import audit
    async with pg.transaction() as con:
        cur = await con.fetchrow(
            """
            select p.paid_on, p.amount from invoice_payments p
              join invoices i on i.id = p.invoice_id
             where p.id = $1 and p.invoice_id = $2 and i.pro_id = $3
            """, payment_id, invoice_id, pro_id)
        if not cur:
            return False
        # A payment of a closed period stays; a wrong one is corrected by a
        # booking in an open period (a refund, or a payment on the
        # corrected invoice).
        await books.refuse_if_locked(
            pro_id, cur["paid_on"],
            "Die Rückzahlung" if cur["amount"] < 0 else "Die Zahlung", con)
        row = await con.fetchrow(
            """
            delete from invoice_payments p
             using invoices i
             where p.id = $1 and p.invoice_id = $2 and i.id = p.invoice_id and i.pro_id = $3
            returning p.id, p.amount, p.method::text as method, p.paid_on,
                      i.job_id
            """,
            payment_id, invoice_id, pro_id)
        if row:
            # A removed payment can reopen a closed job: money is owed again.
            from repositories import jobs as jobs_repo
            await jobs_repo.sync_billing_status(con, row["job_id"])
            # A removed payment changes the books as much as a recorded one.
            await audit(con, pro_id=pro_id, user_id=user_id, entity_id=invoice_id,
                        action="payment_deleted",
                        detail={"payment_id": row["id"], "amount": row["amount"],
                                "method": row["method"], "paid_on": row["paid_on"]})
    return row is not None


async def overdue_for_pro(pro_id: str) -> list[dict]:
    """Who owes money, and how late.

    Needs no PSP: a reminder carrying the existing EPC-QR PDF is already
    actionable, and the pro can send it themselves.

    `type <> 'storno'` because a credit note is unpaid and past its due date
    by construction — it is money the pro owes, not money owed to them — and
    putting it in a dunning list means chasing your own customer for a refund
    you issued.
    """
    from services import local_time
    await mark_overdue(pro_id)
    today = local_time.today()
    # The last reminder the platform mailed (W2-DOCS, migration 101), for
    # "Gesendet am … an …" on the dunning list. Absent before 101.
    mailed = bool(await pg.fetchval("select to_regclass('document_deliveries') is not null"))
    mail_cols = ("m.created_at as last_mail_at, m.recipient as last_mail_to, "
                 "m.status as last_mail_status, m.reminder_level as last_mail_level, "
                 "m.event_at as last_mail_event_at, m.sent_by_name as last_mail_by,"
                 if mailed else "")
    # A row still 'sending' after the in-flight window reads 'unclear', as
    # in the document's own log.
    from services.document_mail import STATUS_SQL as status_sql
    mail_join = ("""
          left join lateral (
            select d.created_at, d.recipient, d.reminder_level, d.event_at,
                   u.name as sent_by_name, """ + status_sql + """ as status
              from document_deliveries d
              left join users u on u.id = d.sent_by
             where d.invoice_id = i.id and d.pro_id = i.pro_id and d.doc_type = 'reminder'
             order by d.created_at desc limit 1
          ) m on true""" if mailed else "")
    rows = await pg.fetch(
        """
        select """ + mail_cols + """ i.id, i.invoice_number, i.type::text as type,
               i.payment_state::text as payment_state,
               i.issue_date, i.due_date, i.gross_total, i.paid_total,
               i.outstanding,
               c.name as customer_name, c.email as customer_email,
               c.phone as customer_phone,
               -- The customer's page shows the account and a GiroCode for
               -- what is open, also for an invoice issued before the pro
               -- entered an IBAN; the reminder links to it.
               j.share_token,
               $2::date - i.due_date as days_overdue,
               r.id::text as last_reminder_id,
               r.level as last_reminder_level, r.sent_on as last_reminder_on,
               r.n as reminder_count,
               top.rank as top_reminder_rank
          from invoices i
          left join customers c on c.id = i.customer_id and c.pro_id = i.pro_id
          left join jobs j on j.id = i.job_id and j.pro_id = i.pro_id
                          and j.deleted_at is null
          left join lateral (
            select id, level, sent_on, count(*) over () as n from invoice_reminders
             where invoice_id = i.id order by sent_on desc, created_at desc limit 1
          ) r on true
          left join lateral (
            select max(array_position(array['reminder','first','second'], level)) as rank
              from invoice_reminders where invoice_id = i.id
          ) top on true""" + mail_join + """
         where i.pro_id = $1
           and i.status <> 'draft' and i.cancelled_at is null
           and i.type <> 'storno'
           and i.payment_state in ('unpaid','partial','overdue')
           and i.due_date < $2::date
           and i.outstanding > 0
         order by i.due_date
        """, pro_id, today)
    for row in rows:
        row.update(reminder_ladder(row.pop("top_reminder_rank"),
                                   row.get("last_reminder_on"), today))
        row["last_reminder_undoable"] = row.get("last_reminder_on") == today
    return rows


# ── Overdue and reminders ─────────────────────────────────────────────
REMINDER_LEVELS = ("reminder", "first", "second")
REMINDER_LABELS = {"reminder": "Zahlungserinnerung", "first": "1. Mahnung",
                   "second": "2. Mahnung"}
# Days between one level and the next. Every reminder text asks for payment
# "innerhalb der nächsten 7 Tage", so the next, harsher level waits until
# that deadline has passed. Not a legal period, the pro's own stated term.
REMINDER_GAP_DAYS = 7


def reminder_ladder(top_rank: Optional[int], last_on: Optional[date],
                    today: date) -> dict:
    """The next reminder level for an invoice, from what was recorded.

    Never from the days overdue: an invoice 40 days late that nobody has
    chased yet gets the friendly Zahlungserinnerung first, because the
    2. Mahnung says "wurde bereits angemahnt", which would be untrue. One
    level at a time, and the next only once the previous text's 7-day
    deadline is over. `top_rank` is the 1-based rank of the highest level
    recorded (None when nothing was), `last_on` the date of the latest.

    Returns next_reminder_level, the level the pro may send now
    (reminder_level_now: the next one, or the one already sent while the
    wait runs, so copying again repeats the same text), and
    next_reminder_from: the date the next level opens, or None when it is
    open now.
    """
    top = (top_rank or 0) - 1            # -1 when nothing was sent
    nxt = min(top + 1, len(REMINDER_LEVELS) - 1)
    opens = None
    if nxt > top >= 0 and last_on is not None:
        opens = last_on + timedelta(days=REMINDER_GAP_DAYS)
        if opens <= today:
            opens = None
    now = nxt if opens is None else top
    return {"next_reminder_level": REMINDER_LEVELS[nxt],
            "reminder_level_now": REMINDER_LEVELS[now],
            "next_reminder_from": opens}


async def mark_overdue(pro_id: Optional[str] = None) -> int:
    """Turn unpaid invoices past their due date into 'overdue'.

    payment_state was only ever recomputed when a payment row changed, so an
    invoice nobody paid on stayed 'unpaid' for good and the list never said
    it was late. Run on every list read (for one pro) and by the daily job
    (for everyone). Part-paid invoices stay 'partial': the enum cannot say
    both, and the overdue list already includes them by due date.

    The business's own date, not the server's: just after midnight the UTC
    date is still yesterday in Vienna and Berlin.
    """
    from services import local_time
    args: list[Any] = [local_time.today()]
    scope = ""
    if pro_id:
        args.append(pro_id)
        scope = "and pro_id = $2"
    n = await pg.fetchval(
        f"""
        with u as (
          update invoices set payment_state = 'overdue'
           where status not in ('draft', 'cancelled') and cancelled_at is null
             and type <> 'storno' and payment_state = 'unpaid'
             and due_date is not null and due_date < $1 and outstanding > 0 {scope}
          returning 1)
        select count(*) from u
        """, *args)
    return int(n or 0)


async def list_reminders(pro_id: str, invoice_id: str) -> list[dict]:
    return await pg.fetch(
        "select id::text, level, channel, sent_on, note, created_at from invoice_reminders "
        "where invoice_id = $1 and pro_id = $2 order by sent_on, created_at",
        invoice_id, pro_id)


async def record_reminder(pro_id: str, invoice_id: str, *, level: str,
                          channel: str = "other", note: Optional[str] = None) -> list[dict]:
    """Remember that a reminder went out. Called only when the pro says it
    was sent ("Als gesendet markieren"), never on copy, and after a reminder
    the platform mailed (services/document_mail, channel 'email'). The same
    level twice on one day is one reminder (unique index)."""
    today = await check_reminder(pro_id, invoice_id, level)
    await pg.execute(
        """
        insert into invoice_reminders (invoice_id, pro_id, level, channel, sent_on, note)
        values ($1, $2, $3, $4, $5, $6)
        on conflict do nothing
        """, invoice_id, pro_id, level, channel, today, (note or None))
    return await list_reminders(pro_id, invoice_id)


async def reminder_level_now(pro_id: str, invoice_id: str) -> str:
    """The level the pro may send now for this invoice (reminder_ladder's
    reminder_level_now), from what was recorded."""
    from services import local_time
    country = await pg.fetchval(
        "select invoice_country from invoices where id = $1 and pro_id = $2", invoice_id, pro_id)
    seen = await pg.fetchrow(
        """
        select max(array_position(array['reminder','first','second'], level)) as rank,
               max(sent_on) as last_on
          from invoice_reminders where invoice_id = $1 and pro_id = $2
        """, invoice_id, pro_id)
    return reminder_ladder(seen["rank"], seen["last_on"],
                           local_time.today(country))["reminder_level_now"]


async def check_reminder(pro_id: str, invoice_id: str, level: str):
    """Raise LookupError (not this business's invoice) or ValueError (with
    the German reason) unless a reminder of `level` may go out today.
    Returns the business's today."""
    from services import local_time
    if level not in REMINDER_LEVELS:
        raise ValueError("Unbekannte Mahnstufe.")
    inv = await pg.fetchrow(
        "select status, type, cancelled_at, outstanding, invoice_country from invoices "
        "where id = $1 and pro_id = $2", invoice_id, pro_id)
    if not inv:
        raise LookupError("Invoice not found")
    if inv["status"] == "draft" or inv["type"] == "storno" or inv["cancelled_at"]:
        raise ValueError("Für diese Rechnung kann keine Zahlungserinnerung erfasst werden.")
    if _d(inv["outstanding"]) <= 0:
        raise ValueError("Diese Rechnung ist bereits bezahlt.")
    today = local_time.today(inv["invoice_country"])
    # The ladder, enforced here as well as on the screen: no level skipped
    # (a "2. Mahnung" claims an earlier one went out), and no escalation
    # before the last text's deadline has run. The same level again, a
    # resend, is fine.
    seen = await pg.fetchrow(
        """
        select max(array_position(array['reminder','first','second'], level)) as rank,
               max(sent_on) as last_on
          from invoice_reminders where invoice_id = $1 and pro_id = $2
        """, invoice_id, pro_id)
    top = (seen["rank"] or 0) - 1
    want = REMINDER_LEVELS.index(level)
    if want > top + 1:
        raise ValueError(
            f"Bitte zuerst die {REMINDER_LABELS[REMINDER_LEVELS[top + 1]]} versenden: "
            "die Mahnstufen folgen aufeinander.")
    if want == top + 1:
        opens = reminder_ladder(seen["rank"], seen["last_on"], today)["next_reminder_from"]
        if opens is not None:
            raise ValueError(
                f"Die {REMINDER_LABELS[level]} ist frühestens am "
                f"{opens.strftime('%d.%m.%Y')} möglich: die Frist aus der letzten "
                "Erinnerung läuft noch.")
    return today


async def delete_reminder(pro_id: str, invoice_id: str, reminder_id: str) -> list[dict]:
    """Take back a reminder marked as sent by mistake. Only one recorded
    today: an older entry is history the customer may already have."""
    from services import local_time
    country = await pg.fetchval(
        "select invoice_country from invoices where id = $1 and pro_id = $2",
        invoice_id, pro_id)
    if country is None:
        raise LookupError("Invoice not found")
    n = await pg.fetchval(
        """
        with d as (
          delete from invoice_reminders
           where id = $1 and invoice_id = $2 and pro_id = $3 and sent_on = $4
          returning 1)
        select count(*) from d
        """, reminder_id, invoice_id, pro_id, local_time.today(country))
    if not n:
        raise LookupError("Reminder not found")
    return await list_reminders(pro_id, invoice_id)
