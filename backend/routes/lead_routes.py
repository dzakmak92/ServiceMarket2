"""The Anfragen inbox: a business's leads (jobs with status 'lead'), from the
website calculator and from everywhere else (phone, e-mail, MyHammer, …).

    GET  /api/jobs/leads?filter=new|open|declined&limit=&offset=
    GET  /api/jobs/leads/counts
    GET  /api/jobs/{job_id}/inquiry
    POST /api/jobs/{job_id}/seen
    POST /api/jobs/{job_id}/decline          {reason?}
    POST /api/jobs/{job_id}/merge-customer   {customer_id}

Mounted BEFORE routes/job_routes.py in api/index.py: `GET /jobs/{job_id}`
there would otherwise take "leads" for a job id. Everything is scoped by the
caller's pro_id; another business's job answers 404.
"""
from __future__ import annotations

import json
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from auth import get_current_user
from db import pg
from repositories import customers as customers_repo
from repositories import jobs as jobs_repo
from routes._pro import require_pro_id
from services import estimator
from services.web_leads import payload_json

router = APIRouter(prefix="/jobs", tags=["leads"])

# "Neu" is an enquiry that came in and nobody has opened yet. What came in is
# marked by lead_captured_at: the website calculator (services/web_leads.py)
# and a captured enquiry (POST /jobs/from-lead, jobs_repo.create_from_lead)
# set it, and so must any later intake. A Kalkulation the business starts
# itself also makes a job in status 'lead' (estimate_routes._new_job), but it
# is the business's own draft, not an enquiry: it stays under "Offen" and
# never shows as new.
NEW_SQL = "{a}status = 'lead' and {a}lead_seen_at is null and {a}lead_captured_at is not null"

FILTERS = {
    "new": NEW_SQL.format(a="j."),
    "open": "j.status = 'lead'",
    "declined": "j.status = 'cancelled' and j.lead_declined_at is not null",
}

_LIST_SQL = """
select j.id::text as id, j.job_number, j.title, j.status::text as status, j.source,
       j.source_ref, j.site_city, j.created_at, j.lead_captured_at, j.lead_seen_at,
       j.lead_declined_at, j.lead_decline_reason, j.lead_payload,
       j.lead_merge_customer_id::text as merge_customer_id,
       c.id::text as customer_id, c.name as customer_name, c.company_name,
       c.email::text as customer_email, c.phone as customer_phone, c.city as customer_city,
       m.name as merge_name, m.company_name as merge_company,
       e.job_key as est_job_key, e.total_low, e.total_high,
       -- The rule of jobs_repo._refuse_if_addressed: a customer who was sent
       -- a quote or an invoice on this job stays its customer.
       (j.customer_id is not null and (
          exists (select 1 from quotes q where q.job_id = j.id and q.pro_id = j.pro_id
                     and q.customer_id = j.customer_id and q.status <> 'draft')
          or exists (select 1 from invoices i where i.job_id = j.id and i.pro_id = j.pro_id
                        and i.customer_id = j.customer_id and i.status <> 'draft'))) as customer_locked
  from jobs j
  left join customers c on c.id = j.customer_id and c.pro_id = j.pro_id
  left join customers m on m.id = j.lead_merge_customer_id and m.pro_id = j.pro_id
                       and m.deleted_at is null
  left join lateral (
        select job_key, total_low, total_high from job_estimates x
         where x.job_id = j.id and x.pro_id = j.pro_id
         order by x.created_at desc limit 1) e on true
 where j.pro_id = $1 and j.deleted_at is null and {where}
"""


def _merge(r: dict) -> Optional[dict]:
    """The suggested existing customer, unless the merge could not be done
    any more: the lead's customer already received a quote or an invoice
    on this job (it would answer 409 customer_locked)."""
    if not r.get("merge_customer_id") or not (r.get("merge_name") or r.get("merge_company")):
        return None
    if r.get("customer_locked"):
        return None
    p = payload_json(r.get("lead_payload"))
    match = ((p.get("merge_suggestion") or {}).get("match")) or []
    return {"customer_id": r["merge_customer_id"],
            "name": r.get("merge_company") or r.get("merge_name"), "match": match}


def _job_label(job_key: Optional[str], fallback: Optional[str] = None) -> Optional[str]:
    if not job_key:
        return fallback
    j = estimator.get_job(job_key)
    return (j or {}).get("label_de") or fallback or job_key


def _range(p: dict) -> Optional[dict]:
    """The range the visitor saw (or, when unknown, the recomputed one)."""
    est = p.get("estimate") or {}
    shown = est.get("shown")
    if shown:
        return {"low_gross": shown.get("low_gross"), "high_gross": shown.get("high_gross"),
                "shown_price_known": True}
    rec = est.get("recomputed")
    if rec:
        return {"low_gross": rec.get("low_gross"), "high_gross": rec.get("high_gross"),
                "shown_price_known": False}
    return None


