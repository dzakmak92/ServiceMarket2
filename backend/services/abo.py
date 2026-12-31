"""The Abo: what was agreed with a business about its plan (migration 110).

A record, not a contract document: plan, net price per month, rhythm, start,
minimum term, notice, cancellation and end, with the history of plan and
price in billing_terms.

One source of truth for access: pro_profiles.plan / plan_status (098), read
by services/plans.py. The Abo never decides access on its own; `sync` writes
it there in two cases only:

* the Abo covers today and its plan is not the active one: activated,
* the agreed end is over: the plan is ended.

An unpaid invoice does nothing here. What should happen then is the owner's
open decision.

The invoices are drafted by repositories/period_billing.py in the owner's
own business account (`issuer`): the profile of the ServiceMarket admin
account. Its name, address, bank account and Kleinunternehmer flag come from
that profile, never from code.
"""
from __future__ import annotations

import logging
from datetime import date
from decimal import Decimal
from typing import Optional


import auth
from db import pg
from repositories import period_billing as billing
from services import local_time, period_billing as rules, plan_catalog, plan_desk, tax_rules

log = logging.getLogger(__name__)


# ── who invoices ───────────────────────────────────────────────────────

# The operator's account counts only with a confirmed address, as for the
# admin rights (auth.py): registration does not check the mailbox, so anybody
# could otherwise register it and receive every business's data.
ISSUER_FROM = ("from pro_profiles p join users u on u.id = p.user_id "
               "where lower(u.email::text) = $1 and u.deleted_at is null and u.is_email_verified")


async def issuer_id() -> Optional[str]:
    return await pg.fetchval(f"select p.id::text {ISSUER_FROM}", auth.OWNER_ADMIN_EMAIL.lower())


async def issuer_small_business() -> bool:
    try:
        return bool(await pg.fetchval(
            f"select p.is_kleinunternehmer {ISSUER_FROM}",
            auth.OWNER_ADMIN_EMAIL.lower()))
    except Exception:  # noqa: BLE001 — a wording, never a reason to fail the page
        log.exception("abo: issuer lookup failed")
        return False


# tax_rules.MISSING_LABELS speaks to the business itself; the admin reads
# about the operator's account.
ISSUER_DE = {
    "supplier_name": "der Firmenname",
    "supplier_address": "die Geschäftsadresse (Straße, PLZ, Ort)",
    "supplier_vat_id": "die UID-Nummer (als Kleinunternehmer ohne UID: „Kleinunternehmer“ ankreuzen "
                       "und die Steuernummer eintragen)",
    "supplier_tax_id": "die USt-IdNr. oder Steuernummer",
}


async def issuer() -> dict:
    """The invoicing business and what it still lacks, as codes: `profile`
    (the account has no business profile) or the invoice fields of
    tax_rules.MISSING_LABELS plus `supplier_bank`."""
    p = await pg.fetchrow(
        f"select p.*, p.id::text as pid, u.name {ISSUER_FROM}", auth.OWNER_ADMIN_EMAIL.lower())
    if not p:
        return {"ready": False, "missing": [{
            "code": "profile",
            "de": "ein Betriebsprofil im Konto des Betreibers, mit bestätigter E-Mail-Adresse",
            "en": "a business profile in the operator's account, with a confirmed e-mail address"}],
            "name": None, "small_business": False}
    codes = [c for c in tax_rules.missing_for_issue(
        country=p["invoice_country"] or "AT", is_kleinunternehmer=bool(p["is_kleinunternehmer"]),
        pro=p, customer={"name": "x", "address": "x", "postal_code": "x", "city": "x"},
        service_date_start=date.min, line_count=1) if c.startswith("supplier_")]
    missing = [{"code": c, "de": ISSUER_DE.get(c, tax_rules.MISSING_LABELS[c][0]),
                "en": tax_rules.MISSING_LABELS[c][1]} for c in codes]
    if not (p["bank_iban"] or "").strip():
        missing.append({"code": "supplier_bank", "de": "die Bankverbindung (IBAN)",
                        "en": "the bank account (IBAN)"})
    return {"ready": not missing, "missing": missing, "name": p["business_name"],
            "small_business": bool(p["is_kleinunternehmer"])}


async def today() -> date:
    pid = await issuer_id()
    return local_time.today(await billing.country_of(pid))


