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

from decimal import Decimal, ROUND_HALF_UP

# Money is rounded per line and then summed, which is the convention every
# other total in this system follows — the quote trigger, the invoice_lines
# generated columns, the PDF's per-rate table and the USt-VA grouping all
# agree on it.
CENT = Decimal("0.01")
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


async def _assert_owned(pro_id: str, *, customer_id: Optional[str] = None,
                        job_id: Optional[str] = None) -> None:
    """Refuse ids belonging to another business.

    Raises LookupError, which every caller already maps to a 404 — the same
    answer a nonexistent id gets, so probing cannot distinguish "not yours"
    from "not there".
    """
    await ownership.require(pro_id, customer_id=customer_id, job_id=job_id)


async def _tax_context(pro_id: str, customer_id: Optional[str],
                       *, is_bauleistung: bool = False) -> tax_rules.TaxContext:
    pro = await pg.fetchrow(
        "select invoice_country, is_kleinunternehmer from pro_profiles where id = $1", pro_id)
    cust = None
    if customer_id:
        cust = await pg.fetchrow(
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
               "discount_pct"}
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
        if treatment in tax_rules.ZERO_RATED or "vat_rate" not in line:
            line["vat_rate"] = tax_rules.vat_rate(treatment, ctx.supplier_country)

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


async def readiness(pro_id: str, invoice_id: str) -> dict:
    """What issue() would refuse over, asked before pressing the button.

    Same rule (tax_rules.missing_for_issue), so the screen and the server
    cannot disagree about whether a draft is complete.
    """
    inv = await pg.fetchrow(
        "select * from invoices where id = $1 and pro_id = $2", invoice_id, pro_id)
    if not inv:
        raise LookupError("Invoice not found")
    lines = await pg.fetch(
        "select net_amount, vat_amount, tax_treatment from invoice_lines "
        "where invoice_id = $1", invoice_id)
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
    return {
        "ready": not missing and not blocked and inv["status"] == "draft",
        "missing": [{"code": c, "de": tax_rules.MISSING_LABELS[c][0],
                     "en": tax_rules.MISSING_LABELS[c][1]} for c in missing],
        # Not a missing field but a refusal: the work site is abroad.
        "blocked": blocked,
        "site_country": await _site_country(inv) if blocked else None,
    }


async def issue(pro_id: str, invoice_id: str, *,
                service_date_start=None, service_date_end=None,
                payment_terms_days: Optional[int] = None) -> dict:
    """Freeze and issue. One transaction, so the number is consumed only if
    the whole operation succeeds."""
    async with pg.transaction() as con:
        inv = await con.fetchrow(
            "select * from invoices where id = $1 and pro_id = $2 for update",
            invoice_id, pro_id)
        if not inv:
            raise LookupError("Invoice not found")
        if inv["status"] != "draft":
            raise PermissionError(f"Invoice {inv['invoice_number']} is already issued.")

        lines = await con.fetch(
            "select * from invoice_lines where invoice_id = $1 order by position", invoice_id)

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
        prior_net = prior_gross = Decimal(0)
        if inv["type"] == "schluss" and inv["job_id"]:
            prior = await con.fetchrow(
                """
                select coalesce(sum(net_total), 0) n, coalesce(sum(gross_total), 0) g
                  from invoices
                 where job_id = $1 and type = 'abschlag'
                   and status <> 'draft' and cancelled_at is null
                """,
                inv["job_id"])
            prior_net, prior_gross = _d(prior["n"]), _d(prior["g"])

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

        terms = payment_terms_days or inv["payment_terms_days"] or 14
        issued = await con.fetchrow(
            """
            update invoices set
              status = 'issued',
              issue_date = current_date,
              -- No fallback to today: the Leistungsdatum is checked above and
              -- a guessed one decides the wrong VAT period.
              service_date_start = coalesce($3, service_date_start),
              service_date_end   = coalesce($4, service_date_end),
              due_date = current_date + $5::int,
              payment_terms_days = $5::int,
              net_total = $6, vat_total = $7, gross_total = $8,
              labor_net = $9, material_net = $10,
              has_reverse_charge = $11,
              prior_payments_net = $12, prior_payments_gross = $13,
              pro_snapshot = $14::jsonb, customer_snapshot = $15::jsonb,
              travel_net = $16
            where id = $1 and pro_id = $2
            returning *
            """,
            invoice_id, pro_id, service_date_start, service_date_end, terms,
            net, vat, net + vat, labor, material, reverse_charge,
            prior_net, prior_gross, _j(pro_snap), _j(cust_snap), travel,
        )

    if issued and issued["customer_id"]:
        await customers_repo.refresh_rollups(str(issued["customer_id"]))
    return dict(issued)


