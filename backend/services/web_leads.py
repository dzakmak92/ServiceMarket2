"""A website enquiry becomes one complete lead, in one transaction (R1).

* a NEW customer from the contact data typed (a public form never attaches
  itself to an existing record; a likely match is stored on the job as a
  merge suggestion and the business decides);
* a job: status 'lead', source 'web', source_ref 'rechner:<calculator id>',
  title "<Leistung> – <Name>", category = trade, the visitor's message as
  description, the site address, lead_captured_at now, and `lead_payload`
  with answers, ranges and the consent record (no IP);
* a job_estimates row with the server-computed estimate (source 'web');
* a contact-form enquiry (migration 095, `job=None`) is the same lead
  without a Leistung and without an estimate: source_ref
  'kontakt:<calculator id>', title "Kontaktanfrage – <Name>", no category;
* the widget's `submission_id` on the job, unique per business, so a
  resubmit finds the same job instead of making a second one;
* a short random `reference` ("A-7KQ2MX") in lead_payload: what the visitor
  is told. Never the job number, which would tell anyone how many jobs the
  business has;
* the rate-limit hit (calculator_hits), under its advisory lock, so the
  limit counts accepted enquiries only and parallel requests cannot all
  slip under it.

The notification is sent by the caller after the commit.

Spam (migration 099): a website enquiry whose sender's e-mail or phone is on
an enquiry this business marked as spam is written as spam directly
(`create(..., spam=True)`): a cancelled job with lead_spam_at, no customer
record, not counted toward the plan's Anfragen, no notification. Matched per
business only (`is_spam_sender`), never across businesses.

Held enquiries (migration 098, go-live package P5): when the business's plan
does not take the enquiry now (services/plans.enquiry_route), `hold` stores
everything `create` needs in held_enquiries instead, under the same rate
limit and the same idempotent submission id, and writes no customer and no
job. `release` writes the held ones as leads, oldest first, with the time
they came in; it runs when a plan is activated.
"""
from __future__ import annotations

import json
import secrets
from datetime import datetime, timezone
from typing import Any, Optional

import asyncpg

from db import pg
from repositories import calculators as calc_repo
from repositories import customers as customers_repo

# No 0/O, 1/I/L: read out over the phone without a mix-up.
REFERENCE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
REFERENCE_LEN = 6


class DuplicateSubmission(Exception):
    """The submission_id is already on a job of this business."""


def sender_keys(contact: dict, country: str) -> tuple[Optional[str], Optional[str]]:
    """(e-mail, phone) as enquiries are compared for spam: the address
    trimmed and lower-cased, the phone as its international digits
    (services/phone.py), so "0664 123 45 67" and "+43 664 1234567" are
    one sender."""
    from services.phone import e164_digits
    email = (contact.get("email") or "").strip().lower() or None
    phone = e164_digits(contact.get("phone"), country or "AT")
    return (email[:320] if email else None), (phone[:32] if phone else None)


async def is_spam_sender(pro_id: str, contact: dict, country: str) -> bool:
    """Whether this business has an enquiry from the same e-mail or phone
    in Spam. Only this business's own jobs are read."""
    from repositories.jobs import chain_ready
    if not await chain_ready():
        return False
    email, phone = sender_keys(contact, country)
    if not email and not phone:
        return False
    return bool(await pg.fetchval(
        "select 1 from jobs where pro_id = $1 and lead_spam_at is not null "
        "and deleted_at is null and ((lead_spam_email = $2 and $2 is not null) "
        "or (lead_spam_phone = $3 and $3 is not null)) limit 1", pro_id, email, phone))


def new_reference() -> str:
    """"A-" and 6 random characters: what the visitor is told."""
    return "A-" + "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(REFERENCE_LEN))


async def existing_reference(pro_id: str, submission_id: str) -> Optional[dict]:
    """The lead an earlier send of this submission made: {id, reference}. A
    held one answers with its reference and no id."""
    row = await pg.fetchrow(
        "select id::text as id, lead_payload ->> 'reference' as reference from jobs "
        "where pro_id = $1 and lead_submission_id = $2", pro_id, submission_id)
    if row:
        return row
    return await pg.fetchrow(
        "select null::text as id, reference from held_enquiries "
        "where pro_id = $1 and submission_id = $2", pro_id, submission_id)