async def ensure_customer(abo_id: str, issuer_pro: str, tenant_id: str) -> str:
    """The business as a customer of the issuing one: the stored link, else
    a business customer with the same UID and the business's own confirmed
    login address, else a new one from its profile. The UID alone is what the
    business typed itself: it could name another company, and the invoice
    would go there. A second customer entry does no harm.
    Runs in the transaction that locks the Abo."""
    have = await pg.fetchval(
        "select c.id::text from abo_subscriptions a join customers c on c.id = a.customer_id "
        "where a.id = $1 and c.pro_id = $2 and c.deleted_at is null", abo_id, issuer_pro)
    if have:
        return have
    t = await pg.fetchrow(
        "select p.business_name, p.business_address, p.business_postal_code, p.business_city, "
        "coalesce(nullif(p.business_country, ''), nullif(p.invoice_country, ''), 'AT') as country, "
        "p.vat_id, p.contact_person, u.name, u.email::text as email, u.phone, u.is_email_verified "
        "from pro_profiles p join users u on u.id = p.user_id where p.id = $1", tenant_id)
    if not t:
        raise LookupError("Betrieb nicht gefunden")
    uid = "".join((t["vat_id"] or "").split()).upper()
    found = await pg.fetchval(
        "select id::text from customers where pro_id = $1 and deleted_at is null and type = 'business' "
        "and upper(replace(coalesce(vat_id, ''), ' ', '')) = $2 "
        "and lower(trim(coalesce(email::text, ''))) = lower($3) order by created_at limit 1",
        issuer_pro, uid, t["email"]) if uid and t["email"] and t["is_email_verified"] else None
    if not found:
        name = t["contact_person"] or t["name"] or t["business_name"] or "—"
        found = await pg.fetchval(
            "insert into customers (pro_id, type, name, company_name, email, phone, address, "
            "postal_code, city, country, vat_id) values ($1, 'business', $2, $3, $4, $5, $6, $7, $8, "
            "$9, $10) returning id::text", issuer_pro, name, t["business_name"], t["email"], t["phone"],
            t["business_address"], t["business_postal_code"], t["business_city"],
            t["country"].upper(), t["vat_id"] or None)
    await pg.execute("update abo_subscriptions set customer_id = $2 where id = $1", abo_id, found)
    return found


# ── reading ────────────────────────────────────────────────────────────

async def _latest(pro_id: str, *, lock: bool = False) -> Optional[dict]:
    """The Abo that matters: the running or coming one, else the last."""
    return await pg.fetchrow(
        "select id::text as id, pro_id::text as pro_id, starts_on, billing_from, min_term_months, "
        "notice_months, cancelled_on, ends_on, end_applied_at, created_at from abo_subscriptions "
        "where pro_id::text = $1 order by starts_on desc, created_at desc limit 1"
        + (" for update" if lock else ""), pro_id)


async def current_plan(pro_id: str) -> Optional[str]:
    """The plan agreed for today, or None without a running Abo."""
    if not await billing.ready():
        return None
    a = await _latest(pro_id)
    day = await today()
    if not a or a["starts_on"] > day or a["end_applied_at"] or (a["ends_on"] and a["ends_on"] < day):
        return None
    t = rules.term_at(await billing.terms_of("abo", a["id"]), day)
    return t.plan if t else None


async def short_states(pro_ids: list[str]) -> dict[str, dict]:
    """For the admin's list: price and end of each business's latest Abo."""
    if not pro_ids or not await billing.ready():
        return {}
    rows = await pg.fetch(
        "select distinct on (a.pro_id) a.pro_id::text as pro_id, a.starts_on, a.ends_on, "
        "a.end_applied_at is not null as ended, t.price_month, t.billing from abo_subscriptions a "
        "left join lateral (select price_month, billing from billing_terms t where t.abo_id = a.id "
        "order by (t.valid_from <= current_date) desc, "
        "case when t.valid_from <= current_date then t.valid_from end desc, t.valid_from limit 1) t on true "
        "where a.pro_id = any($1::uuid[]) order by a.pro_id, a.starts_on desc, a.created_at desc", pro_ids)
    return {r["pro_id"]: billing.as_json({k: r[k] for k in ("starts_on", "ends_on", "ended", "price_month", "billing")})
            for r in rows}


