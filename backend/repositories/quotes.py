"""Quotes.

The wedge. The marketplace had a *bid* — one price, a message, no line items,
no document — so its "quote → invoice pre-fill" could only collapse an entire
quote into a single invoice line. The doc is blunt that this link is the
product: if the tradesperson retypes the invoice, you have shipped three
disconnected tools.

Here a quote is a line-itemed document that an invoice inherits position by
position, carrying `kind` (for the §35a split) and `tax_treatment` with it,
and recording `source_quote_line_id` so the trail back is never lost.

Tiering is sibling rows sharing `group_id`. Revisions create a new `version`
and supersede the old one rather than mutating it.
"""
from __future__ import annotations

import logging
from datetime import date
from typing import Any, Optional

from db import pg
from repositories import customers as customers_repo
from repositories import rates as rates_repo
from services import tax_rules

logger = logging.getLogger(__name__)

LINE_FIELDS = {
    "position", "kind", "description", "detail", "qty", "unit", "unit_price",
    "waste_factor", "discount_pct", "tax_treatment", "vat_rate",
    "is_optional", "is_selected",
    # The join back to pro_rates. The estimator has always produced one per
    # position and this set silently dropped it, which cut the link at exactly
    # the point it became worth something — the accepted quote.
    "rate_key",
}
QUOTE_FIELDS = {
    "title", "intro", "assumptions", "valid_until", "discount_pct",
    "template_id", "ai_sources", "ai_confidence",
}
TIERS = ("basic", "standard", "premium")


async def _tax_context(pro_id: str, customer_id: Optional[str]) -> tax_rules.TaxContext:
    pro = await pg.fetchrow(
        "select invoice_country, is_kleinunternehmer from pro_profiles where id = $1", pro_id)
    cust = None
    if customer_id:
        cust = await pg.fetchrow(
            "select country, type, vat_id_validated_at, is_bauleister "
            "from customers where id = $1", customer_id)
    return tax_rules.TaxContext(
        supplier_country=(pro or {}).get("invoice_country") or "AT",
        customer_country=(cust or {}).get("country") or (pro or {}).get("invoice_country") or "AT",
        customer_is_business=((cust or {}).get("type") == "business"),
        customer_has_valid_vat_id=bool((cust or {}).get("vat_id_validated_at")),
        customer_is_bauleister=bool((cust or {}).get("is_bauleister")),
        supplier_is_kleinunternehmer=bool((pro or {}).get("is_kleinunternehmer")),
    )


async def _insert_lines(con, quote_id: str, lines: list[dict],
                        ctx: tax_rules.TaxContext) -> None:
    for i, raw in enumerate(lines, start=1):
        line = {k: v for k, v in raw.items() if k in LINE_FIELDS}
        line.setdefault("position", i)
        line.setdefault("kind", "labor")
        treatment = tax_rules.resolve_treatment(ctx, requested=line.get("tax_treatment"))
        line["tax_treatment"] = treatment
        if treatment in tax_rules.ZERO_RATED or "vat_rate" not in line:
            line["vat_rate"] = tax_rules.vat_rate(treatment, ctx.supplier_country)
        line["quote_id"] = quote_id
        cols = list(line)
        await con.execute(
            f"insert into quote_lines ({', '.join(cols)}) "
            f"values ({pg.placeholders(len(cols))})", *line.values())


async def create(pro_id: str, job_id: str, *, lines: Optional[list[dict]] = None,
                 tier: str = "standard", group_id: Optional[str] = None,
                 **fields) -> dict:
    job = await pg.fetchrow(
        "select id, customer_id from jobs where id = $1 and pro_id = $2 and deleted_at is null",
        job_id, pro_id)
    if not job:
        raise LookupError("Job not found")
    if tier not in TIERS:
        raise ValueError(f"tier must be one of {TIERS}")

    vu = fields.get("valid_until")
    if vu and isinstance(vu, date) and vu < date.today():
        # Born expired: the customer could never accept it.
        raise ValueError("Das Gültigkeitsdatum des Angebots liegt in der Vergangenheit.")

    ctx = await _tax_context(pro_id, str(job["customer_id"]) if job["customer_id"] else None)
    payload: dict[str, Any] = {k: v for k, v in fields.items() if k in QUOTE_FIELDS and v is not None}
    payload.update({"pro_id": pro_id, "job_id": job_id,
                    "customer_id": job["customer_id"], "tier": tier})
    if group_id:
        payload["group_id"] = group_id

    async with pg.transaction() as con:
        cols = list(payload)
        q = await con.fetchrow(
            f"insert into quotes ({', '.join(cols)}) "
            f"values ({pg.placeholders(len(cols))}) returning *", *payload.values())
        if lines:
            await _insert_lines(con, str(q["id"]), lines, ctx)
    return await get(pro_id, str(q["id"]))


