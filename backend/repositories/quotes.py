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

import json
import logging
from contextlib import asynccontextmanager
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, AsyncIterator, Optional

import asyncpg

from db import pg
from repositories import customers as customers_repo
from repositories import jobs as jobs_repo
from repositories import rates as rates_repo
from services import kva_terms, quote_model, tax_rules

logger = logging.getLogger(__name__)

LINE_FIELDS = {
    "position", "kind", "description", "detail", "qty", "unit", "unit_price",
    "waste_factor", "discount_pct", "tax_treatment", "vat_rate",
    "is_optional", "is_selected",
    # The join back to pro_rates. The estimator has always produced one per
    # position and this set silently dropped it, which cut the link at exactly
    # the point it became worth something — the accepted quote.
    "rate_key",
    # What the estimator multiplied onto the base rate for this job's answers
    # (migration 082). Learning divides it back out; without it an accepted
    # Altbau price would be learned as the standard rate.
    "uplift",
    # The catalogue job and trade the estimator priced the line from
    # (migration 085). The PDF prints a multi-trade quote by Titel from them.
    "job_key", "trade",
    # Wave E P03 (migration 090): the business's Einkaufspreis per unit and
    # the labour rate class. Margin view only; the portal strips ek_net.
    "ek_net", "crew_class",
    # Wave E P02 (migration 088): Alternativ- and Bedarfspositionen, and the
    # "geschätzt" mark of a Regie quantity. See services/quote_model.py.
    "alt_group", "alt_of", "contingent", "estimated",
}
QUOTE_FIELDS = {
    "title", "intro", "assumptions", "valid_until", "discount_pct",
    "template_id", "ai_sources", "ai_confidence",
    # Migration 051: "unverbindlich, vorbehaltlich Besichtigung".
    "subject_to_site_visit",
    # Migration 080: Kostenvoranschlag verbindlich / unverbindlich / not
    # stated (NULL). Clause per country in services/kva_terms.py.
    "kva_binding",
    # Wave E P02 (migration 088): pricing mode, Skonto, Zahlungsplan,
    # Ausführungszeitraum, Ausschlüsse, Verbraucherbauvertrag, Förderklausel.
    "pricing_mode", "skonto_pct", "skonto_days", "payment_plan",
    "execution_period", "exclusions", "consumer_building_contract",
    "subject_to_funding", "funding_condition",
}
# The header fields of migration 088 that carry over to a revision or a copy.
DOC_MODEL_FIELDS = ("pricing_mode", "skonto_pct", "skonto_days", "payment_plan",
                    "execution_period", "exclusions", "consumer_building_contract",
                    "subject_to_funding", "funding_condition")
TIERS = ("basic", "standard", "premium")

# The job side of an acceptance. A lead or quoted job moves to `accepted`.
# A job the pro already booked as ordered by phone (PATCH /schedule with
# order_confirmed) is `accepted` or `scheduled` before the customer clicks;
# it keeps its status but must still get the agreed amount, or the Abschlag
# and the bill basis would read 0. An amount already set is not overwritten.
ACCEPT_JOB_SQL = (
    "update jobs set "
    "status = case when status in ('lead','quoted') "
    "then 'accepted'::job_status else status end, "
    "contract_amount = $2 "
    "where id = $1 and (status in ('lead','quoted') "
    "or (status in ('accepted','scheduled') and contract_amount is null))")


async def _tax_context(pro_id: str, customer_id: Optional[str]) -> tax_rules.TaxContext:
    pro = await pg.fetchrow(
        "select invoice_country, is_kleinunternehmer from pro_profiles where id = $1", pro_id)
    cust = None
    if customer_id:
        cust = await pg.fetchrow(
            "select country, type, vat_id_validated_at, is_bauleister "
            "from customers where id = $1 and pro_id = $2", customer_id, pro_id)
    return tax_rules.TaxContext(
        supplier_country=(pro or {}).get("invoice_country") or "AT",
        customer_country=(cust or {}).get("country") or (pro or {}).get("invoice_country") or "AT",
        customer_is_business=((cust or {}).get("type") == "business"),
        customer_has_valid_vat_id=bool((cust or {}).get("vat_id_validated_at")),
        customer_is_bauleister=bool((cust or {}).get("is_bauleister")),
        supplier_is_kleinunternehmer=bool((pro or {}).get("is_kleinunternehmer")),
    )


def normalise_option(line: dict) -> dict:
    """An optional line is outside the total until the customer chooses it.

    Every write of quote lines comes from the business — creating, editing,
    revising, re-addressing a draft — and all of them happen before the
    customer has accepted anything; the customer's own choice is written by
    `accept` alone. So an optional line is stored deselected, and any other
    line selected.

    The editor's "Optional" tick set `is_optional` and left `is_selected` at
    its default of true (dsk-06), so the line stayed in the net and gross the
    `recalc_quote_totals` trigger sums (`is_selected or not is_optional`),
    printed in the PDF as an ordinary position rather than under "Optional –
    nicht im Gesamtbetrag enthalten", and came pre-ticked on the portal.
    """
    line["is_optional"] = bool(line.get("is_optional") or False)
    # A Bedarfsposition is outside the total by its own flag; it is not also
    # an add-on the customer ticks (migration 088).
    if line.get("contingent"):
        line["is_optional"] = False
    line["is_selected"] = not line["is_optional"]
    return line


def _plan_json(payload: dict) -> dict:
    """payment_plan is validated and stored as JSON text (no jsonb codec is
    registered on the pool, so asyncpg takes and returns text)."""
    if "payment_plan" in payload:
        plan = quote_model.clean_plan(payload["payment_plan"])
        payload["payment_plan"] = json.dumps(plan) if plan else None
    return payload


def _decode(q: dict) -> dict:
    v = q.get("payment_plan")
    if isinstance(v, str):
        try:
            q["payment_plan"] = json.loads(v)
        except ValueError:
            q["payment_plan"] = None
    return q


async def _insert_lines(con, quote_id: str, lines: list[dict],
                        ctx: tax_rules.TaxContext) -> None:
    rows = []
    for i, raw in enumerate(lines, start=1):
        line = {k: v for k, v in raw.items() if k in LINE_FIELDS}
        line.setdefault("position", i)
        line.setdefault("kind", "labor")
        normalise_option(line)
        rows.append(line)
    # Grundposition selected, its alternatives not, alt_of written here.
    quote_model.normalise_alternatives(rows)
    for line in rows:
        for k in ("alt_group", "alt_of"):
            if line.get(k) is None:
                line.pop(k, None)
        treatment = tax_rules.resolve_treatment(ctx, requested=line.get("tax_treatment"))
        line["tax_treatment"] = treatment
        line["vat_rate"] = tax_rules.line_rate(treatment, line.get("vat_rate"), ctx.supplier_country)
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
    _plan_json(payload)
    if "skonto_pct" not in payload:
        # The business's default Skonto (Settings), if it has one.
        sk = await pg.fetchrow(
            "select skonto_pct, skonto_days from pro_profiles where id = $1", pro_id)
        if sk and sk["skonto_pct"] is not None and sk["skonto_days"] is not None:
            payload["skonto_pct"] = sk["skonto_pct"]
            payload["skonto_days"] = sk["skonto_days"]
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
               j.title as job_title, j.share_token,
               c.phone as customer_phone, c.email::text as customer_email,
               c.country as customer_country,
               -- Every quote has a tier; only an offer written in more than
               -- one is told apart by it.
               exists(select 1 from quotes g where g.group_id = q.group_id
                   and g.pro_id = q.pro_id and g.tier <> q.tier) as has_tiers,
               -- The unsent next version, if one is being written. The
               -- editor opens on whatever was clicked, and a pro looking at
               -- the version the customer holds needs to know the change
               -- they made yesterday is waiting in a draft.
               (select n.id from quotes n where n.supersedes_id = q.id
                   and n.status = 'draft' order by n.created_at desc limit 1)
                 as pending_revision_id
          from quotes q
          left join customers c on c.id = q.customer_id and c.pro_id = q.pro_id
          left join jobs j on j.id = q.job_id and j.pro_id = q.pro_id
         where q.id = $1 and q.pro_id = $2
        """, quote_id, pro_id)
    if q:
        q["lines"] = await pg.fetch(
            "select * from quote_lines where quote_id = $1 order by position", quote_id)
        # The sentence the PDF and the customer's page print, so the editor
        # shows the pro exactly what they are committing to.
        country = await pg.fetchval(
            "select invoice_country from pro_profiles where id = $1", pro_id)
        q["kva_clause"] = kva_terms.clause(
            country, q.get("kva_binding"), bool(q.get("subject_to_site_visit")))
        _decode(q)
        # § 650m BGB on a German Verbraucherbauvertrag; empty otherwise.
        q["plan_warnings"] = quote_model.plan_warnings(q, country or "AT")
        q["funding_clause"] = quote_model.funding_clause(q, country or "AT")
        q["funding_suggested"] = quote_model.funding_suggested(q, q["lines"], country or "AT")
    return q


def vat_note(quote: dict, country: Optional[str]) -> str:
    """Why a quote without VAT has none, in the words its PDF prints. The
    customer's page read "inkl. MwSt." over an amount that carries no tax."""
    if Decimal(str(quote.get("vat_total") or 0)) != 0:
        return ""
    used = {l.get("tax_treatment") for l in quote.get("lines") or []}
    for treatment in ("kleinunternehmer", "reverse_charge_13b", "intra_eu"):
        if treatment in used:
            return tax_rules.legal_note(treatment, country or "AT") or ""
    return ""