async def view(pro_id: str, *, admin: bool) -> Optional[dict]:
    """The Abo as a screen shows it. The business sees what was agreed; the
    billing (drafts, issuer) is the admin's."""
    a = await _latest(pro_id)
    if not a:
        return None
    day = await today()
    names = plan_catalog.names(await plan_catalog.items())
    rows = await billing.term_rows("abo", a["id"])
    terms = [{"id": r["id"], "valid_from": r["valid_from"], "plan": r["plan"],
              "plan_name": names.get(r["plan"], r["plan"]), "price_month": r["price_month"],
              "billing": r["billing"], "future": r["valid_from"] > day} for r in rows]
    now = [t for t in terms if not t["future"]]
    cur = now[-1] if now else (terms[0] if terms else None)
    base = a["cancelled_on"] or day
    state = ("ended" if a["ends_on"] and (a["ends_on"] < day or a["end_applied_at"])
             else "planned" if a["starts_on"] > day
             else "cancelled" if a["ends_on"] else "running")
    out = {
        "state": state, "starts_on": a["starts_on"], "min_term_months": a["min_term_months"],
        "min_term_end": rules.minimum_end(a["starts_on"], a["min_term_months"]),
        "notice_months": a["notice_months"], "cancelled_on": a["cancelled_on"], "ends_on": a["ends_on"],
        "earliest_end": rules.earliest_end(a["starts_on"], a["min_term_months"], a["notice_months"], base),
        "today": day, "current": cur, "terms": terms,
        "small_business": await issuer_small_business(),
        "earlier": await pg.fetch(
            "select starts_on, ends_on from abo_subscriptions where pro_id = $1::uuid and id <> $2::uuid "
            "order by starts_on desc", a["pro_id"], a["id"]),
    }
    if admin:
        out.update(id=a["id"], billing_from=a["billing_from"],
                   invoices=await billing.overview("abo", a["id"]))
    return billing.as_json(out)


# ── agreeing and changing ──────────────────────────────────────────────

async def _held(pro_id: str) -> dict:
    a = await _latest(pro_id, lock=True)
    if not a:
        raise LookupError("Für diesen Betrieb ist kein Abo erfasst.")
    return a


def _running(a: dict) -> dict:
    if a["end_applied_at"]:
        raise billing.Conflict("Dieses Abo ist beendet. Bitte ein neues Abo anlegen.")
    return a


def _billing_from(value: Optional[date], day: date) -> None:
    billing.check_ahead(value, day, "Verrechnen ab")
    if value and value < rules.add_months(day, -billing.MAX_BACK_MONTHS):
        raise ValueError(f"„Verrechnen ab“ liegt mehr als {billing.MAX_BACK_MONTHS} Monate zurück.")


async def _is_operator(pro_id: str) -> bool:
    """Also before the address is confirmed: it will be the invoicing one."""
    return bool(await pg.fetchval(
        "select 1 from pro_profiles p join users u on u.id = p.user_id where p.id::text = $1 "
        "and lower(u.email::text) = $2", str(pro_id), auth.OWNER_ADMIN_EMAIL.lower()))


async def create(pro_id: str, admin: dict, *, plan: str, price: Decimal, rhythm: str, starts_on: date,
                 billing_from: Optional[date], min_term: Optional[int], notice: Optional[int]) -> None:
    await sync(pro_id, admin)          # an old Abo whose end is over is closed first
    async with pg.bound_transaction() as con:
        prof = await plan_desk.locked_profile(con, pro_id)
        if not prof:
            raise LookupError("Betrieb nicht gefunden")
        if await _is_operator(prof["pro_id"]):
            raise billing.Conflict("Das ist der eigene Betrieb: ServiceMarket kann sich selbst kein Abo "
                                   "verrechnen.")
        old = await _latest(pro_id, lock=True)
        if old and not old["end_applied_at"]:
            raise billing.Conflict("Es gibt bereits ein Abo. Bitte Plan oder Preis dort ändern.")
        if old and old["ends_on"] >= starts_on:
            raise billing.Conflict(f"Das vorige Abo lief bis {rules.day_de(old['ends_on'])}. Bitte einen "
                                   "späteren Beginn wählen.")
        day = await today()
        _billing_from(billing_from, day)
        billing.check_ahead(starts_on, day, "Beginn")
        abo_id = await con.fetchval(
            "insert into abo_subscriptions (pro_id, starts_on, billing_from, min_term_months, "
            "notice_months, created_by) values ($1, $2, $3, $4, $5, $6) returning id::text",
            pro_id, starts_on, billing_from, min_term, notice, admin["id"])
        # The first entry of the history starts with the Abo, however long
        # ago that was; only what is invoiced is bounded (billing_from).
        await con.execute(
            "insert into billing_terms (abo_id, valid_from, billing, price_month, plan, created_by) "
            "values ($1, $2, $3, $4, $5, $6)", abo_id, starts_on, rhythm, price, plan, admin["id"])
        await plan_desk.event(pro_id, admin, "abo_create", {
            "plan": plan, "price_month": price, "billing": rhythm, "starts_on": starts_on,
            "billing_from": billing_from, "min_term_months": min_term, "notice_months": notice}, con=con)
    await sync(pro_id, admin)