async def merge_suggestion(pro_id: str, contact: dict, country: str) -> Optional[dict]:
    """The existing customer this enquiry most likely belongs to: the same
    e-mail, or the same phone and name. Only a suggestion."""
    cands = await customers_repo.find_candidates(pro_id, {
        "name": contact.get("name"), "email": contact.get("email"),
        "phone": contact.get("phone"), "country": country})
    for c in cands:
        if "email" in c["match"] or {"phone", "name"} <= set(c["match"]):
            return {"customer_id": str(c["id"]),
                    "name": c.get("company_name") or c.get("name"),
                    "match": list(c["match"])}
    return None


def _estimate_row(pro_id: str, job_id: str, est: dict) -> dict:
    job = est["job"]
    return {
        "pro_id": pro_id, "job_id": job_id,
        "catalogue_version": str(est.get("catalogue_version") or "unknown"),
        "job_key": job["key"], "trade": job["trade"],
        "country": est["country"], "tier": est["tier"],
        "answers": json.dumps(est.get("answers_echo") or {}),
        "qty": est["qty"], "unit": job["unit"],
        "hours_low": est["hours"][0], "hours_high": est["hours"][1],
        "labour_low": est["labour"][0], "labour_high": est["labour"][1],
        "total_low": est["total_net"][0], "total_high": est["total_net"][1],
        "hourly_low": est["hourly_used"][0], "hourly_high": est["hourly_used"][1],
        "lines": json.dumps(est.get("lines") or [], default=str),
        "source": "web",
    }


async def create(*, pro_id: str, calculator_id: str, submission_id: str, country: str,
                 job: Optional[dict], job_label_de: str, contact: dict, customer_type: str,
                 payload: dict, suggestion: Optional[dict],
                 estimate: Optional[dict], rate: Optional[dict] = None,
                 spam: bool = False) -> dict:
    """Write the lead. Returns {job_id, job_number, reference, customer_id,
    estimate_id}. Raises DuplicateSubmission when the submission_id already
    exists, calculators.RateLimited when `rate` ({ip_hash, limits}) is
    reached — both with nothing written.

    `job` None is a contact-form enquiry: no category, no estimate, and
    source_ref 'kontakt:<calculator id>' so the inbox tells the two apart.

    `spam`: the sender is already spam at this business (is_spam_sender);
    the enquiry is written straight into Spam, with no customer record."""
    try:
        async with pg.transaction() as con:
            if rate:
                await calc_repo.take_hit(calculator_id, "inquiry", rate["ip_hash"],
                                         rate["limits"], con=con)
            out = await _write(con, pro_id=pro_id, calculator_id=calculator_id,
                               submission_id=submission_id, country=country, job=job,
                               job_label_de=job_label_de, contact=contact,
                               customer_type=customer_type, payload=payload,
                               suggestion=None if spam else suggestion, estimate=estimate,
                               reference=new_reference(), received=datetime.now(timezone.utc),
                               spam=spam)
    except asyncpg.UniqueViolationError as exc:
        if "lead_submission" in str(exc):
            raise DuplicateSubmission() from exc
        raise
    if out["customer_id"]:
        try:
            await customers_repo.refresh_rollups(out["customer_id"])
        except Exception:  # noqa: BLE001 — a rollup is derived; the lead is written
            pass
    return out