async def _declined_by_customer(job_id) -> list[dict]:
    """Offers the customer turned down on this page, for the closed card that
    stays there. Not one the business marked lost itself: that is its own
    note, and neither its reason nor the fact is the customer's business.
    Kept apart from `quotes`, which are the ones a decision can still hit."""
    try:
        return await pg.fetch(
            "select q.id, q.title, q.tier::text as tier, q.quote_number, "
            "q.net_total, q.vat_total, q.gross_total, d.decided_at, d.typed_name "
            "from quotes q join lateral ("
            "  select decided_at, typed_name from customer_decisions d "
            "   where d.job_id = q.job_id and d.subject = 'quote' "
            "     and d.subject_id::text = q.id::text and d.decision = 'rejected' "
            "   order by decided_at desc limit 1) d on true "
            "where q.job_id = $1 and q.status = 'rejected' "
            "order by d.decided_at desc", job_id)
    except Exception:  # noqa: BLE001 — migration 045 not applied; the page still loads
        logger.warning("customer_decisions unavailable (migration 045 applied?)")
        return []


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
               j.contract_amount, j.created_at,
               nullif(btrim(j.customer_status_note), '') as customer_status_note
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
    moved = await jobs_repo.sync_quote_outcome(None, job["id"])
    if moved:
        job["status"] = moved["status"]
    if job["status"] == "cancelled" and await jobs_repo.chain_ready():
        outcome = await pg.fetchval(
            "select quote_outcome from jobs where id = $1", job["id"])
        if outcome:
            # Cancelled only because its offers ran out or were declined:
            # nobody cancelled the work. The customer's page reads it as
            # still at the offer stage (each offer shows its own state),
            # not as "abgeschlossen oder storniert".
            job["status"] = "quoted"
            job["offer_outcome"] = outcome
    quotes = await pg.fetch(
        "select * from quotes where job_id = $1 "
        "and status in ('sent','viewed','negotiating','accepted','expired') "
        "order by case tier when 'basic' then 0 when 'standard' then 1 else 2 end",
        job["id"])
    has_contract = any(q["status"] == "accepted" for q in quotes)
    # The country whose rule the Kostenvoranschlag clause follows: the
    # business's own, as on the PDF.
    country = await pg.fetchval(
        "select invoice_country from pro_profiles where id = $1", job["pro_id"])
    for q in quotes:
        q["kva_clause"] = kva_terms.clause(country, q.get("kva_binding"),
                                           bool(q.get("subject_to_site_visit")))
        q["lines"] = await pg.fetch(
            "select * from quote_lines where quote_id = $1 order by position", q["id"])
        _decode(q)
        q["funding_clause"] = quote_model.funding_clause(q, country or "AT")
        q["vat_note"] = vat_note(q, country)
        # Sent before the job had its accepted quote: it can no longer be
        # accepted, and the page says why instead of greying the buttons.
        if has_contract and q["status"] != "accepted":
            q["blocked"] = "job_has_contract"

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

    # Today's account, for an invoice issued before the pro entered one (see
    # portal_invoice). Read apart from `pro` below, which is sent to the page.
    bank = await pg.fetchrow(
        "select bank_iban, bank_bic, bank_name, bank_account_holder, business_name "
        "from pro_profiles where id = $1", job["pro_id"])

    # Issued invoices only: a draft is not a document anyone has been given.
    invoices = [portal_invoice(r, current_bank=bank) for r in await pg.fetch(
        "select id, invoice_number, type::text as type, status::text as status, "
        "payment_state::text as payment_state, issue_date, due_date, "
        "gross_total, paid_total, outstanding, cancelled_by_storno_id, "
        "pro_snapshot from invoices "
        "where job_id = $1 and status <> 'draft' "
        "order by issue_date, invoice_number", job["id"])]

    # Only the entries the pro marked "Für Kunden sichtbar" (migration 077).
    # This published every note, the pro's private ones and the subs' too.
    # Photos are storage keys and are left out until the portal can sign
    # them. Without the column (077 not applied yet) nothing is shown: an
    # empty diary is the safe failure, a leaked note is not.
    try:
        diary = await pg.fetch(
            "select entry_date, text, hours from job_diary "
            "where job_id = $1 and customer_visible and text <> '' "
            "order by entry_date desc, created_at desc limit 10", job["id"])
    except asyncpg.UndefinedColumnError:
        logger.warning("job_diary.customer_visible missing (migration 077 applied?)")
        diary = []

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
        "declined_quotes": [dict(q) for q in await _declined_by_customer(job["id"])],
        "pro": dict(pro) if pro else {},
        "progress": {"tasks_total": total, "tasks_done": done,
                     "pct": round(done / total * 100) if total else 0},
        "change_orders": [dict(c) for c in change_orders],
        "invoices": invoices,
        "diary": [dict(d) for d in diary],
    }