async def create_tiers(pro_id: str, job_id: str, tiers: dict[str, list[dict]],
                       **fields) -> list[dict]:
    """Produce Basic/Standard/Premium in one call.

    The doc's escape from pure price comparison: three options reframe the
    conversation from "who is cheapest" to "which of these do I want", which
    matters most for Maler where a single lead attracts eight quotes.
    """
    group_id = None
    out = []
    for tier in TIERS:
        if tier not in tiers:
            continue
        q = await create(pro_id, job_id, lines=tiers[tier], tier=tier,
                         group_id=group_id, **fields)
        group_id = group_id or str(q["group_id"])
        out.append(q)
    return out


async def get(pro_id: str, quote_id: str) -> Optional[dict]:
    # Joined the same way list_for_pro joins, plus the job's share token. A
    # quote on its own carries only ids, so a screen showing one had no name
    # to put on it and no link to hand the customer — which is why the only
    # way to see those was the list.
    q = await pg.fetchrow(
        """
        select q.*, c.name as customer_name, j.job_number,
               j.title as job_title, j.share_token
          from quotes q
          left join customers c on c.id = q.customer_id
          left join jobs j on j.id = q.job_id
         where q.id = $1 and q.pro_id = $2
        """, quote_id, pro_id)
    if q:
        q["lines"] = await pg.fetch(
            "select * from quote_lines where quote_id = $1 order by position", quote_id)
    return q


async def get_by_share_token(token: str) -> Optional[dict]:
    """Everything the customer's link should show.

    This used to return the job's id, pro_id, customer_id and title, and the
    quotes. The page it feeds renders the business, the progress, the
    Nachträge, the invoices and the site diary — so it showed none of those,
    and the customer could not see who was doing their work, what it would
    cost, or what had been done.

    Token-scoped, not pro-scoped, and deliberately narrow: the person holding
    this link is the customer, so they get the documents addressed to them and
    the state of their own job. No margins, no material cost prices, no other
    customers, no drafts of anything.
    """
    job = await pg.fetchrow(
        """
        select j.id, j.pro_id, j.customer_id, j.job_number, j.title,
               j.description, j.status::text as status,
               j.site_address, j.site_postal_code, j.site_city,
               j.scheduled_start, j.scheduled_end, j.started_at,
               j.completed_at, j.abnahme_at, j.abnahme_signed_by,
               j.contract_amount, j.created_at
          from jobs j
         where j.share_token = $1 and j.deleted_at is null
        """, token)
    if not job:
        return None

    # Past their date, open quotes become "expired" here as well as in the
    # nightly run, so the customer never sees an offer they can no longer
    # take as if they could. Expired ones stay on the page, marked: one that
    # silently vanished looked like the pro had withdrawn it.
    await pg.execute(
        "update quotes set status = 'expired' where job_id = $1 "
        "and status in ('sent','viewed','negotiating') "
        "and valid_until is not null and valid_until < current_date", job["id"])
    quotes = await pg.fetch(
        "select * from quotes where job_id = $1 "
        "and status in ('sent','viewed','negotiating','accepted','expired') "
        "order by case tier when 'basic' then 0 when 'standard' then 1 else 2 end",
        job["id"])
    for q in quotes:
        q["lines"] = await pg.fetch(
            "select * from quote_lines where quote_id = $1 order by position", q["id"])

    # Who is doing the work. A customer with an anonymous link is being asked
    # to approve money without knowing who is asking.
    pro = await pg.fetchrow(
        """
        select p.business_name, p.business_address, p.business_postal_code,
               p.business_city, p.vat_id, p.logo_file_id,
               u.email, u.phone
          from pro_profiles p join users u on u.id = p.user_id
         where p.id = $1
        """, job["pro_id"])

    tasks = await pg.fetchrow(
        "select count(*) as total, count(*) filter (where column_key = 'done') "
        "as done from job_tasks where job_id = $1", job["id"])
    total, done = int(tasks["total"] or 0), int(tasks["done"] or 0)

    # Gross alongside net, computed here so the page does no money maths: a
    # private customer must be shown the price they will pay (PAngV / PrAG),
    # and "450,00 € netto" turned into 540 € on the invoice.
    change_orders = await pg.fetch(
        "select id, co_number, title, description, net_amount, vat_rate, "
        "round(net_amount * (1 + coalesce(vat_rate, 0) / 100), 2) as gross_amount, "
        "status, sent_at, decided_at, approved_by "
        "from change_orders where job_id = $1 and status <> 'draft' "
        "order by created_at", job["id"])
    customer_type = await pg.fetchval(
        "select type::text from customers where id = $1", job["customer_id"]) \
        if job["customer_id"] else None

    # Issued invoices only: a draft is not a document anyone has been given.
    invoices = [portal_invoice(r) for r in await pg.fetch(
        "select id, invoice_number, type::text as type, status::text as status, "
        "payment_state::text as payment_state, issue_date, due_date, "
        "gross_total, paid_total, outstanding, cancelled_by_storno_id, "
        "pro_snapshot from invoices "
        "where job_id = $1 and status <> 'draft' "
        "order by issue_date, invoice_number", job["id"])]

    # `job_diary` has no visibility flag, so nothing here is filtered by one.
    # The Bautagebuch is the record of what was done on site and the customer
    # is entitled to see their own; photos are storage keys and are left out
    # until the portal can sign them.
    diary = await pg.fetch(
        "select entry_date, text, hours from job_diary "
        "where job_id = $1 and text <> '' "
        "order by entry_date desc limit 10", job["id"])

    # Who decided what, for the customer's own record. No address or
    # browser: that evidence is for a dispute, not for display.
    try:
        decisions = await pg.fetch(
            "select subject, subject_id::text as subject_id, decision, typed_name, decided_at "
            "from customer_decisions where job_id = $1 order by decided_at", job["id"])
    except Exception:  # noqa: BLE001 — migration 045 not applied; the page still loads
        logger.warning("customer_decisions unavailable (migration 045 applied?)")
        decisions = []

    return {
        "job": job,
        "decisions": [dict(d) for d in decisions],
        # Private unless the pro said business: showing a consumer a net
        # price is the error with legal weight, the reverse is only verbose.
        "customer_type": customer_type or "private",
        "quotes": quotes,
        "pro": dict(pro) if pro else {},
        "progress": {"tasks_total": total, "tasks_done": done,
                     "pct": round(done / total * 100) if total else 0},
        "change_orders": [dict(c) for c in change_orders],
        "invoices": invoices,
        "diary": [dict(d) for d in diary],
    }