async def _write(con, *, pro_id: str, calculator_id: Optional[str], submission_id: str,
                 country: str, job: Optional[dict], job_label_de: str, contact: dict,
                 customer_type: str, payload: dict, suggestion: Optional[dict],
                 estimate: Optional[dict], reference: str, received: datetime,
                 spam: bool = False) -> dict:
    """The customer, the job and the estimate of one lead, in `con`'s
    transaction. `received` is when the enquiry came in (for a released one,
    earlier than now). With `spam`, no customer: the job is written as
    spam (cancelled, lead_spam_at, filed automatically) and the history
    says so."""
    title = f"{job_label_de} – {contact['name']}"[:200]
    source_ref = f"{'rechner' if job else 'kontakt'}:{calculator_id}"
    if not job:
        estimate = None
    held = await con.fetchval(
        "select 1 from held_enquiries where pro_id = $1 and submission_id = $2 "
        "and received_at <> $3", pro_id, submission_id, received)
    if held:
        # Sent again while the first send is held: the same enquiry.
        raise DuplicateSubmission()
    customer_id = None
    if not spam:
        cust = await con.fetchrow(
            "insert into customers (pro_id, type, name, email, phone, address, "
            "postal_code, city, country) "
            "values ($1, $2::customer_type, $3, $4, $5, $6, $7, $8, $9) returning id",
            pro_id, customer_type, contact["name"], contact.get("email"),
            contact.get("phone"), contact.get("street"), contact.get("zip"),
            contact.get("city"), country)
        customer_id = str(cust["id"])
    body = {**payload, "reference": reference, "customer_created_id": customer_id,
            # Kept so a reopened or un-spammed enquiry gets its customer back
            # with the right type (lead_routes._restore_customer).
            "customer_type": customer_type,
            "merge_suggestion": suggestion, "received_at": received.isoformat()}
    if isinstance(body.get("consent"), dict):
        body["consent"] = {**body["consent"], "at": received.isoformat()}
    row = await con.fetchrow(
        """
        insert into jobs (pro_id, customer_id, status, mode, title, description,
                          category, site_address, site_postal_code, site_city,
                          site_country, source, source_ref, urgency,
                          lead_captured_at, lead_payload, lead_merge_customer_id,
                          lead_submission_id, share_token)
        values ($1, $2, 'lead', 'simple', $3, $4, $5, $6, $7, $8, $9, 'web', $10,
                'normal', $11, $12::jsonb, $13, $14, $15)
        returning id::text as id, job_number
        """,
        pro_id, customer_id, title, contact.get("message") or "",
        job["trade"] if job else None,
        contact.get("street"), contact.get("zip"), contact.get("city"), country,
        source_ref, received, json.dumps(body, default=str),
        (suggestion or {}).get("customer_id"), submission_id,
        _share_token())
    if spam:
        email, phone = sender_keys(contact, country)
        await con.execute(
            "update jobs set status = 'cancelled'::job_status, lead_spam_at = $3, "
            "       lead_spam_auto = true, lead_spam_email = $4, lead_spam_phone = $5 "
            " where id = $1::uuid and pro_id = $2", row["id"], pro_id, received, email, phone)
        await con.execute(
            "insert into lead_events (pro_id, job_id, action, note) "
            "values ($1, $2::uuid, 'auto_spam', $3)", pro_id, row["id"],
            "Absender bereits als Spam markiert")
    estimate_id = None
    if estimate:
        er = _estimate_row(pro_id, row["id"], estimate)
        cols = list(er)
        estimate_id = await con.fetchval(
            f"insert into job_estimates ({', '.join(cols)}) "
            f"values ({pg.placeholders(len(cols))}) returning id::text", *er.values())
    return {"job_id": row["id"], "job_number": row["job_number"], "reference": reference,
            "customer_id": customer_id, "estimate_id": estimate_id, "spam": spam}


def _job_min(job: Optional[dict]) -> Optional[dict]:
    """What _write and _estimate_row read of the catalogue job."""
    if not job:
        return None
    return {"key": job["key"], "trade": job["trade"], "unit": job.get("unit")}


def _estimate_min(est: Optional[dict]) -> Optional[dict]:
    if not est:
        return None
    keep = ("catalogue_version", "country", "tier", "answers_echo", "qty", "hours",
            "labour", "total_net", "hourly_used", "lines")
    return {**{k: est.get(k) for k in keep}, "job": _job_min(est.get("job"))}