def portal_invoice(row: dict, current_bank: Optional[dict] = None) -> dict:
    """One invoice as the customer may see it, with how to pay it.

    A cancelled invoice and its Storno were both listed as unpaid, next to
    each other, and nothing said where to send the money. Each row now says
    whether it is payable at all, and a payable one carries the account and
    a GiroCode for the amount still open — the same data the PDF prints,
    taken from the snapshot frozen at issue, not from today's profile.

    Except where the snapshot has no account at all. A new pro's first
    invoices went out before any IBAN was entered, and entering one later
    changed nothing: the issued PDF is a fixed document and stays as it is,
    but the customer was left with an open invoice and no way to pay it. For
    those — and only those — the page offers the account on file now
    (`current_bank`), marked `from_profile` so it is clear where it came
    from. An account frozen at issue is never replaced.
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
    from_profile = False
    if not iban and current_bank and (current_bank.get("bank_iban") or "").strip():
        snap = {**snap, **{k: current_bank.get(k) for k in (
            "bank_iban", "bank_bic", "bank_name", "bank_account_holder")}}
        if not snap.get("business_name"):
            snap["business_name"] = current_bank.get("business_name")
        iban = (current_bank.get("bank_iban") or "").strip()
        from_profile = True
    if r["payable"] and iban:
        holder = snap.get("bank_account_holder") or snap.get("business_name") or ""
        pay = {"iban": iban, "bic": snap.get("bank_bic") or None,
               "account_holder": holder, "bank_name": snap.get("bank_name") or None,
               "reference": r["invoice_number"], "amount": round(outstanding, 2),
               "qr": None, "from_profile": from_profile}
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
    # Only a draft. Once sent, the customer is holding this version: editing
    # it in place meant the portal showed € 1.200, the pro changed a line, and
    # the customer's "Annehmen" then bound them to € 2.280 they never saw.
    # Changes to a sent quote go through revise(), which keeps both versions.
    if q["status"] != "draft":
        raise PermissionError(
            "Dieses Angebot hat der Kunde bereits erhalten und kann nicht mehr "
            "geändert werden. Änderungen bitte als neue Version speichern.")
    ctx = await _tax_context(pro_id, str(q["customer_id"]) if q["customer_id"] else None)
    async with pg.transaction() as con:
        await con.execute("delete from quote_lines where quote_id = $1", quote_id)
        await _insert_lines(con, quote_id, lines, ctx)
    return await get(pro_id, quote_id)


async def readdress_for_job(pro_id: str, job_id: str, customer_id: str) -> None:
    """Follow a job's new customer.

    Drafts take the customer and are re-taxed for them, because the customer
    decides the treatment. A sent quote that went out with no customer at all
    only gains the address: its price is what the customer holds, so its
    lines are left exactly as they are.
    """
    rows = await pg.fetch(
        "select id, status::text as status, customer_id from quotes "
        "where job_id = $1 and pro_id = $2", job_id, pro_id)
    ctx = await _tax_context(pro_id, customer_id)
    for q in rows:
        if q["status"] == "draft":
            lines = await pg.fetch(
                "select * from quote_lines where quote_id = $1 order by position", q["id"])
            carried = [tax_rules.resolve_carried(ctx, tax_rules.carried_line(dict(l)))
                       for l in lines]
            async with pg.transaction() as con:
                await con.execute(
                    "update quotes set customer_id = $2 where id = $1", q["id"], customer_id)
                await con.execute("delete from quote_lines where quote_id = $1", q["id"])
                await _insert_lines(con, str(q["id"]), carried, ctx)
        elif q["customer_id"] is None:
            await pg.execute(
                "update quotes set customer_id = $2 where id = $1", q["id"], customer_id)


async def retax_drafts(pro_id: str) -> int:
    """After a change of the business's tax country: quotes not sent yet take
    its VAT. Sent ones stay as the customer holds them, and draft invoices
    follow when they are opened or issued (invoices._follow_profile)."""
    rows = await pg.fetch(
        "select id, customer_id from quotes where pro_id = $1 and status = 'draft'", pro_id)
    for q in rows:
        ctx = await _tax_context(pro_id, str(q["customer_id"]) if q["customer_id"] else None)
        async with pg.transaction() as con:
            lines = await con.fetch(
                "select * from quote_lines where quote_id = $1 order by position", q["id"])
            carried = [tax_rules.resolve_carried(ctx, tax_rules.carried_line(dict(l)))
                       for l in lines]
            await con.execute("delete from quote_lines where quote_id = $1", q["id"])
            await _insert_lines(con, str(q["id"]), carried, ctx)
    return len(rows)


# What a draft's header may be changed to. Lines have their own PUT.
DRAFT_HEADER = {"valid_until", "subject_to_site_visit", "kva_binding",
                # Wave E P02: the header text, the document discount and the
                # document model of migration 088.
                "title", "intro", "assumptions", "discount_pct", *DOC_MODEL_FIELDS}
# Fields that may be cleared with null. The others are not-null columns and a
# null in the patch leaves them alone.
DRAFT_NULLABLE = {"valid_until", "intro", "assumptions", "skonto_pct", "skonto_days",
                  "payment_plan", "execution_period", "exclusions", "funding_condition"}


async def update_draft(pro_id: str, quote_id: str, data: dict) -> dict:
    """Edit a draft's header: validity date, whether it is non-binding, and
    (Wave E P02) title, intro, assumptions, exclusions, document discount,
    pricing mode, Skonto, Zahlungsplan, Verbraucherbauvertrag and
    Förderklausel.

    None of these could be changed after the estimator wrote the quote, so a
    quote without a "gültig bis" stayed acceptable for ever. Drafts only: the
    customer holding a sent version holds its date too.
    """
    q = await pg.fetchrow(
        "select status::text as status from quotes where id = $1 and pro_id = $2",
        quote_id, pro_id)
    if not q:
        raise LookupError("Quote not found")
    if q["status"] != "draft":
        raise PermissionError(
            "Dieses Angebot hat der Kunde bereits erhalten und kann nicht mehr "
            "geändert werden. Änderungen bitte als neue Version speichern.")
    payload = {k: v for k, v in data.items() if k in DRAFT_HEADER}
    vu = payload.get("valid_until")
    if vu and isinstance(vu, date) and vu < date.today():
        raise ValueError("Das Gültigkeitsdatum des Angebots liegt in der Vergangenheit.")
    if "subject_to_site_visit" in payload and payload["subject_to_site_visit"] is None:
        payload.pop("subject_to_site_visit")
    if "kva_binding" in payload and payload["kva_binding"] is None:
        payload.pop("kva_binding")
    for k in list(payload):
        if payload[k] is None and k not in DRAFT_NULLABLE:
            payload.pop(k)
    if "title" in payload:
        payload["title"] = (payload["title"] or "").strip()
    # Skonto is a pair: a percentage without days (or the reverse) is not a
    # condition anybody can pay by. Both set, or both cleared.
    if "skonto_pct" in payload or "skonto_days" in payload:
        if ("skonto_pct" in payload) != ("skonto_days" in payload) or \
                (payload["skonto_pct"] is None) != (payload["skonto_days"] is None):
            raise ValueError("Skonto braucht einen Prozentsatz und eine Frist in Tagen.")
    if payload.get("subject_to_funding") and payload.get("funding_condition") is None:
        cur = await pg.fetchval(
            "select funding_condition from quotes where id = $1", quote_id)
        payload["funding_condition"] = cur or "aufschiebend"
    _plan_json(payload)
    # A price that waits for a site visit is not one the business can stand
    # behind yet. Switching the reservation on makes the quote unverbindlich;
    # asking for "verbindlich" while it is on is refused rather than printed
    # as two sentences that contradict each other.
    if payload.get("subject_to_site_visit"):
        payload["kva_binding"] = False
    elif payload.get("kva_binding"):
        site = payload.get("subject_to_site_visit")
        if site is None:
            site = await pg.fetchval(
                "select subject_to_site_visit from quotes where id = $1", quote_id)
        if site:
            raise ValueError("Ein Angebot unter Vorbehalt einer Besichtigung kann nicht "
                             "verbindlich sein. Bitte zuerst den Vorbehalt entfernen.")
    if payload:
        sql, args = pg.build_update("quotes", payload, "id = $1 and pro_id = $2",
                                    [quote_id, pro_id])
        async with pg.transaction() as con:
            await con.execute(sql, *args)
            if "discount_pct" in payload:
                # The totals trigger fires on line changes only; a new
                # document discount needs the sums again (migration 088).
                await con.execute("select recalc_quote($1)", quote_id)
    return await get(pro_id, quote_id)


async def revise(pro_id: str, quote_id: str, *, lines: Optional[list[dict]] = None,
                 **fields) -> dict:
    """Create version N+1 of a quote, as a draft.

    A customer asking for a change must not silently rewrite the document
    they were already sent — both versions stay, and which one they saw
    remains answerable.

    N stays live until N+1 is sent (`mark_sent` supersedes it then). Until
    that moment the customer still holds N and may accept it, and that "yes"
    binds them to N, which is the price they saw. Superseding N here instead
    would pull the offer from the customer's link while the pro is still
    typing, and leave nothing at all there if the new version is binned.

    One open revision per version: saving again updates that draft rather
    than starting a second "version N+1".
    """
    old = await get(pro_id, quote_id)
    if not old:
        raise LookupError("Quote not found")
    if old["status"] == "accepted":
        raise PermissionError(
            "Ein angenommenes Angebot kann nicht mehr geändert werden. "
            "Zusätzliche Leistungen bitte als Nachtrag erfassen.")
    if old["status"] == "superseded":
        # Revising an old version would fork the history: two "version 3"s,
        # and no answer to which one the customer was sent.
        raise PermissionError(
            "Diese Version ist bereits überholt. Bitte die aktuelle Version bearbeiten.")

    ctx = await _tax_context(pro_id, str(old["customer_id"]) if old["customer_id"] else None)
    payload = {k: v for k, v in fields.items() if k in QUOTE_FIELDS and v is not None}

    pending = await pg.fetchval(
        "select id from quotes where supersedes_id = $1 and pro_id = $2 "
        "and status = 'draft' order by created_at desc limit 1", quote_id, pro_id)
    if not pending and old["status"] == "draft" and old["supersedes_id"]:
        # Revising the open revision itself. Making N+2 from it would retire
        # N+1 and leave N with the customer, so sending N+2 put two live
        # versions on the portal. It is the draft of the next version: edit it.
        prev = await pg.fetchval(
            "select status::text from quotes where id = $1", old["supersedes_id"])
        if prev in ("sent", "viewed", "negotiating"):
            pending = old["id"]
    if pending:
        async with pg.transaction() as con:
            if payload:
                cols = list(payload)
                sets = ", ".join(f"{c} = ${i + 2}" for i, c in enumerate(cols))
                await con.execute(f"update quotes set {sets} where id = $1",
                                  pending, *payload.values())
            if lines is not None:
                await con.execute("delete from quote_lines where quote_id = $1", pending)
                await _insert_lines(con, str(pending), lines, ctx)
        return await get(pro_id, str(pending))

    _check_future(payload.get("valid_until"))
    for k in ("title", "intro", "assumptions", "valid_until", "discount_pct", "template_id",
              "subject_to_site_visit", "kva_binding", *DOC_MODEL_FIELDS):
        payload.setdefault(k, old.get(k))
    vu = payload.get("valid_until")
    if isinstance(vu, date) and vu < date.today():
        # Revising an offer that ran out: the new version runs as long as
        # the old one did, from today (REOPEN_VALID_UNTIL_SQL), instead of
        # being born abgelaufen.
        began = old.get("sent_at") or old.get("created_at")
        began = began.date() if hasattr(began, "date") else (began or vu)
        payload["valid_until"] = date.today() + timedelta(days=max((vu - began).days, 1))
    if isinstance(payload.get("payment_plan"), list):
        payload["payment_plan"] = json.dumps(payload["payment_plan"])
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
        if old["status"] == "draft":
            # Nobody outside the business has seen a draft, so there is no
            # version to keep live for anyone.
            await con.execute(
                "update quotes set status = 'superseded' where id = $1", quote_id)
    return await get(pro_id, str(new["id"]))


async def duplicate(pro_id: str, quote_id: str, *, job_id: Optional[str] = None) -> dict:
    """Angebot kopieren (calc_tool-17): a new draft from any version of a
    quote, on its own job or on another job of the same business.

    Copied: title, intro, assumptions, document discount, the site-visit and
    Kostenvoranschlag flags, the Wave E document fields and every line with
    its rate key and Titel. Not copied: number, status, validity date (a
    copied date is usually already past), the customer's choices (each
    alternative group starts on its Grundposition, optional lines
    deselected). The lines are re-taxed for the target job's customer, the
    way a re-addressed draft is.
    """
    old = await get(pro_id, quote_id)
    if not old:
        raise LookupError("Quote not found")
    target = job_id or str(old["job_id"])
    job = await pg.fetchrow(
        "select id, customer_id from jobs where id::text = $1 and pro_id = $2 "
        "and deleted_at is null", target, pro_id)
    if not job:
        raise LookupError("Job not found")
    ctx = await _tax_context(pro_id, str(job["customer_id"]) if job["customer_id"] else None)
    lines = [tax_rules.resolve_carried(ctx, tax_rules.carried_line(dict(l)))
             for l in old["lines"]]
    fields = {k: old.get(k) for k in ("title", "intro", "assumptions", "discount_pct",
                                      "subject_to_site_visit", "kva_binding",
                                      *DOC_MODEL_FIELDS)}
    return await create(pro_id, str(job["id"]), lines=lines, **fields)


async def mark_sent(pro_id: str, quote_id: str) -> Optional[dict]:
    """Send, and number it. The number is allocated here — the moment the
    Angebot leaves the business — by assign_quote_number (migration 036), in
    the same transaction as the status change.

    Sending version N+1 is also what retires N: from now on the customer's
    link shows only the new one, and a "yes" to N is refused as stale.

    A job still in `lead` becomes `quoted` in the same transaction, so the
    enquiry leaves the inbox's open list once it has its Angebot.
    """
    async with pg.transaction() as con:
        q = await con.fetchrow(
            "select id, supersedes_id, status::text as status, valid_until from quotes "
            "where id = $1 and pro_id = $2 for update", quote_id, pro_id)
        if not q:
            return None
        if q["status"] == "draft" and q["valid_until"] and q["valid_until"] < date.today():
            # Sent like this it would be abgelaufen the moment the customer
            # opened it, and its job with it.
            raise PermissionError(
                "Das Gültigkeitsdatum dieses Angebots liegt in der Vergangenheit. "
                "Bitte ein neues Datum eintragen und dann senden.")
        if q["status"] == "superseded":
            raise PermissionError(
                "Diese Version ist überholt — der Kunde hat inzwischen eine "
                "andere Version angenommen oder erhalten.")
        if q["status"] in ("viewed", "negotiating"):
            # Sending the link again. The customer already has it; resetting
            # to `sent` would forget that they opened it.
            return dict(await con.fetchrow("select * from quotes where id = $1", quote_id))
        if q["status"] not in ("draft", "sent"):
            raise PermissionError("Über dieses Angebot ist bereits entschieden.")
        # The job already has its contract. A second offer the customer can
        # never accept (one accepted quote per job) is worse than none: they
        # saw greyed-out buttons and no reason. More work is a Nachtrag; a
        # replacement means taking the first acceptance back.
        other = await con.fetchval(
            "select coalesce(quote_number, 'ohne Nummer') from quotes "
            "where job_id = (select job_id from quotes where id = $1) "
            "and status = 'accepted' and id <> $1 and id is distinct from $2 limit 1",
            quote_id, q["supersedes_id"])
        if other:
            raise PermissionError(MSG_JOB_HAS_CONTRACT.format(n=other))
        if q["supersedes_id"]:
            prev = await con.fetchval(
                "select status::text from quotes where id = $1 for update",
                q["supersedes_id"])
            if prev == "accepted":
                # The customer said yes to the version they had while this
                # one was being written. That is the contract now.
                raise PermissionError(
                    "Der Kunde hat die vorige Version bereits angenommen. "
                    "Änderungen bitte als Nachtrag erfassen.")
            await con.execute(
                "update quotes set status = 'superseded' where id = $1 "
                "and status in ('draft','sent','viewed','negotiating')",
                q["supersedes_id"])
        await con.execute(
            "update quotes set status = 'sent', sent_at = coalesce(sent_at, now()) "
            "where id = $1", quote_id)
        await con.execute("select assign_quote_number($1)", quote_id)
        out = await con.fetchrow("select * from quotes where id = $1", quote_id)
        await jobs_repo.lead_quoted(con, out["job_id"])
        # A new offer on a lost or expired job puts it back to 'quoted'.
        await jobs_repo.sync_quote_outcome(con, out["job_id"])
    return dict(out)


async def mark_viewed(quote_id: str) -> None:
    """Called from the customer portal. Time-to-first-view is one of the
    metrics the doc wants instrumented from day one."""
    await pg.execute(
        "update quotes set status = case when status = 'sent' then 'viewed' else status end, "
        "first_viewed_at = coalesce(first_viewed_at, now()), "
        "viewed_count = viewed_count + 1 where id = $1", quote_id)


# Pro side: what to do instead. Portal side: why the button is not there.
MSG_JOB_HAS_CONTRACT = (
    "Auf diesem Auftrag ist bereits Angebot {n} angenommen. Zusätzliche "
    "Arbeiten bitte als Nachtrag erfassen – oder die Annahme von {n} zuerst "
    "zurücknehmen, wenn dieses Angebot es ersetzen soll.")
# Two acceptances racing on one job, caught on the unique index: the winner's
# number is not known inside the aborted transaction.
MSG_JOB_HAS_CONTRACT_RACE = (
    "Auf diesem Auftrag wurde soeben ein anderes Angebot angenommen. "
    "Zusätzliche Arbeiten bitte als Nachtrag erfassen.")
MSG_PORTAL_HAS_CONTRACT = (
    "Für diesen Auftrag haben Sie bereits ein Angebot angenommen. Zusätzliche "
    "Leistungen bekommen Sie als Nachtrag zur Freigabe.")

STALE_QUOTE = ("Dieses Angebot wurde inzwischen geändert. Bitte die aktuelle "
               "Fassung prüfen und erneut entscheiden.")


class QuoteExpired(ValueError):
    """Accepting past `valid_until`. Carries the date for the message."""

    def __init__(self, valid_until):
        from services.decisions import msg_expired
        super().__init__(msg_expired(valid_until))
        self.valid_until = valid_until


async def accept(quote_id: str, *, pro_id: Optional[str] = None,
                 expected: Optional[dict] = None, options: Optional[list] = None,
                 alternatives: Optional[dict] = None,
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
            # A job that left 'quoted' only because its offers ran out is
            # not closed while this one is still open: put it right first.
            await jobs_repo.sync_quote_outcome(con, q["job_id"])
            job_status = await con.fetchval(
                "select status::text from jobs where id = $1 and deleted_at is null", q["job_id"])
            if job_status is None or job_status in CLOSED_JOB:
                raise ValueError(MSG_JOB_CLOSED)
            if q["status"] == "expired" or is_expired(q["valid_until"]):
                raise QuoteExpired(q["valid_until"] or date.today())
        if q["status"] in ("expired", "superseded", "rejected"):
            raise ValueError({
                "expired": "Dieses Angebot ist abgelaufen.",
                "superseded": STALE_QUOTE,
                "rejected": "Dieses Angebot wurde bereits abgelehnt.",
            }[q["status"]])

        if expected:
            # The customer accepts what was on their screen, or nothing. The
            # portal says which version and total it showed; if either is no
            # longer what the database holds, the offer changed underneath
            # them and a "yes" to the old one must not bind them to the new.
            if expected.get("version") is not None \
                    and int(expected["version"]) != int(q["version"]):
                raise ValueError(STALE_QUOTE)

        if options is not None:
            # The customer's choice of optional positions. Only optional
            # lines of this quote move; the totals follow from the
            # recalc_quote_totals trigger, so the accepted amount is the
            # server's sum, never the browser's. Rolled back with everything
            # else if the acceptance fails below.
            await con.execute(
                "update quote_lines set is_selected = (id::text = any($2::text[])) "
                "where quote_id = $1 and is_optional",
                quote_id, [str(o) for o in options])
            q = await con.fetchrow("select * from quotes where id = $1", quote_id)

        if alternatives:
            # The customer's pick of each Alternativposition group ("statt",
            # migration 088): one line of the group selected, the others not.
            # A group not named keeps its Grundposition.
            members = await con.fetch(
                "select id, alt_group from quote_lines "
                "where quote_id = $1 and alt_group is not null", quote_id)
            pick = quote_model.choose_alternatives([dict(m) for m in members], alternatives)
            for group, line_id in pick.items():
                await con.execute(
                    "update quote_lines set is_selected = (id::text = $3) "
                    "where quote_id = $1 and alt_group = $2", quote_id, group, line_id)
            q = await con.fetchrow("select * from quotes where id = $1", quote_id)

        if expected and expected.get("gross_total") is not None:
            # With options the page adds the lines up itself, the same way
            # the trigger does; a cent of float rounding is not a new offer.
            tol = 0.02 if (options is not None or alternatives) else 0.005
            if abs(float(expected["gross_total"]) - float(q["gross_total"])) > tol:
                raise ValueError(STALE_QUOTE)

        # One accepted quote per job (quotes_one_accepted_per_job). Checked
        # first so the answer is a sentence, not the unique index's 500.
        # Tiers of the same group are not "other": accepting one supersedes
        # the rest below.
        other = await con.fetchval(
            "select coalesce(quote_number, 'ohne Nummer') from quotes "
            "where job_id = $1 and status = 'accepted' and id <> $2 limit 1",
            q["job_id"], quote_id)
        if other:
            raise ValueError(MSG_PORTAL_HAS_CONTRACT if portal
                             else MSG_JOB_HAS_CONTRACT.format(n=other))
        try:
            accepted = await con.fetchrow(
                "update quotes set status = 'accepted', decided_at = now() "
                "where id = $1 returning *", quote_id)
        except asyncpg.UniqueViolationError:
            # Two acceptances racing on one job: the other one won.
            raise ValueError(MSG_PORTAL_HAS_CONTRACT if portal
                             else MSG_JOB_HAS_CONTRACT_RACE) from None
        # A quote accepted on the doorstep may never have been sent; it is a
        # contract now and needs its number all the same.
        await con.execute("select assign_quote_number($1)", quote_id)
        accepted = await con.fetchrow("select * from quotes where id = $1", quote_id)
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
        # A job that had left 'quoted' (every other offer lost or expired)
        # is back in it now, so the acceptance moves it on as usual.
        await jobs_repo.sync_quote_outcome(con, q["job_id"])
        await con.execute(
            ACCEPT_JOB_SQL, q["job_id"], q["gross_total"])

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


# The short reasons a business can give for a lost quote (migration 099,
# quotes_lost_reason_chk). The words are the frontend's (w2c_lost_*).
LOST_REASONS = ("price", "competitor", "timing", "no_reply", "scope", "other")


class QuoteAlreadyExpired(LookupError):
    """Marking lost (or declining) a quote that has passed its date: it is
    already decided by the calendar. A LookupError, so a caller that only
    knows "not decidable" still answers as before."""

    def __init__(self):
        super().__init__("Dieses Angebot ist bereits abgelaufen.")


async def reject(quote_id: str, reason: str = "", *, pro_id: Optional[str] = None,
                 make_evidence=None, lost_reason: Optional[str] = None,
                 lost_by: Optional[str] = None) -> dict:
    """Decide against a quote: declined by the customer (portal) or marked
    "verloren" by the business, with an optional short reason
    (LOST_REASONS) and free text. The job leaves 'quoted' when nothing else
    on it is still open (jobs.sync_quote_outcome), in the same transaction."""
    if lost_reason is not None and lost_reason not in LOST_REASONS:
        raise ValueError("Unknown reason")
    args: list[Any] = [quote_id, (reason or "").strip()[:500]]
    sets = "status = 'rejected', decided_at = now(), reject_reason = $2"
    if await jobs_repo.chain_ready():
        # Until migration 099 the columns do not exist: the decline still
        # works, only without the short reason and who marked it.
        args.extend([lost_reason, lost_by])
        sets += ", lost_reason = $3, lost_by = $4::uuid"
    scope = ""
    if pro_id:
        args.append(pro_id)
        scope = f" and pro_id = ${len(args)}"
    async with pg.transaction() as con:
        row = await con.fetchrow(
            f"update quotes set {sets} "
            f"where id = $1{scope} and status in ('sent','viewed','negotiating','draft') "
            f"returning *", *args)
        if not row:
            gone = await con.fetchval(
                "select status::text from quotes where id = $1 "
                "and ($2::uuid is null or pro_id = $2::uuid)", quote_id, pro_id)
            if gone == "expired":
                raise QuoteAlreadyExpired()
            raise LookupError("Quote not found or not in a rejectable state")
        if make_evidence:
            from services.decisions import record
            lines = await con.fetch(
                "select * from quote_lines where quote_id = $1 order by position", quote_id)
            await record(con, make_evidence(dict(row), [dict(l) for l in lines]))
        await jobs_repo.sync_quote_outcome(con, row["job_id"])
    return dict(row)


# The validity date of a quote opened again (reopen) or revised past its
# date. An offer brought back with the date it ran out on would be expired
# again on the next read: the business's own date ($2) when it gives one,
# else today plus as many days as the offer originally ran (its date minus
# the day it was sent or written), at least one. A date still ahead stays.
REOPEN_VALID_UNTIL_SQL = (
    "case when $2::date is not null then $2::date "
    "when valid_until is not null and valid_until < current_date "
    "then current_date + greatest(valid_until - coalesce(sent_at, created_at)::date, 1) "
    "else valid_until end")


def _check_future(valid_until: Optional[date]) -> None:
    if valid_until is not None and valid_until < date.today():
        raise ValueError("Das Gültigkeitsdatum des Angebots liegt in der Vergangenheit.")


async def reopen(quote_id: str, *, pro_id: Optional[str] = None,
                 valid_until: Optional[date] = None) -> dict:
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

    A quote whose date has passed gets a new one (REOPEN_VALID_UNTIL_SQL,
    or `valid_until` when the business gives it): reopened with the old
    date, it read expired again at once and its job stayed abgelaufen.

    What it refuses: reopening a quote whose job has moved past `accepted`.
    Once there is a booking, a timer or an invoice against the work, the
    acceptance is not just a status — undoing it would say the work was never
    agreed while somebody is out doing it. That case needs a Nachtrag or a
    cancellation, both of which are decisions with consequences of their own.
    """
    _check_future(valid_until)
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
            # A date is not work: scheduling an accepted job (or booking a
            # job ordered by phone) must not lock its quote.
            if job and job["status"] not in ("accepted", "scheduled", "quoted", "lead"):
                raise PermissionError(
                    "The work on this job has already started — reopening the "
                    "quote would say it was never agreed. Raise a Nachtrag or "
                    "cancel the job instead.")
            await con.execute(
                "update quotes set status = case when sent_at is null "
                "then 'draft'::quote_status else 'sent'::quote_status end "
                "where group_id = $1 and id <> $2 and status = 'superseded' "
                # Revisions share the group. A version that a later one
                # replaced stays replaced: bringing it back would put two
                # live versions of one offer in front of the customer.
                "and not exists (select 1 from quotes n where n.supersedes_id = quotes.id)",
                q["group_id"], quote_id)
            await con.execute(
                "update jobs set status = 'quoted', contract_amount = null "
                "where id = $1 and status in ('accepted','scheduled')", q["job_id"])
            keys = [r["key"] for r in await con.fetch(
                "delete from pro_rate_samples where quote_id = $1 returning key",
                quote_id)]
            for key in set(keys):
                await rates_repo.recompute(con, str(q["pro_id"]), key)

        lost = ", lost_reason = null, lost_by = null" if await jobs_repo.chain_ready() else ""
        row = await con.fetchrow(
            "update quotes set status = case when sent_at is null "
            "then 'draft'::quote_status else 'sent'::quote_status end, "
            f"decided_at = null, reject_reason = null{lost}, "
            f"valid_until = {REOPEN_VALID_UNTIL_SQL} "
            "where id = $1 returning *", quote_id, valid_until)
        # A lost or expired job comes back to 'quoted' with its offer open
        # again, and with a date that is still ahead (REOPEN_VALID_UNTIL_SQL).
        await jobs_repo.sync_quote_outcome(con, row["job_id"])

    if row["customer_id"]:
        await customers_repo.refresh_rollups(str(row["customer_id"]))
    return dict(row)