def portal_invoice(row: dict) -> dict:
    """One invoice as the customer may see it, with how to pay it.

    A cancelled invoice and its Storno were both listed as unpaid, next to
    each other, and nothing said where to send the money. Each row now says
    whether it is payable at all, and a payable one carries the account and
    a GiroCode for the amount still open — the same data the PDF prints,
    taken from the snapshot frozen at issue, not from today's profile.
    """
    import base64
    import json as _json

    from services.epc_qr import build_epc_qr_png, is_valid_iban

    r = dict(row)
    snap = r.pop("pro_snapshot", None) or {}
    if isinstance(snap, str):
        snap = _json.loads(snap)
    cancelled = r["status"] == "cancelled" or bool(r.pop("cancelled_by_storno_id", None))
    is_storno = r["type"] == "storno"
    outstanding = float(r.get("outstanding") or 0)
    r["id"] = str(r["id"])
    r["cancelled"] = cancelled
    r["payable"] = not cancelled and not is_storno and outstanding > 0.005
    r["payment"] = None
    iban = (snap.get("bank_iban") or "").strip()
    if r["payable"] and iban:
        holder = snap.get("bank_account_holder") or snap.get("business_name") or ""
        pay = {"iban": iban, "bic": snap.get("bank_bic") or None,
               "account_holder": holder, "bank_name": snap.get("bank_name") or None,
               "reference": r["invoice_number"], "amount": round(outstanding, 2),
               "qr": None}
        if is_valid_iban(iban):
            try:
                png = build_epc_qr_png(name=holder, iban=iban, bic=snap.get("bank_bic"),
                                       amount=outstanding, reference=r["invoice_number"] or "",
                                       scale=4)
                pay["qr"] = "data:image/png;base64," + base64.b64encode(png).decode()
            except Exception:  # noqa: BLE001 — no QR beats a broken page
                logger.warning("portal EPC-QR skipped for %s", r["invoice_number"])
        r["payment"] = pay
    return r