def web_form(source_ref: Optional[str]) -> Optional[str]:
    """Which website form a lead came from: 'calculator' (source_ref
    'rechner:…'), 'contact' (the plain contact form, 'kontakt:…', migration
    095) or None (captured by hand, or another channel)."""
    ref = source_ref or ""
    if ref.startswith("rechner:"):
        return "calculator"
    if ref.startswith("kontakt:"):
        return "contact"
    return None


def _row(r: dict) -> dict:
    p = payload_json(r.get("lead_payload"))
    form = web_form(r.get("source_ref"))
    job_key = p.get("job_key") or r.get("est_job_key")
    typed = (p.get("contact") or {}) if not r.get("customer_id") else {}
    return {
        "id": r["id"], "job_number": r["job_number"], "title": r["title"],
        # What the visitor was told ("A-7KQ2MX"); null for leads not from the widget.
        "reference": p.get("reference"),
        "status": r["status"], "source": r["source"],
        "via_calculator": form == "calculator",
        # The plain contact form: no Leistung, no price ("Kontaktformular").
        "via_contact_form": form == "contact",
        "web_form": form,
        # A declined website enquiry may have lost its customer record (see
        # decline); its row still names the person from what they typed.
        "customer": {"id": r.get("customer_id"),
                     "name": r.get("company_name") or r.get("customer_name") or typed.get("name"),
                     "email": r.get("customer_email") or typed.get("email"),
                     "phone": r.get("customer_phone") or typed.get("phone")},
        "leistung": ({"job_key": job_key, "label": p.get("job_label") or _job_label(job_key)}
                     if job_key else None),
        "city": r.get("site_city") or r.get("customer_city"),
        "range": _range(p),
        "created_at": r["created_at"], "lead_captured_at": r.get("lead_captured_at"),
        "seen_at": r.get("lead_seen_at"),
        "is_new": (r["status"] == "lead" and not r.get("lead_seen_at")
                   and r.get("lead_captured_at") is not None),
        "declined_at": r.get("lead_declined_at"), "decline_reason": r.get("lead_decline_reason"),
        "merge_suggestion": _merge(r),
        "customer_locked": bool(r.get("customer_locked")),
    }


@router.get("/leads")
async def list_leads(filter: str = Query(default="open", pattern="^(new|open|declined)$"),
                     limit: int = Query(default=50, ge=1, le=200),
                     offset: int = Query(default=0, ge=0),
                     user: dict = Depends(get_current_user)):
    """Leads, newest first: `{leads:[…], total, counts:{new, open, declined, held}}`."""
    pro_id = await require_pro_id(user)
    where = FILTERS[filter]
    rows = await pg.fetch(
        _LIST_SQL.format(where=where)
        + " order by coalesce(j.lead_captured_at, j.created_at) desc, j.created_at desc"
          " limit $2 offset $3", pro_id, limit, offset)
    total = await pg.fetchval(
        f"select count(*) from jobs j where j.pro_id = $1 and j.deleted_at is null and {where}",
        pro_id)
    return {"leads": [_row(r) for r in rows], "total": total, "counts": await _counts(pro_id)}


async def _counts(pro_id: str) -> dict:
    r = await pg.fetchrow(
        f"select count(*) filter (where {NEW_SQL.format(a='')}) as new, "
        "       count(*) filter (where status = 'lead') as open, "
        "       count(*) filter (where status = 'cancelled' and lead_declined_at is not null) as declined "
        "  from jobs where pro_id = $1 and deleted_at is null", pro_id)
    # Held website enquiries (migration 098) are not leads and are in none
    # of the three: only their number, for the line "N weitere Anfragen
    # warten – Plan wählen". Who wrote stays hidden until they are released.
    # Before migration 098 there is no such table: none are held.
    from services import plan_guard
    held = (await pg.fetchval("select count(*) from held_enquiries where pro_id = $1", pro_id)
            if await plan_guard.ready() else 0)
    return {"new": r["new"], "open": r["open"], "declined": r["declined"], "held": int(held or 0)}


@router.get("/leads/counts")
async def lead_counts(user: dict = Depends(get_current_user)):
    """For the sidebar badge: `{new, open, declined, held}`."""
    return await _counts(await require_pro_id(user))


async def _lead_row(pro_id: str, job_id: str) -> dict:
    try:
        rows = await pg.fetch(_LIST_SQL.format(where="j.id = $2::uuid"), pro_id, job_id)
    except Exception:  # noqa: BLE001 — a malformed id is a missing job
        rows = []
    if not rows:
        raise HTTPException(404, "Job not found")
    return rows[0]