async def expire_stale(pro_id: Optional[str] = None) -> int:
    """Flip past-validity quotes to expired. Feeds the follow-up nudge.

    Their jobs then leave 'quoted' when nothing else on them is open
    (jobs.sync_quote_outcome): the whole business, or every business in
    the nightly run, so jobs left behind by earlier expiries move too."""
    sql = ("update quotes set status = 'expired' "
           "where status in ('sent','viewed','negotiating') "
           "and valid_until is not null and valid_until < current_date")
    args: list[Any] = []
    if pro_id:
        args.append(pro_id)
        sql += " and pro_id = $1"
    res = await pg.execute(sql, *args)
    n = int(res.split()[-1]) if res and res.split()[-1].isdigit() else 0
    await jobs_repo.sync_quote_outcomes(pro_id)
    return n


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
               -- Which country the phone number is from: "0151 …" is German
               -- for a Berlin customer and was sent to wa.me/43151….
               c.country as customer_country,
               -- Whether the job this quote won has been paid for. The
               -- dashboard funnel needs the last step to be a subset of the
               -- quotes above it; counting paid invoices instead let "paid"
               -- outgrow "won" whenever old work was settled this year.
               --
               -- Probed per row of the page (W3 performance): as an
               -- EXISTS beside the LIMIT the planner hashed every paid
               -- invoice on the platform (a sequential scan across all
               -- businesses) and JIT-compiled the plan, ~100 ms per list
               -- read for a large business; now ~5 ms.
               coalesce(jp.paid, false) as job_paid
          from (select q.* from quotes q where {clause}
                 order by q.created_at desc
                 limit ${len(args)-1} offset ${len(args)}) q
          left join customers c on c.id = q.customer_id and c.pro_id = q.pro_id
          left join jobs j on j.id = q.job_id and j.pro_id = q.pro_id
          left join lateral (
            select true as paid from invoices i
             where i.job_id = q.job_id and i.pro_id = q.pro_id
               and i.status <> 'draft' and i.cancelled_at is null
               and i.type <> 'storno'
               and i.payment_state = 'paid'
             limit 1) jp on true
         order by q.created_at desc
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
            "and quote_line_counts(is_optional, is_selected, alt_group, contingent) order by position", quote["id"])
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
    # A Nachtrag goes onto the invoice as a treatment, not a bare rate, so a
    # 7 % Nachtrag is booked as reduced rather than as "standard at 7 %".
    # One stored at a rate the pro's country does not have (the screens sent
    # 20 for German pros too) gets no treatment and resolves to the
    # country's standard rate.
    country = await pg.fetchval(
        "select invoice_country from pro_profiles where id = $1", pro_id) or "AT"
    rates = tax_rules.RATES.get(country.upper(), tax_rules.RATES["AT"])

    def _co_treatment(rate):
        if rate is None:
            return {}
        # "zero" too: change_order_rate keeps a requested 0 %, and without it
        # a Nachtrag the customer approved at 0 % was invoiced at standard.
        k = next((k for k in ("standard", "reduced", "reduced_alt", "zero")
                  if rates.get(k) == float(rate)), None)
        return {"tax_treatment": k} if k else {}

    # Wave E P02 (migration 089): a Nachtrag priced from the catalogue has
    # positions, and the invoice carries them with their kind (Arbeit and
    # Material apart, as § 35a needs). One without (all before 089, and every
    # one typed on the Billing tab) stays one line, as before.
    co_lines: dict[str, list] = {}
    if cos:
        for r in await pg.fetch(
                "select * from change_order_lines where change_order_id = any($1::uuid[]) "
                "order by position", [str(co["id"]) for co in cos]):
            co_lines.setdefault(str(r["change_order_id"]), []).append(r)
    for co in cos:
        parts = co_lines.get(str(co["id"]))
        if parts:
            for p in parts:
                lines.append({
                    "position": len(lines) + 1,
                    "kind": p["kind"],
                    "description": f"Nachtrag {co['title']}: {p['description']}",
                    # Verschnitt folded into the quantity, as for quote lines.
                    "qty": float(p["qty"]) * (1 + float(p["waste_factor"] or 0)),
                    "unit": p["unit"],
                    "unit_price": p["unit_price"],
                    "discount_pct": p["discount_pct"],
                    **_co_treatment(co["vat_rate"]),
                    "source_change_order_id": str(co["id"]),
                })
            continue
        lines.append({
            "position": len(lines) + 1,
            "kind": co["kind"],
            "description": f"Nachtrag: {co['title']}",
            "qty": 1,
            "unit": "Stk",
            "unit_price": co["net_amount"],
            **_co_treatment(co["vat_rate"]),
            "source_change_order_id": str(co["id"]),
        })
    return lines