async def replace_lines(pro_id: str, quote_id: str, lines: list[dict]) -> dict:
    q = await get(pro_id, quote_id)
    if not q:
        raise LookupError("Quote not found")
    if q["status"] not in ("draft", "sent", "viewed", "negotiating"):
        raise PermissionError(
            f"A {q['status']} quote cannot be edited. Create a revision instead.")
    ctx = await _tax_context(pro_id, str(q["customer_id"]) if q["customer_id"] else None)
    async with pg.transaction() as con:
        await con.execute("delete from quote_lines where quote_id = $1", quote_id)
        await _insert_lines(con, quote_id, lines, ctx)
    return await get(pro_id, quote_id)


async def revise(pro_id: str, quote_id: str, *, lines: Optional[list[dict]] = None,
                 **fields) -> dict:
    """Create version N+1 and supersede N.

    A customer asking for a change must not silently rewrite the document
    they were already sent — both versions stay, and which one they saw
    remains answerable.
    """
    old = await get(pro_id, quote_id)
    if not old:
        raise LookupError("Quote not found")
    if old["status"] == "accepted":
        raise PermissionError("An accepted quote cannot be revised — raise a Nachtrag instead.")

    ctx = await _tax_context(pro_id, str(old["customer_id"]) if old["customer_id"] else None)
    payload = {k: v for k, v in fields.items() if k in QUOTE_FIELDS and v is not None}
    for k in ("title", "intro", "assumptions", "valid_until", "discount_pct", "template_id"):
        payload.setdefault(k, old[k])
    payload.update({
        "pro_id": pro_id, "job_id": old["job_id"], "customer_id": old["customer_id"],
        "group_id": old["group_id"], "tier": old["tier"],
        "version": old["version"] + 1, "supersedes_id": old["id"],
    })
    payload = {k: v for k, v in payload.items() if v is not None}

    async with pg.transaction() as con:
        cols = list(payload)
        new = await con.fetchrow(
            f"insert into quotes ({', '.join(cols)}) "
            f"values ({pg.placeholders(len(cols))}) returning *", *payload.values())
        await _insert_lines(con, str(new["id"]), lines if lines is not None else old["lines"], ctx)
        await con.execute(
            "update quotes set status = 'superseded' where id = $1", quote_id)
    return await get(pro_id, str(new["id"]))


async def mark_sent(pro_id: str, quote_id: str) -> Optional[dict]:
    return await pg.fetchrow(
        "update quotes set status = 'sent', sent_at = coalesce(sent_at, now()) "
        "where id = $1 and pro_id = $2 and status in ('draft','sent') returning *",
        quote_id, pro_id)


async def mark_viewed(quote_id: str) -> None:
    """Called from the customer portal. Time-to-first-view is one of the
    metrics the doc wants instrumented from day one."""
    await pg.execute(
        "update quotes set status = case when status = 'sent' then 'viewed' else status end, "
        "first_viewed_at = coalesce(first_viewed_at, now()), "
        "viewed_count = viewed_count + 1 where id = $1", quote_id)


class QuoteExpired(ValueError):
    """Accepting past `valid_until`. Carries the date for the message."""

    def __init__(self, valid_until):
        from services.decisions import msg_expired
        super().__init__(msg_expired(valid_until))
        self.valid_until = valid_until


