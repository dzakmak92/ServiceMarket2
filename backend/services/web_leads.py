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


def new_reference() -> str:
    """"A-" and 6 random characters: what the visitor is told."""
    return "A-" + "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(REFERENCE_LEN))


async def existing_reference(pro_id: str, submission_id: str) -> Optional[dict]:
    """The lead an earlier send of this submission made: {id, reference}."""
    row = await pg.fetchrow(
        "select id::text as id, lead_payload ->> 'reference' as reference from jobs "
        "where pro_id = $1 and lead_submission_id = $2", pro_id, submission_id)
    return row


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
                 estimate: Optional[dict], rate: Optional[dict] = None) -> dict:
    """Write the lead. Returns {job_id, job_number, reference, customer_id,
    estimate_id}. Raises DuplicateSubmission when the submission_id already
    exists, calculators.RateLimited when `rate` ({ip_hash, limits}) is
    reached — both with nothing written.

    `job` None is a contact-form enquiry: no category, no estimate, and
    source_ref 'kontakt:<calculator id>' so the inbox tells the two apart."""
    now = datetime.now(timezone.utc)
    title = f"{job_label_de} – {contact['name']}"[:200]
    source_ref = f"{'rechner' if job else 'kontakt'}:{calculator_id}"
    if not job:
        estimate = None
    reference = new_reference()
    try:
        async with pg.transaction() as con:
            if rate:
                await calc_repo.take_hit(calculator_id, "inquiry", rate["ip_hash"],
                                         rate["limits"], con=con)
            cust = await con.fetchrow(
                "insert into customers (pro_id, type, name, email, phone, address, "
                "postal_code, city, country) "
                "values ($1, $2::customer_type, $3, $4, $5, $6, $7, $8, $9) returning id",
                pro_id, customer_type, contact["name"], contact.get("email"),
                contact.get("phone"), contact.get("street"), contact.get("zip"),
                contact.get("city"), country)
            customer_id = str(cust["id"])
            body = {**payload, "reference": reference, "customer_created_id": customer_id,
                    "merge_suggestion": suggestion, "received_at": now.isoformat()}
            if isinstance(body.get("consent"), dict):
                body["consent"] = {**body["consent"], "at": now.isoformat()}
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
                source_ref, now, json.dumps(body, default=str),
                (suggestion or {}).get("customer_id"), submission_id,
                _share_token())
            estimate_id = None
            if estimate:
                er = _estimate_row(pro_id, row["id"], estimate)
                cols = list(er)
                estimate_id = await con.fetchval(
                    f"insert into job_estimates ({', '.join(cols)}) "
                    f"values ({pg.placeholders(len(cols))}) returning id::text", *er.values())
    except asyncpg.UniqueViolationError as exc:
        if "lead_submission" in str(exc):
            raise DuplicateSubmission() from exc
        raise
    try:
        await customers_repo.refresh_rollups(customer_id)
    except Exception:  # noqa: BLE001 — a rollup is derived; the lead is written
        pass
    return {"job_id": row["id"], "job_number": row["job_number"], "reference": reference,
            "customer_id": customer_id, "estimate_id": estimate_id}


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