async def with_document_discount(pro_id: str, job_id: str,
                                 lines: list[dict]) -> tuple[list[dict], float]:
    """The lines and the document discount an invoice for the job starts with.

    The quote's discount is for the quote, not for a Nachtrag agreed later:
    the job page and an Abschlag count a Nachtrag in full. With a Nachtrag on
    the invoice the discount therefore goes onto the quote's lines."""
    pct = await accepted_discount_pct(pro_id, job_id)
    if pct and any(l.get("source_change_order_id") for l in lines):
        return quote_model.fold_document_discount(lines, pct), 0.0
    return lines, pct


async def accepted_skonto(pro_id: str, job_id: str) -> dict:
    """The accepted quote's Skonto (migration 088), for the invoice draft."""
    row = await pg.fetchrow(
        "select skonto_pct, skonto_days from quotes "
        " where job_id = $1 and pro_id = $2 and status = 'accepted'", job_id, pro_id)
    if not row or row["skonto_pct"] is None or row["skonto_days"] is None:
        return {}
    return {"skonto_pct": row["skonto_pct"], "skonto_days": row["skonto_days"]}


async def accepted_discount_pct(pro_id: str, job_id: str) -> float:
    """The accepted quote's document discount, 0 when there is none."""
    row = await pg.fetchrow(
        "select discount_pct from quotes "
        " where job_id = $1 and pro_id = $2 and status = 'accepted'", job_id, pro_id)
    return float((row or {}).get("discount_pct") or 0)


