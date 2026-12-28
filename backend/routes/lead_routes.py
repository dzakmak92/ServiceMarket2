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

FILTERS = {
    "new": "j.status = 'lead' and j.lead_seen_at is null",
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
       e.job_key as est_job_key, e.total_low, e.total_high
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
    if not r.get("merge_customer_id") or not (r.get("merge_name") or r.get("merge_company")):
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


def _row(r: dict) -> dict:
    p = payload_json(r.get("lead_payload"))
    job_key = p.get("job_key") or r.get("est_job_key")
    return {
        "id": r["id"], "job_number": r["job_number"], "title": r["title"],
        "status": r["status"], "source": r["source"],
        "via_calculator": (r.get("source_ref") or "").startswith("rechner:"),
        "customer": {"id": r.get("customer_id"),
                     "name": r.get("company_name") or r.get("customer_name"),
                     "email": r.get("customer_email"), "phone": r.get("customer_phone")},
        "leistung": ({"job_key": job_key, "label": p.get("job_label") or _job_label(job_key)}
                     if job_key else None),
        "city": r.get("site_city") or r.get("customer_city"),
        "range": _range(p),
        "created_at": r["created_at"], "lead_captured_at": r.get("lead_captured_at"),
        "seen_at": r.get("lead_seen_at"), "is_new": r["status"] == "lead" and not r.get("lead_seen_at"),
        "declined_at": r.get("lead_declined_at"), "decline_reason": r.get("lead_decline_reason"),
        "merge_suggestion": _merge(r),
    }


@router.get("/leads")
async def list_leads(filter: str = Query(default="open", pattern="^(new|open|declined)$"),
                     limit: int = Query(default=50, ge=1, le=200),
                     offset: int = Query(default=0, ge=0),
                     user: dict = Depends(get_current_user)):
    """Leads, newest first: `{leads:[…], total, counts:{new, open, declined}}`."""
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
        "select count(*) filter (where status = 'lead' and lead_seen_at is null) as new, "
        "       count(*) filter (where status = 'lead') as open, "
        "       count(*) filter (where status = 'cancelled' and lead_declined_at is not null) as declined "
        "  from jobs where pro_id = $1 and deleted_at is null", pro_id)
    return {"new": r["new"], "open": r["open"], "declined": r["declined"]}


@router.get("/leads/counts")
async def lead_counts(user: dict = Depends(get_current_user)):
    """For the sidebar badge: `{new, open, declined}`."""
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
        "origin": ({"kind": "website_calculator", "calculator_id": p.get("calculator_id"),
                    "page_origin": p.get("page_origin"), "received_at": p.get("received_at")}
                   if p.get("kind") == "website_calculator" else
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
            "vat_rate": est.get("vat_rate"),
            # For "Kalkulieren": open the calculator with this job and these
            # answers (estimator keys), attached to this job.
            "estimate_id": (estimate_row or {}).get("id"),
            "job_key": (estimate_row or {}).get("job_key") or p.get("job_key"),
            "answers": est_answers if est_answers is not None else (p.get("estimator_answers") or {}),
        } if (p or estimate_row) else None,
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


@router.post("/{job_id}/decline")
async def decline(job_id: str, body: DeclineIn, user: dict = Depends(get_current_user)):
    """Ablehnen: the lead is cancelled and leaves the open list (`declined`
    filter). Only a job that is still a lead."""
    pro_id = await require_pro_id(user)
    r = await _lead_row(pro_id, job_id)
    if r["status"] != "lead":
        raise HTTPException(409, detail={"code": "not_a_lead",
                                         "message": "Nur offene Anfragen können abgelehnt werden."})
    try:
        await jobs_repo.set_status(pro_id, job_id, "cancelled")
    except (LookupError, ValueError) as exc:
        raise HTTPException(409, str(exc)) from exc
    reason = (body.reason or "").strip() or None
    await pg.execute(
        "update jobs set lead_declined_at = now(), lead_decline_reason = $3, "
        "lead_seen_at = coalesce(lead_seen_at, now()) where id = $1 and pro_id = $2",
        job_id, pro_id, reason)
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
        raise HTTPException(409, detail={"code": "not_a_lead",
                                         "message": "Nur offene Anfragen können zusammengeführt werden."})
    target = await customers_repo.get(pro_id, body.customer_id) if _uuid(body.customer_id) else None
    if not target:
        raise HTTPException(404, "Customer not found")
    old = r.get("customer_id")
    if old == str(target["id"]):
        return {"job_id": job_id, "customer_id": old, "deleted_customer_id": None}
    try:
        await jobs_repo.update(pro_id, job_id, {"customer_id": str(target["id"])})
    except (LookupError, ValueError) as exc:
        raise HTTPException(409, str(exc)) from exc
    await pg.execute("update jobs set lead_merge_customer_id = null where id = $1 and pro_id = $2",
                     job_id, pro_id)
    deleted = None
    created = payload_json(r.get("lead_payload")).get("customer_created_id")
    if old and created == old:
        deleted = await _delete_if_unused(old, pro_id)
    return {"job_id": job_id, "customer_id": str(target["id"]), "deleted_customer_id": deleted}


async def _delete_if_unused(customer_id: str, pro_id: str) -> Optional[str]:
    """Delete the record an enquiry created, if nothing refers to it any
    more. Anything else still pointing at it (a restrict key) keeps it."""
    try:
        return await pg.fetchval(
            """
            delete from customers c where c.id = $1 and c.pro_id = $2
               and not exists (select 1 from jobs j where j.customer_id = c.id)
               and not exists (select 1 from quotes q where q.customer_id = c.id)
               and not exists (select 1 from invoices i where i.customer_id = c.id)
            returning c.id::text
            """, customer_id, pro_id)
    except Exception:  # noqa: BLE001 — a kept duplicate is harmless; the move is done
        return None


def _uuid(v: Any) -> bool:
    import uuid
    try:
        uuid.UUID(str(v))
        return True
    except ValueError:
        return False