async def change(pro_id: str, admin: dict, fields: dict) -> None:
    """Minimum term, notice and "Verrechnen ab": sent fields only, null
    included (open, no minimum, not invoiced here)."""
    async with pg.bound_transaction() as con:
        await plan_desk.locked_profile(con, pro_id)
        a = _running(await _held(pro_id))
        data = {k: v for k, v in fields.items()
                if k in ("min_term_months", "notice_months", "billing_from") and v != a[k]}
        if not data:
            return
        if "billing_from" in data:
            _billing_from(data["billing_from"], await today())
            rows = billing.live(await billing.period_rows("abo", a["id"]))
            first = min((r["service_start"] for r in rows), default=None)
            if first and (data["billing_from"] is None or data["billing_from"] > first):
                raise billing.Conflict(f"Ab {rules.day_de(first)} ist bereits verrechnet. Bitte zuerst den "
                                       "Entwurf löschen oder die Rechnung stornieren.")
            cut = max(a["billing_from"], a["starts_on"]) if a["billing_from"] else None
            if first and cut and any(r["period_start"] < cut <= r["period_end"] for r in rows) \
                    and max(data["billing_from"], a["starts_on"]) < cut:
                raise billing.Conflict("Der erste Zeitraum ist mit dem bisherigen Beginn verrechnet. Bitte "
                                       "zuerst den Entwurf löschen oder die Rechnung stornieren.")
        sql, args = pg.build_update("abo_subscriptions", data, "id = $1", [a["id"]])
        await con.execute(sql, *args)
        await plan_desk.event(pro_id, admin, "abo_change",
                              {**data, "before": {k: a[k] for k in data}}, con=con)


async def set_term(pro_id: str, admin: dict, *, plan: str, price: Decimal, rhythm: str,
                   valid_from: date) -> None:
    async with pg.bound_transaction() as con:
        await plan_desk.locked_profile(con, pro_id)
        a = _running(await _held(pro_id))
        if valid_from < a["starts_on"]:
            raise ValueError("„Gilt ab“ liegt vor dem Beginn des Abos.")
        await billing.add_term("abo", a["id"], rules.Term(valid_from, rhythm, price, plan=plan),
                               user_id=admin["id"], today=await today(), end=a["ends_on"])
        await plan_desk.event(pro_id, admin, "abo_term", {
            "plan": plan, "price_month": price, "billing": rhythm, "valid_from": valid_from}, con=con)
    await sync(pro_id, admin)


async def remove_term(pro_id: str, admin: dict, term_id: str) -> None:
    async with pg.bound_transaction() as con:
        await plan_desk.locked_profile(con, pro_id)
        a = _running(await _held(pro_id))
        row = await billing.remove_term("abo", a["id"], term_id, today=await today())
        await plan_desk.event(pro_id, admin, "abo_term_removed", {
            k: row[k] for k in ("plan", "price_month", "billing", "valid_from")}, con=con)