async def accept(quote_id: str, *, pro_id: Optional[str] = None,
                 portal: bool = False, make_evidence=None) -> dict:
    """Accept a quote. Reachable from the pro side (verbal acceptance on site)
    and from the customer portal, hence the optional pro scope.

    Siblings in the group are superseded, and the job moves to `accepted` —
    the hinge the doc describes, where acceptance is what creates the job and
    later triggers the deposit request.
    """
    async with pg.transaction() as con:
        if pro_id:
            q = await con.fetchrow(
                "select * from quotes where id = $1 and pro_id = $2 for update", quote_id, pro_id)
        else:
            q = await con.fetchrow("select * from quotes where id = $1 for update", quote_id)
        if not q:
            raise LookupError("Quote not found")
        if q["status"] == "accepted":
            return dict(q)
        if portal:
            # The customer's link is checked against the job and the date;
            # the pro recording a verbal yes on site is trusted to know both.
            from services.decisions import CLOSED_JOB, MSG_JOB_CLOSED, is_expired
            job_status = await con.fetchval(
                "select status::text from jobs where id = $1 and deleted_at is null", q["job_id"])
            if job_status is None or job_status in CLOSED_JOB:
                raise ValueError(MSG_JOB_CLOSED)
            if q["status"] == "expired" or is_expired(q["valid_until"]):
                raise QuoteExpired(q["valid_until"] or date.today())
        if q["status"] in ("expired", "superseded", "rejected"):
            raise ValueError(f"A {q['status']} quote cannot be accepted.")

        accepted = await con.fetchrow(
            "update quotes set status = 'accepted', decided_at = now() "
            "where id = $1 returning *", quote_id)
        if make_evidence:
            from services.decisions import record
            lines = await con.fetch(
                "select * from quote_lines where quote_id = $1 order by position", quote_id)
            await record(con, make_evidence(dict(q), [dict(l) for l in lines]))
        # Losing tiers are superseded, not rejected: the customer chose, they
        # did not decline.
        await con.execute(
            "update quotes set status = 'superseded' "
            "where group_id = $1 and id <> $2 and status not in ('accepted','superseded')",
            q["group_id"], quote_id)
        await con.execute(
            "update jobs set status = 'accepted', contract_amount = $2 "
            "where id = $1 and status in ('lead','quoted')",
            q["job_id"], q["gross_total"])

        # Acceptance is the moment a price stops being an opinion. Inside the
        # transaction on purpose: a quote accepted without its rates learned
        # is a silent half-commit, and the next accept returns early because
        # the quote is already accepted, so the sample would be lost for good.
        try:
            await rates_repo.learn_from_quote(con, str(q["pro_id"]), quote_id)
        except Exception:  # noqa: BLE001
            # Never at the cost of the acceptance itself. A lost rate sample
            # costs a slightly worse estimate next month; a failed acceptance
            # costs the pro the job they just won on the doorstep.
            logger.exception("rate learning failed for quote %s", quote_id)

    if accepted["customer_id"]:
        await customers_repo.refresh_rollups(str(accepted["customer_id"]))
    return dict(accepted)


async def reject(quote_id: str, reason: str = "", *, pro_id: Optional[str] = None,
                 make_evidence=None) -> dict:
    args = [quote_id, (reason or "").strip()[:500]]
    scope = ""
    if pro_id:
        args.append(pro_id)
        scope = " and pro_id = $3"
    async with pg.transaction() as con:
        row = await con.fetchrow(
            f"update quotes set status = 'rejected', decided_at = now(), reject_reason = $2 "
            f"where id = $1{scope} and status in ('sent','viewed','negotiating','draft') "
            f"returning *", *args)
        if not row:
            raise LookupError("Quote not found or not in a rejectable state")
        if make_evidence:
            from services.decisions import record
            lines = await con.fetch(
                "select * from quote_lines where quote_id = $1 order by position", quote_id)
            await record(con, make_evidence(dict(row), [dict(l) for l in lines]))
    return dict(row)