def _local_date(ts):
    """A timestamptz as the calendar day in Austria/Germany. Taking .date()
    of the UTC value moves late-evening work onto the next day."""
    if ts is None:
        return None
    from zoneinfo import ZoneInfo
    return ts.astimezone(ZoneInfo("Europe/Vienna")).date() if ts.tzinfo else ts.date()


async def _open_draft(pro_id: str, job_id: str, invoice_type: str) -> Optional[dict]:
    return await pg.fetchrow(
        "select id from invoices where pro_id = $1 and job_id = $2 "
        "and type = $3::invoice_type and status = 'draft' "
        "order by created_at desc limit 1", pro_id, job_id, invoice_type)


async def _invoice_type_for(job_id: str, invoice_type: str) -> tuple[str, bool]:
    """The type a draft asked for on this job really gets, and whether the
    contract is already on a live full or final invoice."""
    live = {r["type"] for r in await pg.fetch(
        "select distinct type::text as type from invoices where job_id = $1 "
        "and status <> 'draft' and cancelled_at is null and type <> 'storno'", job_id)}
    settled = bool(live & {"standard", "schluss"})
    if invoice_type == "standard" and "abschlag" in live and not settled:
        invoice_type = "schluss"
    if invoice_type == "schluss" and settled:
        # The contract is already on a final or full invoice. What is left —
        # a Nachtrag approved afterwards — is billed on its own, and must not
        # deduct the Abschläge a second time.
        invoice_type = "standard"
    return invoice_type, settled


@asynccontextmanager
async def one_draft_at_a_time(job_id: str) -> AsyncIterator[None]:
    """Around "is there an open draft?" and making one.

    Two taps on "Fertig" that reached the server together both found none
    and both made one. An advisory lock, not a row lock: a malformed id must
    still get its own answer. Taken before the plan's lock everywhere, so
    the two cannot block each other."""
    async with pg.bound_transaction():
        await pg.execute("select pg_advisory_xact_lock(hashtext($1))", f"job-draft:{job_id}")
        yield


async def open_draft_id(pro_id: str, job_id: str, invoice_type: str = "standard") -> Optional[str]:
    """The open draft draft_invoice_from_job would hand back, if any."""
    resolved, _ = await _invoice_type_for(job_id, invoice_type)
    row = await _open_draft(pro_id, job_id, resolved)
    if not row and resolved == "schluss":
        row = await _open_draft(pro_id, job_id, "standard")
    return str(row["id"]) if row else None


async def catch_up_draft(job_id: str, change_order_id: Optional[str] = None) -> None:
    """Keep the job's open full or final draft true to the job.

    "Fertig melden" draws up a plain draft. When an Abschlag was issued after
    that, the draft could no longer be issued (issue() asks for a
    Schlussrechnung) and no button made one; when a Nachtrag was approved
    after it, the draft did not have it. So:

    · a plain draft becomes the Schlussrechnung once an Abschlag is live, and
      deducts it;
    · `change_order_id`, just approved, is added as positions. Only at that
      moment: a position the pro has taken off the draft stays off.
    """
    from repositories import invoices as invoices_repo
    kind, _ = await _invoice_type_for(job_id, "standard")
    drafts = await pg.fetch(
        "select id, pro_id, customer_id, type::text as type from invoices "
        "where job_id = $1 and status = 'draft' and type in ('standard', 'schluss') "
        "order by created_at desc", job_id)
    if not drafts:
        return
    draft = next((d for d in drafts if d["type"] == "schluss"), drafts[0])
    lines: list[dict] = []
    if change_order_id:
        co = str(change_order_id)
        lines = [l for l in await to_invoice_lines(str(draft["pro_id"]), job_id)
                 if l.get("source_change_order_id") == co]
    ctx = await invoices_repo._tax_context(
        str(draft["pro_id"]), str(draft["customer_id"]) if draft["customer_id"] else None)
    async with pg.transaction() as con:
        # The draft may have been issued or deleted meanwhile.
        if not await con.fetchval(
                "select 1 from invoices where id = $1 and status = 'draft' for update", draft["id"]):
            return
        if kind == "schluss" and draft["type"] == "standard":
            await con.execute("update invoices set type = 'schluss' where id = $1", draft["id"])
        if lines and not await con.fetchval(
                "select 1 from invoice_lines l join invoices i on i.id = l.invoice_id "
                "where i.job_id = $1 and l.source_change_order_id = $2 and i.cancelled_at is null "
                "and i.type <> 'storno' limit 1", job_id, str(change_order_id)):
            # The draft's document discount is for what was on it so far, not
            # for the Nachtrag: it moves onto those lines.
            pct = await con.fetchval("select discount_pct from invoices where id = $1", draft["id"])
            if pct:
                before = [dict(l) for l in await con.fetch(
                    "select id, description, qty, unit, unit_price, discount_pct, "
                    "source_change_order_id from invoice_lines where invoice_id = $1", draft["id"])]
                for l in quote_model.fold_document_discount(before, pct):
                    await con.execute(
                        "update invoice_lines set description = $2, qty = $3, unit = $4, "
                        "unit_price = $5, discount_pct = $6 where id = $1",
                        l["id"], l["description"], l["qty"], l["unit"], l["unit_price"],
                        l["discount_pct"])
                await con.execute("update invoices set discount_pct = 0 where id = $1", draft["id"])
            last = int(await con.fetchval(
                "select coalesce(max(position), 0) from invoice_lines where invoice_id = $1",
                draft["id"]) or 0)
            for i, l in enumerate(lines, start=last + 1):
                l["position"] = i
            await invoices_repo._insert_lines(con, str(draft["id"]), lines, ctx)


async def open_draft_for_job(pro_id: str, job_id: str, invoice_type: str) -> bool:
    """Whether draft_invoice_from_job would hand back an open draft rather
    than make a new one (the plan counts only new Rechnungen)."""
    if invoice_type == "abschlag":
        return False
    try:
        return bool(await open_draft_id(pro_id, job_id, invoice_type))
    except Exception:  # noqa: BLE001 — a malformed id: the draft route answers it
        return False