async def cancel(pro_id: str, admin: dict, *, cancelled_on: date, ends_on: date, early: bool) -> None:
    """Record a cancellation and the agreed end. An end before the earliest
    regular one is the owner's goodwill and has to be said (`early`)."""
    async with pg.bound_transaction() as con:
        await plan_desk.locked_profile(con, pro_id)
        a = _running(await _held(pro_id))
        billing.check_ahead(cancelled_on, await today(), "Gekündigt am")
        if ends_on < a["starts_on"] - rules.DAY:
            raise ValueError("Das Ende liegt vor dem Beginn des Abos.")
        regular = rules.earliest_end(a["starts_on"], a["min_term_months"], a["notice_months"], cancelled_on)
        if regular and ends_on < regular and not early:
            raise ValueError(f"Regulär endet das Abo frühestens am {rules.day_de(regular)}. Ein früheres "
                             "Ende bitte ausdrücklich bestätigen.")
        await billing.check_dates("abo", a["id"], start=a["starts_on"], end=ends_on, old_end=a["ends_on"])
        await con.execute("update abo_subscriptions set cancelled_on = $2, ends_on = $3 where id = $1",
                          a["id"], cancelled_on, ends_on)
        await plan_desk.event(pro_id, admin, "abo_cancel", {
            "cancelled_on": cancelled_on, "ends_on": ends_on, "earliest_end": regular,
            "early": bool(regular and ends_on < regular)}, con=con)
    await sync(pro_id, admin)


async def uncancel(pro_id: str, admin: dict) -> None:
    async with pg.bound_transaction() as con:
        await plan_desk.locked_profile(con, pro_id)
        a = _running(await _held(pro_id))
        if not a["ends_on"]:
            raise billing.Conflict("Dieses Abo ist nicht gekündigt.")
        if a["ends_on"] < await today():
            raise billing.Conflict("Das Ende ist bereits vorbei. Bitte ein neues Abo anlegen.")
        await con.execute(
            "update abo_subscriptions set cancelled_on = null, ends_on = null where id = $1", a["id"])
        await plan_desk.event(pro_id, admin, "abo_uncancel",
                              {"cancelled_on": a["cancelled_on"], "ends_on": a["ends_on"]}, con=con)


async def end_today(pro_id: str) -> Optional[str]:
    """The admin ended the plan by hand: a running Abo ends today with it.
    In the caller's transaction, which holds the profile."""
    if not await billing.ready():
        return None
    a = await _latest(pro_id, lock=True)
    day = await today()
    if not a or a["end_applied_at"] or a["starts_on"] > day or (a["ends_on"] and a["ends_on"] < day):
        return None
    await pg.execute(
        "update abo_subscriptions set ends_on = $2, cancelled_on = coalesce(cancelled_on, $2), "
        "end_applied_at = now() where id = $1", a["id"], day)
    return day.isoformat()


# ── the Abo's effect on the plan ───────────────────────────────────────

async def sync(pro_id: str, actor: Optional[dict] = None) -> Optional[str]:
    """Write the Abo into the stored plan where it differs. Returns
    "activated", "ended" or None. Safe to run at any time and in parallel."""
    done = plan = None
    async with pg.bound_transaction() as con:
        prof = await plan_desk.locked_profile(con, pro_id)
        if not prof:
            return None
        a = await _latest(pro_id, lock=True)
        if not a or a["end_applied_at"]:
            return None
        day = await today()
        if a["ends_on"] and a["ends_on"] < day:
            if a["ends_on"] >= a["starts_on"] and prof["plan_status"] == "active":
                await plan_desk.end(con, prof, actor, by="abo", ends_on=a["ends_on"])
                done = "ended"
            await con.execute("update abo_subscriptions set end_applied_at = now() where id = $1", a["id"])
        elif a["starts_on"] <= day:
            t = rules.term_at(await billing.terms_of("abo", a["id"]), day)
            if t and (prof["plan_status"] != "active" or prof["plan"] != t.plan):
                await plan_desk.activate(con, prof, t.plan, actor, by="abo")
                done, plan = "activated", t.plan
    if plan:
        await plan_desk.after_activation(pro_id, plan, actor)
    return done


async def sync_all(progress: Optional[dict] = None) -> dict:
    """Nightly: Abos that start, change plan or end today."""
    out = progress if progress is not None else {}
    out.update(abo_activated=0, abo_ended=0, abo_failed=0)
    if not await billing.ready():
        return out
    for r in await pg.fetch("select distinct pro_id::text as pro_id from abo_subscriptions "
                            "where end_applied_at is null order by 1"):
        try:
            done = await sync(r["pro_id"])
            if done:
                out["abo_" + done] += 1
        except Exception:  # noqa: BLE001 — one must not stop the rest
            out["abo_failed"] += 1
            log.exception("abo sync failed for %s", r["pro_id"])
    return out