async def reopen(quote_id: str, *, pro_id: Optional[str] = None) -> dict:
    """Undo a decision: put a decided quote back to open.

    The exact reverse of `accept`, because a one-way decision made by tapping
    the wrong third of a control is a trap, not a safeguard. Everything
    acceptance did is undone:

      · the quote goes back to `sent` (or `draft` if it was never sent), and
        `decided_at` and `reject_reason` are cleared;
      · the sibling tiers it superseded come back — to `sent` if they were
        sent, `draft` otherwise. Their prior status is not stored, and this is
        the honest approximation: a quote with a `sent_at` was sent;
      · the job returns to `quoted` and its contract amount is cleared;
      · the rate samples the acceptance learned are deleted and the affected
        keys recomputed. They are keyed by quote, so this is exact — the pro's
        learned prices go back to what they were before the acceptance taught
        them a price that turned out not to be real.

    What it refuses: reopening a quote whose job has moved past `accepted`.
    Once there is a booking, a timer or an invoice against the work, the
    acceptance is not just a status — undoing it would say the work was never
    agreed while somebody is out doing it. That case needs a Nachtrag or a
    cancellation, both of which are decisions with consequences of their own.
    """
    async with pg.transaction() as con:
        scope = " and pro_id = $2" if pro_id else ""
        args = [quote_id] + ([pro_id] if pro_id else [])
        q = await con.fetchrow(
            f"select * from quotes where id = $1{scope} for update", *args)
        if not q:
            raise LookupError("Quote not found")
        if q["status"] not in ("accepted", "rejected", "expired"):
            raise ValueError(f"A {q['status']} quote is already open.")

        if q["status"] == "accepted":
            job = await con.fetchrow(
                "select status from jobs where id = $1", q["job_id"])
            if job and job["status"] not in ("accepted", "quoted", "lead"):
                raise PermissionError(
                    "The work on this job has already started — reopening the "
                    "quote would say it was never agreed. Raise a Nachtrag or "
                    "cancel the job instead.")
            await con.execute(
                "update quotes set status = case when sent_at is null "
                "then 'draft'::quote_status else 'sent'::quote_status end "
                "where group_id = $1 and id <> $2 and status = 'superseded'",
                q["group_id"], quote_id)
            await con.execute(
                "update jobs set status = 'quoted', contract_amount = null "
                "where id = $1 and status = 'accepted'", q["job_id"])
            keys = [r["key"] for r in await con.fetch(
                "delete from pro_rate_samples where quote_id = $1 returning key",
                quote_id)]
            for key in set(keys):
                await rates_repo.recompute(con, str(q["pro_id"]), key)

        row = await con.fetchrow(
            "update quotes set status = case when sent_at is null "
            "then 'draft'::quote_status else 'sent'::quote_status end, "
            "decided_at = null, reject_reason = null "
            "where id = $1 returning *", quote_id)

    if row["customer_id"]:
        await customers_repo.refresh_rollups(str(row["customer_id"]))
    return dict(row)


async def expire_stale(pro_id: Optional[str] = None) -> int:
    """Flip past-validity quotes to expired. Feeds the follow-up nudge."""
    sql = ("update quotes set status = 'expired' "
           "where status in ('sent','viewed','negotiating') "
           "and valid_until is not null and valid_until < current_date")
    args: list[Any] = []
    if pro_id:
        args.append(pro_id)
        sql += " and pro_id = $1"
    res = await pg.execute(sql, *args)
    return int(res.split()[-1]) if res and res.split()[-1].isdigit() else 0


async def list_for_pro(pro_id: str, *, job_id: Optional[str] = None,
                       status: Optional[str] = None, limit: int = 50,
                       offset: int = 0) -> dict:
    where = ["q.pro_id = $1"]
    args: list[Any] = [pro_id]
    if job_id:
        args.append(job_id)
        where.append(f"q.job_id = ${len(args)}")
    if status:
        args.append(status)
        where.append(f"q.status = ${len(args)}::quote_status")
    clause = " and ".join(where)
    total = await pg.fetchval(f"select count(*) from quotes q where {clause}", *args)
    args.extend([limit, offset])
    rows = await pg.fetch(
        f"""
        select q.*, c.name as customer_name, j.job_number, j.title as job_title,
               j.category as job_category, j.share_token,
               c.phone as customer_phone, c.email::text as customer_email,
               -- Whether the job this quote won has been paid for. The
               -- dashboard funnel needs the last step to be a subset of the
               -- quotes above it; counting paid invoices instead let "paid"
               -- outgrow "won" whenever old work was settled this year.
               exists (select 1 from invoices i
                        where i.job_id = q.job_id and i.pro_id = q.pro_id
                          and i.status <> 'draft' and i.cancelled_at is null
                          and i.type <> 'storno'
                          and i.payment_state = 'paid') as job_paid
          from quotes q
          left join customers c on c.id = q.customer_id
          left join jobs j on j.id = q.job_id
         where {clause}
         order by q.created_at desc
         limit ${len(args)-1} offset ${len(args)}
        """, *args)
    return {"quotes": rows, "total": total}


# ══════════════════════════════════════════════════════════════════════
# Quote → Invoice
# ══════════════════════════════════════════════════════════════════════