async def hold(*, pro_id: str, calculator_id: str, submission_id: str, country: str,
               job: Optional[dict], job_label_de: str, contact: dict, customer_type: str,
               payload: dict, estimate: Optional[dict], reason: str,
               rate: Optional[dict] = None) -> dict:
    """Store a website enquiry the plan does not take now (migration 098).
    No customer, no job: nothing of it can show in the business's lists
    until `release`. Same rate limit and idempotency as `create`.
    Returns {reference}."""
    reference = new_reference()
    lead = {"country": country, "job": _job_min(job), "job_label_de": job_label_de,
            "contact": contact, "customer_type": customer_type, "payload": payload,
            "estimate": _estimate_min(estimate)}
    kind = "website_calculator" if job else "website_contact"
    try:
        async with pg.transaction() as con:
            if rate:
                await calc_repo.take_hit(calculator_id, "inquiry", rate["ip_hash"],
                                         rate["limits"], con=con)
            if await con.fetchval("select 1 from jobs where pro_id = $1 and lead_submission_id = $2",
                                  pro_id, submission_id):
                raise DuplicateSubmission()
            await con.execute(
                "insert into held_enquiries (pro_id, calculator_id, submission_id, reference, "
                "kind, reason, lead) values ($1, $2, $3, $4, $5, $6, $7::jsonb)",
                pro_id, calculator_id, submission_id, reference, kind, reason,
                json.dumps(lead, default=str))
    except asyncpg.UniqueViolationError as exc:
        raise DuplicateSubmission() from exc
    return {"reference": reference}


async def held_count(pro_id: str) -> int:
    return int(await pg.fetchval(
        "select count(*) from held_enquiries where pro_id = $1", pro_id) or 0)


async def release(pro_id: str) -> int:
    """Write every held enquiry of this business as a lead, oldest first,
    each with the time it came in. Returns how many. Each one in its own
    transaction, claimed with `for update skip locked`, so two releases
    running at once never write one twice."""
    n = 0
    customers: list[str] = []
    while True:
        async with pg.transaction() as con:
            row = await con.fetchrow(
                "select id, calculator_id::text as calculator_id, submission_id, reference, "
                "lead, received_at from held_enquiries where pro_id = $1 "
                "order by received_at, id limit 1 for update skip locked", pro_id)
            if not row:
                break
            lead = payload_json(row["lead"])
            if not await con.fetchval(
                    "select 1 from jobs where pro_id = $1 and lead_submission_id = $2",
                    pro_id, row["submission_id"]):
                contact = lead.get("contact") or {}
                # Held while its sender was marked as spam: released into Spam.
                spam = await is_spam_sender(pro_id, contact, lead.get("country") or "AT")
                suggestion = (None if spam else
                              await merge_suggestion(pro_id, contact, lead.get("country") or "AT"))
                out = await _write(
                    con, pro_id=pro_id, calculator_id=row["calculator_id"],
                    submission_id=row["submission_id"], country=lead.get("country") or "AT",
                    job=lead.get("job"), job_label_de=lead.get("job_label_de") or "Anfrage",
                    contact=contact, customer_type=lead.get("customer_type") or "private",
                    payload={**(lead.get("payload") or {}), "released_from_hold": True},
                    suggestion=suggestion, estimate=lead.get("estimate"),
                    reference=row["reference"], received=row["received_at"], spam=spam)
                if out["customer_id"]:
                    customers.append(out["customer_id"])
                n += 1
            await con.execute("delete from held_enquiries where id = $1", row["id"])
    for cid in customers:
        try:
            await customers_repo.refresh_rollups(cid)
        except Exception:  # noqa: BLE001 — derived figures only
            pass
    return n


def _share_token() -> str:
    from repositories.jobs import new_token
    return new_token()


def payload_json(v: Any) -> dict:
    """lead_payload as a dict, whichever way the driver returned it."""
    if v is None:
        return {}
    if isinstance(v, dict):
        return v
    try:
        out = json.loads(v)
        return out if isinstance(out, dict) else {}
    except (TypeError, ValueError):
        return {}