@router.get("/{job_id}/inquiry")
async def inquiry(job_id: str, user: dict = Depends(get_current_user)):
    """The Anfrage-Akte: everything the enquiry carried, in plain words.

    Works for every job of the business; for a lead that did not come from
    the website the calculator fields are null and the contact is the
    customer record's."""
    pro_id = await require_pro_id(user)
    r = await _lead_row(pro_id, job_id)
    p = payload_json(r.get("lead_payload"))
    full = await pg.fetchrow(
        "select description, site_address, site_postal_code, site_city from jobs "
        "where id = $1 and pro_id = $2", job_id, pro_id)
    est = p.get("estimate") or {}
    estimate_row = await pg.fetchrow(
        "select id::text as id, job_key, answers from job_estimates "
        "where job_id = $1 and pro_id = $2 order by created_at desc limit 1", job_id, pro_id)
    est_answers = (estimate_row or {}).get("answers")
    if isinstance(est_answers, str):
        est_answers = json.loads(est_answers or "{}")
    contact = p.get("contact") or {
        "name": r.get("company_name") or r.get("customer_name"),
        "email": r.get("customer_email"), "phone": r.get("customer_phone"),
        "street": full.get("site_address"), "zip": full.get("site_postal_code"),
        "city": full.get("site_city") or r.get("customer_city")}
    answers = p.get("answers_readable") or []
    return {
        **_row(r),
        "origin": ({"kind": p["kind"], "calculator_id": p.get("calculator_id"),
                    "page_origin": p.get("page_origin"), "received_at": p.get("received_at")}
                   if p.get("kind") in ("website_calculator", "website_contact") else
                   {"kind": r["source"], "calculator_id": None, "page_origin": None,
                    "received_at": r.get("lead_captured_at") or r["created_at"]}),
        "contact": contact,
        "message": p.get("message") if p else (full.get("description") or ""),
        "answers": [a for a in answers if a.get("scope") != "customer"],
        "customer_answers": [a for a in answers if a.get("scope") == "customer"],
        "estimate": {
            "shown": est.get("shown"), "shown_price_known": bool(est.get("shown")),
            "recomputed": est.get("recomputed"),
            "price_available": est.get("price_available"),
            # A job the catalogue prices only after a site visit: any range
            # is a rough guide (older leads: from the catalogue).
            "site_visit_required": _site_visit(est, p.get("job_key") or (estimate_row or {}).get("job_key")),
            "vat_rate": est.get("vat_rate"),
            # For "Kalkulieren": open the calculator with this job and these
            # answers (estimator keys), attached to this job.
            "estimate_id": (estimate_row or {}).get("id"),
            "job_key": (estimate_row or {}).get("job_key") or p.get("job_key"),
            "answers": est_answers if est_answers is not None else (p.get("estimator_answers") or {}),
        # A contact-form enquiry carries no price (the visitor never saw
        # one) until the Betrieb calculates it.
        } if (estimate_row or (p and p.get("kind") != "website_contact")) else None,
        "consent": p.get("consent"),
    }


@router.post("/{job_id}/seen")
async def mark_seen(job_id: str, user: dict = Depends(get_current_user)):
    """Opening a lead marks it seen (once): `{id, seen_at}`."""
    pro_id = await require_pro_id(user)
    await _lead_row(pro_id, job_id)
    row = await pg.fetchrow(
        "update jobs set lead_seen_at = coalesce(lead_seen_at, now()) "
        "where id = $1 and pro_id = $2 and deleted_at is null "
        "returning id::text as id, lead_seen_at as seen_at", job_id, pro_id)
    return row


class DeclineIn(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)


def _site_visit(est: dict, job_key: Optional[str]) -> bool:
    if "site_visit_required" in est:
        return bool(est["site_visit_required"])
    job = estimator.get_job(job_key) if job_key else None
    return bool(job and job.get("site_visit_required"))


def _not_a_lead(what: str) -> HTTPException:
    return HTTPException(409, detail={"code": "not_a_lead",
                                      "message": f"Nur offene Anfragen können {what} werden."})