async def to_invoice_lines(pro_id: str, job_id: str) -> list[dict]:
    """Every line the invoice should inherit for this job.

    Two sources, both mandatory:
      1. the accepted quote's selected lines
      2. approved change orders not yet invoiced

    (2) is the doc's biggest silent margin leak — extras agreed verbally on
    site and never billed. Because the CO carries its own kind and rate, it
    lands on the invoice with the right §35a classification rather than as a
    lump "extras" line.
    """
    quote = await pg.fetchrow(
        "select * from quotes where job_id = $1 and pro_id = $2 and status = 'accepted'",
        job_id, pro_id)

    lines: list[dict] = []
    if quote:
        qlines = await pg.fetch(
            "select * from quote_lines where quote_id = $1 "
            "and (is_selected or not is_optional) order by position", quote["id"])
        for l in qlines:
            lines.append({
                "position": l["position"],
                "kind": l["kind"],
                "description": l["description"],
                # Verschnitt is folded into the billed quantity: the customer
                # is charged for material actually consumed, and the quote
                # already showed it.
                "qty": float(l["qty"]) * (1 + float(l["waste_factor"] or 0)),
                "unit": l["unit"],
                "unit_price": l["unit_price"],
                "discount_pct": l["discount_pct"],
                "tax_treatment": l["tax_treatment"],
                "vat_rate": l["vat_rate"],
                "source_quote_line_id": str(l["id"]),
            })

    # Joined to `jobs` on pro_id, not scoped by job_id alone. The accepted
    # quote above is already scoped, so an unscoped change-order query was the
    # one line through which any authenticated pro who knew a job UUID could
    # read another business's Nachtrag titles and amounts — via
    # /jobs/{id}/invoice-preview, which does not otherwise check ownership.
    cos = await pg.fetch(
        "select c.* from change_orders c join jobs j on j.id = c.job_id "
        "where c.job_id = $1 and j.pro_id = $2 and c.status = 'approved' "
        "order by c.created_at", job_id, pro_id)
    for i, co in enumerate(cos, start=len(lines) + 1):
        lines.append({
            "position": i,
            "kind": co["kind"],
            "description": f"Nachtrag: {co['title']}",
            "qty": 1,
            "unit": "pcs",
            "unit_price": co["net_amount"],
            "vat_rate": co["vat_rate"],
            "source_change_order_id": str(co["id"]),
        })
    return lines


async def accepted_discount_pct(pro_id: str, job_id: str) -> float:
    """The accepted quote's document discount, 0 when there is none."""
    row = await pg.fetchrow(
        "select discount_pct from quotes "
        " where job_id = $1 and pro_id = $2 and status = 'accepted'", job_id, pro_id)
    return float((row or {}).get("discount_pct") or 0)


async def draft_invoice_from_job(pro_id: str, job_id: str, *,
                                 invoice_type: str = "standard") -> dict:
    """Build a draft invoice pre-filled from the accepted quote + Nachträge.

    This is the link the doc calls the product. The marketplace build could
    only manage `{title} — {category}`, qty 1, unit_net = the whole total,
    because its quotes had no lines to inherit.
    """
    from repositories import invoices as invoices_repo

    job = await pg.fetchrow(
        "select * from jobs where id = $1 and pro_id = $2 and deleted_at is null",
        job_id, pro_id)
    if not job:
        raise LookupError("Job not found")

    lines = await to_invoice_lines(pro_id, job_id)
    if not lines:
        raise ValueError(
            "Nothing to invoice: this job has no accepted quote and no approved change orders.")

    # The accepted quote's document discount comes with it. Without this the
    # customer was billed the undiscounted total of the offer they signed.

    inv = await invoices_repo.create_draft(
        pro_id, job_id=job_id, customer_id=str(job["customer_id"]) if job["customer_id"] else None,
        invoice_type=invoice_type, lines=lines,
        discount_pct=await accepted_discount_pct(pro_id, job_id),
        service_date_start=job.get("started_at") or job.get("created_at"),
        service_date_end=job.get("completed_at"),
    )

    # Mark the change orders invoiced so the next invoice cannot bill them
    # again. Same guard the Mongo build had, kept deliberately.
    co_ids = [l["source_change_order_id"] for l in lines if l.get("source_change_order_id")]
    if co_ids:
        await pg.execute(
            "update change_orders set status = 'invoiced' where id = any($1::uuid[])", co_ids)

    return await invoices_repo.get(pro_id, str(inv["id"]))