async def storno(pro_id: str, invoice_id: str, reason: str) -> dict:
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

        lines = await con.fetch(
            "select * from invoice_lines where invoice_id = $1 order by position", invoice_id)

        st = await con.fetchrow(
            """
            insert into invoices (pro_id, job_id, customer_id, type, status,
              issue_date, service_date_start, service_date_end,
              invoice_country, is_kleinunternehmer,
              net_total, vat_total, gross_total, labor_net, material_net, travel_net,
              has_reverse_charge, storno_of_id, storno_reason,
              pro_snapshot, customer_snapshot, payment_terms_days, note, discount_pct)
            values ($1,$2,$3,'storno','draft',current_date,$4,$5,$6,$7,
                    $8,$9,$10,$11,$12,$19,$13,$14,$15,$16::jsonb,$17::jsonb,0,$18,$20)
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

    # Outside the transaction, like issue() and record_payment(). Without it
    # the customer's lifetime value keeps counting an invoice that has just
    # been cancelled — it is only ever recomputed on issue and on payment,
    # and a cancellation is neither.
    if st["customer_id"]:
        await customers_repo.refresh_rollups(str(st["customer_id"]))
    return dict(st)


async def get(pro_id: str, invoice_id: str) -> Optional[dict]:
    inv = await pg.fetchrow(
        "select * from invoices where id = $1 and pro_id = $2", invoice_id, pro_id)
    if inv:
        inv["lines"] = await pg.fetch(
            "select * from invoice_lines where invoice_id = $1 order by position", invoice_id)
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
    where = ["i.pro_id = $1"]
    args: list[Any] = [pro_id]
    for col, val, cast in (("status", status, "::invoice_status"),
                           ("payment_state", payment_state, "::payment_state"),
                           ("type", type, "::invoice_type"),
                           ("job_id", job_id, ""), ("customer_id", customer_id, "")):
        if val:
            args.append(val)
            where.append(f"i.{col} = ${len(args)}{cast}")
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
    args.extend([limit, offset])
    rows = await pg.fetch(
        f"""
        select i.*, c.name as customer_name, j.job_number, j.title as job_title
          from invoices i {joins}
         where {clause}
         order by {draft_first}{col} {direction} nulls last, i.created_at desc
         limit ${len(args)-1} offset ${len(args)}
        """, *args)
    return {"invoices": rows, "total": total}


async def record_payment(pro_id: str, invoice_id: str, data: dict) -> dict:
    inv = await pg.fetchrow(
        "select id, status from invoices where id = $1 and pro_id = $2", invoice_id, pro_id)
    if not inv:
        raise LookupError("Invoice not found")
    if inv["status"] == "draft":
        raise ValueError("Issue the invoice before recording a payment against it.")

    allowed = {"amount", "method", "paid_on", "reference", "note", "beleg_ref", "psp_session_id"}
    payload = {k: v for k, v in data.items() if k in allowed and v is not None}
    payload["invoice_id"] = invoice_id
    sql, args = pg.build_insert("invoice_payments", payload)
    pay = await pg.fetchrow(sql, *args)

    row = await pg.fetchrow("select customer_id from invoices where id = $1", invoice_id)
    if row and row["customer_id"]:
        await customers_repo.refresh_rollups(str(row["customer_id"]))
    return pay


async def delete_payment(pro_id: str, invoice_id: str, payment_id: str) -> bool:
    row = await pg.fetchrow(
        """
        delete from invoice_payments p
         using invoices i
         where p.id = $1 and p.invoice_id = $2 and i.id = p.invoice_id and i.pro_id = $3
        returning p.id
        """,
        payment_id, invoice_id, pro_id)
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
    return await pg.fetch(
        """
        select i.id, i.invoice_number, i.type::text as type,
               i.payment_state::text as payment_state,
               i.issue_date, i.due_date, i.gross_total, i.paid_total,
               i.outstanding,
               c.name as customer_name, c.email as customer_email,
               c.phone as customer_phone,
               current_date - i.due_date as days_overdue
          from invoices i
          left join customers c on c.id = i.customer_id and c.pro_id = i.pro_id
         where i.pro_id = $1
           and i.status <> 'draft' and i.cancelled_at is null
           and i.type <> 'storno'
           and i.payment_state in ('unpaid','partial','overdue')
           and i.due_date < current_date
           and i.outstanding > 0
         order by i.due_date
        """, pro_id)