async def recurring_contract_of(pro_id: str, job: dict) -> Optional[dict]:
    if not job.get("recurring_contract_id"):
        return None
    return await pg.fetchrow(
        "select * from recurring_contracts where id = $1 and pro_id = $2",
        job["recurring_contract_id"], pro_id)


async def recurring_visit_line(pro_id: str, job: dict) -> Optional[dict]:
    """The invoice position for one visit of a per-visit contract, or None.

    price_per_visit is taken as the net price, like every other price in the
    editor. A visit that falls under monthly or quarterly billing gets no line
    here: it is billed with its period, and a line per visit would bill it
    twice.
    """
    contract = await recurring_contract_of(pro_id, job)
    if not contract or contract["price_per_visit"] is None:
        return None
    visit = job.get("visit_date")
    # What counted on the day of the visit, not what the contract says now.
    from repositories import period_billing
    if await period_billing.visit_mode(contract, visit) != "per_visit":
        return None
    label = contract["title"]
    if visit:
        label = f"{label} – Termin vom {visit.strftime('%d.%m.%Y')}"
    return {"position": 1, "kind": "labor", "description": label[:300],
            "qty": 1, "unit": "pauschal", "unit_price": contract["price_per_visit"]}


async def draft_invoice_from_job(pro_id: str, job_id: str, *,
                                 invoice_type: str = "standard") -> dict:
    """Build a draft invoice pre-filled from the accepted quote + Nachträge.

    This is the link the doc calls the product. The marketplace build could
    only manage `{title} — {category}`, qty 1, unit_net = the whole total,
    because its quotes had no lines to inherit.

    Three things it no longer does:

    · Draw up a second draft. If this job already has one of this type, that
      one is returned — "Weiter bearbeiten" used to land here and pile up a
      fresh duplicate every time.
    · Refuse a job with no quote. A phone job agreed on a handshake still has
      to be billed; it gets an empty draft and the pro types the positions.
    · Bill the whole contract again after Abschläge. A plain invoice asked for
      on a job with live Abschlagsrechnungen becomes the Schlussrechnung,
      which deducts them at issue.
    """
    from repositories import invoices as invoices_repo

    job = await pg.fetchrow(
        "select * from jobs where id = $1 and pro_id = $2 and deleted_at is null",
        job_id, pro_id)
    if not job:
        raise LookupError("Job not found")

    if invoice_type == "abschlag":
        # An Abschlag is a share of the contract, not the contract: inheriting
        # every position here billed the full amount under the Abschlag title.
        raise ValueError(
            "Eine Abschlagsrechnung wird über einen Betrag oder Prozentsatz "
            "erstellt, nicht aus allen Positionen.")
    invoice_type, settled = await _invoice_type_for(job_id, invoice_type)

    existing = await _open_draft(pro_id, job_id, invoice_type)
    if not existing and invoice_type == "schluss":
        # Left over from before the first Abschlag (see catch_up_draft).
        await catch_up_draft(job_id)
        existing = await _open_draft(pro_id, job_id, invoice_type)
    if existing:
        return await invoices_repo.get(pro_id, str(existing["id"]))

    lines = await to_invoice_lines(pro_id, job_id)
    if settled:
        # Only what is not billed yet: the accepted quote is already on the
        # live invoice, so inheriting it again would bill the contract twice.
        lines = [l for l in lines if l.get("source_change_order_id")]
        for i, l in enumerate(lines, start=1):
            l["position"] = i
    else:
        # Wave E P02 (calc_tool-07): a Regie quote is billed by the hours
        # actually worked, from the job's time log.
        lines = await _regie_from_time_log(pro_id, job_id, lines)

    # A visit from a Wartungsvertrag billed per visit: the contract's price is
    # the position. It was read by no code, so a completed visit produced an
    # empty draft and the agreed fee had to be typed in by hand every time.
    if not lines and job.get("recurring_contract_id"):
        visit_line = await recurring_visit_line(pro_id, job)
        if visit_line:
            lines = [visit_line]

    # The work dates only, as a prefill the pro confirms in the editor.
    # `created_at` is when the customer first called, which was printed as
    # the Leistungsdatum and decided the VAT period; with no work date the
    # field stays empty and issue() asks for it.
    start = _local_date(job.get("started_at") or job.get("scheduled_start"))
    end = _local_date(job.get("completed_at") or job.get("scheduled_end"))
    if start and end and end < start:
        end = None

    # The accepted quote's document discount comes with it. Without this the
    # customer was billed the undiscounted total of the offer they signed.
    #
    # Nachträge are not flipped to `invoiced` here any more: that happens at
    # issue, so a draft that is abandoned or deleted does not take them with it.
    doc_pct = None
    if lines and not settled:
        lines, doc_pct = await with_document_discount(pro_id, job_id, lines)
    inv = await invoices_repo.create_draft(
        pro_id, job_id=job_id, customer_id=str(job["customer_id"]) if job["customer_id"] else None,
        invoice_type=invoice_type, lines=lines,
        discount_pct=doc_pct,
        service_date_start=start, service_date_end=end,
        # The Skonto the customer was offered comes with it (calc_tool-11).
        **(await accepted_skonto(pro_id, job_id) if lines and not settled else {}),
    )
    return await invoices_repo.get(pro_id, str(inv["id"]))


KIND_LABELS = {"labor": "Arbeitsleistung", "material": "Material",
               "travel": "Anfahrt", "other": "Sonstiges"}


def _de(v) -> str:
    """1234.5 → "1.234,50", for sentences a German pro reads."""
    return f"{float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _de_num(v) -> str:
    """30 → "30", 33.33 → "33,33": a percentage without trailing zeros."""
    return f"{float(v):.2f}".rstrip("0").rstrip(".").replace(".", ",")


async def _regie_from_time_log(pro_id: str, job_id: str, lines: list[dict]) -> list[dict]:
    """The invoice lines of a job whose accepted quote is in Regie mode, with
    the quote's estimated hours replaced by the billable hours of the job's
    time log (quote_model.regie_invoice_lines). Any other job: unchanged."""
    mode = await pg.fetchval(
        "select pricing_mode from quotes where job_id = $1 and pro_id = $2 "
        "and status = 'accepted'", job_id, pro_id)
    if mode != "regie" or not lines:
        return lines
    row = await pg.fetchrow(
        "select coalesce(sum(seconds), 0) as s, min(started_at) as a, max(stopped_at) as b "
        "from job_time_logs where job_id = $1 and billable", job_id)
    if not row or not row["s"]:
        return lines
    a, b = _local_date(row["a"]), _local_date(row["b"])
    span = None
    if a and b:
        span = a.strftime("%d.%m.%Y") if a == b else f"{a.strftime('%d.%m.')}–{b.strftime('%d.%m.%Y')}"
    return quote_model.regie_invoice_lines(lines, int(row["s"]) / 3600, span)


async def payment_plan_for_job(pro_id: str, job_id: str) -> dict:
    """The accepted quote's Zahlungsplan (migration 088) with its amounts, for
    the Abschlag form (calc_tool-12): each instalment, what it comes to gross
    and whether it has been billed. The Abschläge are matched to the plan in
    order: with two issued Abschlagsrechnungen the first two Abschlag
    instalments count as billed. The instalment due "nach Abnahme" is the
    Schlussrechnung and is never drafted as an Abschlag."""
    job = await pg.fetchrow(
        "select id from jobs where id = $1 and pro_id = $2 and deleted_at is null",
        job_id, pro_id)
    if not job:
        raise LookupError("Job not found")
    q = await pg.fetchrow(
        "select id, quote_number, gross_total, payment_plan, consumer_building_contract "
        "from quotes where job_id = $1 and pro_id = $2 and status = 'accepted'",
        job_id, pro_id)
    if not q:
        return {"quote_id": None, "steps": []}
    q = _decode(dict(q))
    plan = q.get("payment_plan") or []
    issued = int(await pg.fetchval(
        "select count(*) from invoices where job_id = $1 and type = 'abschlag' "
        "and status <> 'draft' and cancelled_at is null", job_id) or 0)
    rows = quote_model.plan_rows(q)
    steps, k = [], 0
    for i, (p, (_lbl, when, amt)) in enumerate(zip(plan, rows), start=1):
        final = p.get("due") == "acceptance"
        if not final:
            k += 1
        steps.append({"step": i, "label": p.get("label"), "pct": p.get("pct"),
                      "due": p.get("due"), "due_label": when, "gross": amt,
                      "final": final, "billed": (not final) and k <= issued})
    return {"quote_id": str(q["id"]), "quote_number": q.get("quote_number"),
            "steps": steps}