async def convert(quote_id: str, pro_id: str, *, mode: str,
                  scheduled_start=None, scheduled_end=None,
                  site: Optional[dict] = None) -> dict:
    """Accept a quote and turn it into the thing that gets worked on.

    One call, one transaction. The four steps this replaces — accept the
    quote, set the job's mode, give it a place, put it in the day — were four
    round trips from the phone, and a failure between any two of them left a
    quote accepted against a job with no time, no mode and no address. On a
    site with one bar of signal that is not a rare case.

    `mode` is the fork the pro actually faces at the doorstep: a
    half-day job goes in the calendar now, a bathroom refit becomes a project
    and gets its stages later. It is the same table either way — `mode` on
    `jobs` has carried `simple | project | recurring` since the spine was
    built — so this decides a shape, it does not create a second kind of
    record.

    Scheduling is optional and independent of the mode. A project may well
    have its first stage booked on the spot, and a small job may be accepted
    on Tuesday for a date not yet agreed. Tying the two together would force
    a pro to invent a time to record a decision they have already made.
    """
    async with pg.transaction() as con:
        q = await con.fetchrow(
            "select * from quotes where id = $1 and pro_id = $2 for update",
            quote_id, pro_id)
        if not q:
            raise LookupError("Quote not found")
        if q["status"] in ("expired", "superseded", "rejected"):
            raise ValueError(f"A {q['status']} quote cannot be converted.")
        if not q["job_id"]:
            raise ValueError("This quote is not attached to a job.")

        if q["status"] != "accepted":
            await con.execute(
                "update quotes set status = 'accepted', decided_at = now() where id = $1",
                quote_id)
            await con.execute(
                "update quotes set status = 'superseded' "
                "where group_id = $1 and id <> $2 and status not in ('accepted','superseded')",
                q["group_id"], quote_id)
            await con.execute(
                "update jobs set status = 'accepted', contract_amount = $2 "
                "where id = $1 and status in ('lead','quoted')",
                q["job_id"], q["gross_total"])
            try:
                await rates_repo.learn_from_quote(con, str(q["pro_id"]), quote_id)
            except Exception:  # noqa: BLE001
                logger.exception("rate learning failed for quote %s", quote_id)

        sets, args = ["mode = $2::job_mode"], [q["job_id"], mode]
        for col, val in (("site_address", (site or {}).get("address")),
                         ("site_postal_code", (site or {}).get("postal_code")),
                         ("site_city", (site or {}).get("city")),
                         ("site_lat", (site or {}).get("lat")),
                         ("site_lng", (site or {}).get("lng"))):
            if val not in (None, ""):
                args.append(val)
                sets.append(f"{col} = ${len(args)}")
        if scheduled_start and scheduled_end:
            args.extend([scheduled_start, scheduled_end])
            sets.append(f"scheduled_start = ${len(args) - 1}")
            sets.append(f"scheduled_end = ${len(args)}")
            # Only from `accepted`, and only forward. A job already in
            # progress must not be dragged back to `scheduled` by someone
            # setting a date on it.
            sets.append("status = case when status = 'accepted' "
                        "then 'scheduled'::job_status else status end")
        # `deleted_at is null`, and a hard failure when nothing matches. Without
        # it this happily converted a quote whose job had been deleted: the
        # call answered 200 with a scheduled job, and the calendar — which does
        # filter deleted rows — never showed it. A success that produces
        # nothing visible is worse than a refusal.
        job = await con.fetchrow(
            f"update jobs set {', '.join(sets)} "
            f"where id = $1 and deleted_at is null returning *", *args)
        if not job:
            raise ValueError("The job behind this quote no longer exists.")

    if job and job.get("customer_id"):
        await customers_repo.refresh_rollups(str(job["customer_id"]))
    return dict(job)


async def delete_draft(quote_id: str, pro_id: str) -> None:
    """Delete a quote that was never sent.

    Only a draft. A sent Angebot is a document the customer is holding, and an
    accepted one is the basis of a job — neither can be made not to have
    existed by tapping a bin in a list. Those get `rejected` or `expired`,
    which is what the verdict control is for.

    A hard delete, not a `deleted_at` flag, and that is a deliberate choice
    rather than the lazy one. Every foreign key pointing at `quotes` already
    says what should happen: `quote_lines` and `pro_rate_samples` cascade,
    `quotes.supersedes_id` and `job_estimates.quote_id` go null. The last one
    matters — the calculation that produced the draft survives it, which is
    right, because the pro did do the sums even if the offer was binned.

    A draft has never been seen by anybody outside this business, so there is
    nothing an audit trail could be protecting.
    """
    async with pg.transaction() as con:
        q = await con.fetchrow(
            "select status from quotes where id = $1 and pro_id = $2 for update",
            quote_id, pro_id)
        if not q:
            raise LookupError("Quote not found")
        if q["status"] != "draft":
            raise PermissionError(
                "Only a draft can be deleted. This quote has already gone to "
                "the customer — mark it lost instead.")
        await con.execute("delete from quotes where id = $1", quote_id)