@router.post("/{job_id}/decline")
async def decline(job_id: str, body: DeclineIn, user: dict = Depends(get_current_user)):
    """Ablehnen: the lead is cancelled and leaves the open list (`declined`
    filter). Only a job that is still a lead.

    Status and decline stamp change in one statement (one transaction), so
    the lead is never cancelled without the stamp that puts it under
    "Abgelehnt". A website enquiry's own customer record is deleted with it
    when nothing else uses it: nobody asked for that record but the
    visitor, and the Akte keeps what they typed in lead_payload."""
    pro_id = await require_pro_id(user)
    r = await _lead_row(pro_id, job_id)
    if r["status"] != "lead":
        raise _not_a_lead("abgelehnt")
    reason = (body.reason or "").strip() or None
    p = payload_json(r.get("lead_payload"))
    created = p.get("customer_created_id")
    async with pg.transaction() as con:
        # lead → cancelled is an allowed move (jobs_repo.TRANSITIONS); the
        # status predicate makes a second, parallel decline a 409.
        done = await con.fetchrow(
            "update jobs set status = 'cancelled'::job_status, lead_declined_at = now(), "
            "       lead_decline_reason = $3, lead_seen_at = coalesce(lead_seen_at, now()) "
            " where id = $1 and pro_id = $2 and deleted_at is null and status = 'lead' "
            "returning customer_id::text as customer_id", job_id, pro_id, reason)
        if not done:
            raise _not_a_lead("abgelehnt")
        old = done["customer_id"]
        deleted = None
        if r["source"] == "web" and old and created == old:
            deleted = await _delete_if_unused(old, pro_id, con=con, detach_job=job_id)
    if old and not deleted:
        await customers_repo.refresh_rollups(old)
    return _row(await _lead_row(pro_id, job_id))


class MergeIn(BaseModel):
    customer_id: str


@router.post("/{job_id}/merge-customer")
async def merge_customer(job_id: str, body: MergeIn, user: dict = Depends(get_current_user)):
    """Kunde zusammenführen: the lead moves to an existing customer of this
    business, and the record the enquiry created is deleted when nothing
    else uses it. `{job_id, customer_id, deleted_customer_id | null}`."""
    pro_id = await require_pro_id(user)
    r = await _lead_row(pro_id, job_id)
    if r["status"] != "lead":
        raise _not_a_lead("zusammengeführt")
    target = await customers_repo.get(pro_id, body.customer_id) if _uuid(body.customer_id) else None
    if not target:
        raise HTTPException(404, "Customer not found")
    old = r.get("customer_id")
    if old == str(target["id"]):
        return {"job_id": job_id, "customer_id": old, "deleted_customer_id": None}
    try:
        await jobs_repo.update(pro_id, job_id, {"customer_id": str(target["id"])})
    except jobs_repo.CustomerLocked as exc:
        # The enquiry's customer already received a quote or an invoice on it.
        raise HTTPException(409, detail={"code": "customer_locked", "message": str(exc)}) from exc
    except (LookupError, ValueError) as exc:
        raise HTTPException(409, str(exc)) from exc
    await pg.execute("update jobs set lead_merge_customer_id = null where id = $1 and pro_id = $2",
                     job_id, pro_id)
    deleted = None
    created = payload_json(r.get("lead_payload")).get("customer_created_id")
    if old and created == old:
        deleted = await _delete_if_unused(old, pro_id)
    return {"job_id": job_id, "customer_id": str(target["id"]), "deleted_customer_id": deleted}


_DELETE_UNUSED_SQL = """
delete from customers c where c.id = $1 and c.pro_id = $2
   and not exists (select 1 from jobs j where j.customer_id = c.id)
   and not exists (select 1 from quotes q where q.customer_id = c.id)
   and not exists (select 1 from invoices i where i.customer_id = c.id)
returning c.id::text
"""


class _Keep(Exception):
    """The record is still used; undo the detach."""


async def _delete_if_unused(customer_id: str, pro_id: str, *, con=None,
                            detach_job: Optional[str] = None) -> Optional[str]:
    """Delete the record an enquiry created, if nothing refers to it any
    more. Anything else still pointing at it (a restrict key) keeps it.

    With `con`, inside the caller's transaction, in a savepoint: a record
    that is still used is simply kept and the caller's work stands. With
    `detach_job`, that job (of this business) lets go of the record first;
    when the record is kept, the job keeps it too."""
    if con is None:
        try:
            return await pg.fetchval(_DELETE_UNUSED_SQL, customer_id, pro_id)
        except Exception:  # noqa: BLE001 — a kept duplicate is harmless; the move is done
            return None
    try:
        async with con.transaction():                # savepoint
            if detach_job:
                await con.execute(
                    "update jobs set customer_id = null where id = $1 and pro_id = $2 "
                    "and customer_id = $3", detach_job, pro_id, customer_id)
            gone = await con.fetchval(_DELETE_UNUSED_SQL, customer_id, pro_id)
            if not gone:
                raise _Keep()
            return gone
    except Exception:  # noqa: BLE001 — still used (or refused by a key): keep it
        return None


def _uuid(v: Any) -> bool:
    import uuid
    try:
        uuid.UUID(str(v))
        return True
    except ValueError:
        return False