async def draft_abschlag_from_job(pro_id: str, job_id: str, *,
                                  percent: Optional[float] = None,
                                  amount_gross: Optional[float] = None,
                                  plan_step: Optional[int] = None) -> dict:
    """An Abschlagsrechnung for a share of the contract.

    The share is taken from every part of the accepted quote in proportion —
    grouped by kind, treatment and VAT rate — so the Abschlag carries the same
    VAT split and the same §35a labour/material split as the contract it is a
    part of. A mixed 20 %/10 % contract billed as one 20 % Abschlag line would
    overstate the tax, and the Schlussrechnung would then deduct the wrong
    amount per rate.

    Approved Nachträge belong to the contract sum, as on the job page, and the
    Schlussrechnung bills them. An instalment of the Zahlungsplan is a share of
    the quote alone: that is what the customer was told it comes to.

    Without an accepted quote (a phone job) there is nothing to split, so only
    an amount is accepted and it is billed at the business's standard rate.
    """
    from decimal import Decimal, ROUND_HALF_UP
    from repositories import invoices as invoices_repo

    cent = Decimal("0.01")

    def money(v: Decimal) -> Decimal:
        return v.quantize(cent, rounding=ROUND_HALF_UP)

    job = await pg.fetchrow(
        "select * from jobs where id = $1 and pro_id = $2 and deleted_at is null",
        job_id, pro_id)
    if not job:
        raise LookupError("Job not found")
    # Wave E P02 (calc_tool-12): an instalment of the accepted quote's
    # Zahlungsplan, at its share and under its name.
    plan_label = None
    if plan_step is not None:
        if percent is not None or amount_gross is not None:
            raise ValueError("Bitte entweder eine Rate des Zahlungsplans oder einen "
                             "Prozentsatz bzw. Betrag angeben.")
        steps = (await payment_plan_for_job(pro_id, job_id))["steps"]
        step = next((s for s in steps if s["step"] == plan_step), None)
        if not step:
            raise ValueError("Diese Rate gibt es im Zahlungsplan des Angebots nicht.")
        if step["final"]:
            raise ValueError("Die Rate nach Abnahme ist die Schlussrechnung, keine "
                             "Abschlagsrechnung.")
        percent = float(step["pct"])
        plan_label = str(step["label"] or "").strip() or None
    if (percent is None) == (amount_gross is None):
        raise ValueError("Bitte entweder einen Prozentsatz oder einen Betrag angeben.")

    types = {r["type"] for r in await pg.fetch(
        "select distinct type::text as type from invoices where job_id = $1 "
        "and status <> 'draft' and cancelled_at is null", job_id)}
    if types & {"standard", "schluss"}:
        raise ValueError(
            "Dieser Auftrag ist bereits vollständig abgerechnet. Eine "
            "Abschlagsrechnung ist nicht mehr möglich.")
    if await _open_draft(pro_id, job_id, "abschlag"):
        raise PermissionError(
            "Es gibt bereits einen Entwurf einer Abschlagsrechnung für diesen "
            "Auftrag. Bitte zuerst ausstellen oder löschen.")

    quote = await pg.fetchrow(
        "select id, quote_number, discount_pct from quotes "
        "where job_id = $1 and pro_id = $2 and status = 'accepted'", job_id, pro_id)
    groups: dict[tuple, dict[str, Decimal]] = {}
    if quote:
        keep = Decimal(1) - Decimal(str(quote["discount_pct"] or 0)) / Decimal(100)
        home = await pg.fetchval("select invoice_country from pro_profiles where id = $1", pro_id)
        for l in await pg.fetch(
                "select kind::text as kind, tax_treatment::text as tax_treatment, "
                "vat_rate, net_amount from quote_lines where quote_id = $1 "
                "and quote_line_counts(is_optional, is_selected, alt_group, contingent)", quote["id"]):
            key = (l["kind"], l["tax_treatment"],
                   Decimal(str(tax_rules.line_rate(l["tax_treatment"], l["vat_rate"], home))))
            g = groups.setdefault(key, {"net": Decimal(0)})
            g["net"] += money(Decimal(str(l["net_amount"])) * keep)
    quote_groups = {k: dict(g) for k, g in groups.items() if g["net"] > 0}
    changes = 0
    if quote_groups:
        ctx = await invoices_repo._tax_context(
            pro_id, str(job["customer_id"]) if job["customer_id"] else None)
        # A quote wholly under reverse charge: its Nachträge are the same work.
        only_rc = {k[1] for k in quote_groups} == {"reverse_charge_13b"}
        cos = set()
        for l in await to_invoice_lines(pro_id, job_id):
            if not l.get("source_change_order_id"):
                continue
            cos.add(l["source_change_order_id"])
            treatment = tax_rules.resolve_treatment(
                ctx, requested="reverse_charge_13b" if only_rc else l.get("tax_treatment"))
            key = (l["kind"], treatment,
                   Decimal(str(tax_rules.line_rate(treatment, None, ctx.supplier_country))))
            net = money(Decimal(str(l["qty"])) * Decimal(str(l["unit_price"]))
                        * (1 - Decimal(str(l.get("discount_pct") or 0)) / 100))
            groups.setdefault(key, {"net": Decimal(0)})["net"] += net
        changes = len(cos)
    groups = {k: g for k, g in groups.items() if g["net"] > 0}

    already = Decimal(str(await pg.fetchval(
        "select coalesce(sum(gross_total), 0) from invoices where job_id = $1 "
        "and type = 'abschlag' and status <> 'draft' and cancelled_at is null",
        job_id) or 0))
    n = int(await pg.fetchval(
        "select count(*) from invoices where job_id = $1 and type = 'abschlag' "
        "and status <> 'draft' and cancelled_at is null", job_id) or 0) + 1

    if groups:
        def gross_of(gs):
            return sum((money(g["net"]) + money(g["net"] * k[2] / 100)
                        for k, g in gs.items()), Decimal(0))

        contract_gross = gross_of(groups)
        if plan_step is not None:
            groups, changes = quote_groups, 0
        base_gross = gross_of(groups)
        if percent is not None:
            share = Decimal(str(percent)) / Decimal(100)
        else:
            share = Decimal(str(amount_gross)) / base_gross
        if share <= 0:
            raise ValueError("Der Abschlag muss größer als 0 sein.")
        wanted = money(base_gross * share)
        if already + wanted > contract_gross + cent:
            raise ValueError(
                f"Der Abschlag übersteigt die offene Auftragssumme. Bereits "
                f"abgerechnet: {_de(already)} € von {_de(contract_gross)} € brutto.")
        pct_txt = _de_num(share * 100)
        ref = f" lt. Angebot {quote['quote_number']}" if quote["quote_number"] else ""
        if changes:
            ref += " inkl. Nachtrag" if changes == 1 else " inkl. Nachträgen"
        multi = len(groups) > 1
        lines = []
        for i, ((kind, treatment, rate), g) in enumerate(sorted(
                groups.items(), key=lambda kv: (-kv[0][2], kv[0][0])), start=1):
            desc = f"{n}. Abschlag: {pct_txt} % der Auftragssumme{ref}"
            if plan_label:
                desc = f"{n}. Abschlag ({plan_label}): {pct_txt} % der Auftragssumme{ref}, lt. Zahlungsplan"
            if multi:
                desc += f" – {KIND_LABELS.get(kind, kind)}, {_de_num(rate)} % USt"
            lines.append({
                "position": i, "kind": kind, "description": desc[:300],
                "qty": 1, "unit": "psch",
                "unit_price": money(g["net"] * share),
                "tax_treatment": treatment, "vat_rate": rate,
            })
    else:
        if amount_gross is None:
            raise ValueError(
                "Ohne angenommenes Angebot gibt es keine Auftragssumme — bitte "
                "den Abschlag als Betrag angeben.")
        ctx = await invoices_repo._tax_context(
            pro_id, str(job["customer_id"]) if job["customer_id"] else None)
        treatment = tax_rules.resolve_treatment(ctx)
        rate = Decimal(str(tax_rules.vat_rate(treatment, ctx.supplier_country)))
        lines = [{
            "position": 1, "kind": "other",
            "description": f"{n}. Abschlag",
            "qty": 1, "unit": "psch",
            "unit_price": money(Decimal(str(amount_gross)) / (1 + rate / 100)),
            "tax_treatment": treatment, "vat_rate": rate,
        }]

    inv = await invoices_repo.create_draft(
        pro_id, job_id=job_id,
        customer_id=str(job["customer_id"]) if job["customer_id"] else None,
        invoice_type="abschlag", lines=lines,
        service_date_start=job.get("started_at") or job.get("created_at"),
    )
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
            # The same one-contract-per-job rule as accept(): without this
            # check the unique index answered "Annehmen + Auftrag" with a 500.
            other = await con.fetchval(
                "select coalesce(quote_number, 'ohne Nummer') from quotes "
                "where job_id = $1 and status = 'accepted' and id <> $2 limit 1",
                q["job_id"], quote_id)
            if other:
                raise ValueError(MSG_JOB_HAS_CONTRACT.format(n=other))
            try:
                await con.execute(
                    "update quotes set status = 'accepted', decided_at = now() where id = $1",
                    quote_id)
            except asyncpg.UniqueViolationError:
                raise ValueError(MSG_JOB_HAS_CONTRACT_RACE) from None
            await con.execute("select assign_quote_number($1)", quote_id)
            await con.execute(
                "update quotes set status = 'superseded' "
                "where group_id = $1 and id <> $2 and status not in ('accepted','superseded')",
                q["group_id"], quote_id)
            # As in accept(): a job that left 'quoted' because its offers
            # were lost or ran out is back in it now that one is accepted,
            # so ACCEPT_JOB_SQL (which moves only lead/quoted) moves it on.
            await jobs_repo.sync_quote_outcome(con, q["job_id"])
            await con.execute(
                ACCEPT_JOB_SQL, q["job_id"], q["gross_total"])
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
