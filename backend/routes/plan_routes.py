"""The business's plan, the plan page and the admin's plan desk
(go-live package P5, migration 098).

Tenant (a signed-in business; never limited, the plan page stays usable
after the trial):

    GET  /api/plan              the plan, its status, the trial's days left,
                                features, usage per section, held enquiries
    GET  /api/plan/catalog      the plans from the owner catalogue (names,
                                prices, terms, includes/excludes)
    POST /api/plan/request      {plan} "Plan anfragen": stored, admins told

Admin (require_admin; anyone else 403):

    GET  /api/admin/plans                        every business with plan,
                                                 status, trial end, usage,
                                                 held enquiries, open request
    POST /api/admin/plans/{pro_id}/activate      {plan}
    POST /api/admin/plans/{pro_id}/extend        {days}
    POST /api/admin/plans/{pro_id}/end
    GET  /api/admin/plans/{pro_id}/events        who did what, when
    GET  /api/admin/plan-requests?status=open|done
    POST /api/admin/plan-requests/{request_id}/done

Every admin action and every request is written to plan_events with the
actor's id and address. What a plan allows is services/plans.py; this
module only reads and writes the stored plan.
"""
from __future__ import annotations

import json
import logging
from typing import Optional

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from auth import ADMIN_EMAILS, get_current_user, is_admin, require_admin
from db import pg
from routes._pro import require_pro_id
from services import mailer, plan_catalog, plan_guard, plans, web_leads

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/plan", tags=["plan"])
admin_router = APIRouter(prefix="/admin", tags=["admin-plans"])

UUID_RE = r"^[0-9a-fA-F-]{36}$"


def _iso(v):
    return v.isoformat() if v is not None else None


async def _event(pro_id: str, actor: Optional[dict], action: str, detail: dict, con=None) -> None:
    run = con.execute if con is not None else pg.execute
    await run(
        "insert into plan_events (pro_id, actor_id, actor_email, action, detail) "
        "values ($1, $2, $3, $4, $5::jsonb)",
        pro_id, (actor or {}).get("id"), (actor or {}).get("email"), action,
        json.dumps(detail, default=str))


def _state_out(row: dict, eff: plans.Effective, names: dict) -> dict:
    return {
        "plan": eff.plan, "plan_name": names.get(eff.plan, eff.plan),
        "status": eff.status, "stored_status": row.get("plan_status"),
        "trial_ends_at": _iso(row.get("trial_ends_at")),
        "days_left": eff.days_left, "read_only": eff.read_only,
        "unlimited": eff.unlimited,
        "ended_since": _iso(eff.ended_since),
        # Which wording an ended state takes: "trial" (Testphase beendet) or
        # "plan" (a paid plan an admin ended).
        "ended_kind": eff.ended_kind,
        "activated_at": _iso(row.get("plan_activated_at")),
    }


# ── tenant ─────────────────────────────────────────────────────────────

@router.get("")
async def my_plan(user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    shaped = await plan_catalog.items()
    names = plan_catalog.names(shaped)
    if not await plan_guard.ready():
        # Code deployed before migration 098: nothing is limited yet, so the
        # app shows no banner and no usage rather than an error.
        return {"plan": None, "plan_name": None, "status": "unknown", "stored_status": None,
                "trial_ends_at": None, "days_left": None, "read_only": False,
                "unlimited": True, "ended_since": None, "ended_kind": None,
                "activated_at": None, "features": {f: True for f in plans.FEATURES},
                "usage": {}, "held_enquiries": 0, "widget_plans": [], "projects_plans": [],
                "open_request": None, "migrated": False}
    row = await plan_guard.row_for(pro_id) or {}
    eff = plans.effective(plan_guard.state_of(row, is_admin(user)), plan_guard.now())
    req = await pg.fetchrow(
        "select id::text as id, plan, created_at from plan_requests "
        "where pro_id = $1 and done_at is null", pro_id)
    return {
        **_state_out(row, eff, names),
        "features": {f: eff.feature(f) for f in plans.FEATURES},
        "usage": plans.usage(eff, await plan_guard.counts(pro_id)),
        "held_enquiries": await web_leads.held_count(pro_id),
        "widget_plans": [{"key": k, "name": names.get(k, k)} for k in plans.plans_with("widget")],
        "projects_plans": [{"key": k, "name": names.get(k, k)} for k in plans.plans_with("projects")],
        "open_request": ({"id": req["id"], "plan": req["plan"],
                          "plan_name": names.get(req["plan"], req["plan"]),
                          "created_at": _iso(req["created_at"])} if req else None),
    }


@router.get("/catalog")
async def plan_catalogue(_: dict = Depends(get_current_user)):
    return {"plans": await plan_catalog.items()}


class PlanRequestIn(BaseModel):
    plan: str = Field(pattern="^(solo|team|solo_plus|team_plus)$")


async def _notify_admins(business: str, plan_name: str, requester: dict) -> None:
    """In-app for every admin, plus mail when a mailer is configured. Best
    effort: the request is stored either way."""
    title = f"Plan-Anfrage: {business or 'ein Betrieb'} möchte {plan_name}"
    body = f"{business or 'Ein Betrieb'} hat den Plan {plan_name} angefragt."
    try:
        admins = await pg.fetch(
            "select u.id, u.email::text as email, u.name from users u "
            "where u.deleted_at is null and (u.role = 'admin' or (u.is_email_verified "
            "and lower(u.email::text) = any($1::text[])))", sorted(ADMIN_EMAILS))
    except Exception:  # noqa: BLE001
        logger.exception("plan request: admin lookup failed")
        return
    for a in admins:
        if str(a["id"]) == str(requester.get("id")):
            continue
        try:
            await pg.execute(
                "insert into notifications (user_id, kind, title, body, link_to) "
                "values ($1, 'plan_request', $2, $3, '/admin?tab=plans')",
                a["id"], title[:200], body[:1000])
        except Exception:  # noqa: BLE001
            logger.exception("plan request: notification failed")
        if mailer.configured():
            try:
                await mailer.send(to=a["email"], subject=title[:200],
                                  text=f"{mailer.greeting(a['name'])}\n\n{body}\n")
            except Exception:  # noqa: BLE001
                logger.exception("plan request: mail failed")


@router.post("/request", status_code=201)
async def request_plan(body: PlanRequestIn, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    shaped = await plan_catalog.items()
    names = plan_catalog.names(shaped)
    if body.plan not in names:
        raise HTTPException(422, "Dieser Plan ist derzeit nicht verfügbar.")
    async with pg.transaction() as con:
        row = await con.fetchrow(
            "update plan_requests set plan = $2, created_at = now(), requested_by = $3 "
            "where pro_id = $1 and done_at is null returning id::text as id, plan, created_at",
            pro_id, body.plan, user["id"])
        if not row:
            try:
                row = await con.fetchrow(
                    "insert into plan_requests (pro_id, plan, requested_by) values ($1, $2, $3) "
                    "returning id::text as id, plan, created_at", pro_id, body.plan, user["id"])
            except asyncpg.UniqueViolationError:
                raise HTTPException(409, "Die Anfrage wurde gerade schon gesendet.")
        await _event(pro_id, user, "request", {"plan": body.plan}, con=con)
    business = await pg.fetchval("select business_name from pro_profiles where id = $1", pro_id)
    await _notify_admins(business or user.get("name") or "", names[body.plan], user)
    return {"id": row["id"], "plan": row["plan"], "plan_name": names[body.plan],
            "created_at": _iso(row["created_at"])}


# ── admin ──────────────────────────────────────────────────────────────

def _usage_columns(sections: dict) -> str:
    return ", ".join(
        "(" + sql.replace("$1", "p.id") + ") as " + name for name, sql in sections.items())


_LIST_SQL_TEMPLATE = """
select p.id::text as pro_id, p.business_name, u.email::text as email, u.name as owner_name,
       p.plan, p.plan_status, p.trial_ends_at, p.plan_ended_at, p.plan_activated_at,
       u.role, u.is_email_verified, p.created_at,
       {usage},
       (select count(*) from held_enquiries h where h.pro_id = p.id) as held,
       (select r.plan from plan_requests r where r.pro_id = p.id and r.done_at is null) as open_request,
       -- An earlier business with the same phone, UID, or name and postcode:
       -- a hint for the admin that this may be a second trial, never a block.
       (select coalesce(o.business_name, '—')
          from pro_profiles o join users ou on ou.id = o.user_id
         where o.id <> p.id and o.created_at < p.created_at
           and ((length(ltrim(regexp_replace(coalesce(u.phone, ''), '\\D', '', 'g'), '0')) >= 6
                 and ltrim(regexp_replace(coalesce(ou.phone, ''), '\\D', '', 'g'), '0')
                     = ltrim(regexp_replace(u.phone, '\\D', '', 'g'), '0'))
             or (nullif(upper(replace(coalesce(p.vat_id, ''), ' ', '')), '') is not null
                 and upper(replace(coalesce(o.vat_id, ''), ' ', '')) = upper(replace(p.vat_id, ' ', '')))
             or (nullif(lower(btrim(coalesce(p.business_name, ''))), '') is not null
                 and lower(btrim(coalesce(o.business_name, ''))) = lower(btrim(p.business_name))
                 and coalesce(o.business_postal_code, '') = coalesce(p.business_postal_code, '')))
         order by o.created_at limit 1) as repeat_of
  from pro_profiles p join users u on u.id = p.user_id
 where u.deleted_at is null
"""


@admin_router.get("/plans")
async def admin_plans(q: Optional[str] = None,
                      limit: int = Query(default=200, ge=1, le=500),
                      _: dict = Depends(require_admin)):
    args: list = []
    where = ""
    if q and q.strip():
        args.append(f"%{q.strip()}%")
        where = " and (p.business_name ilike $1 or u.email::text ilike $1 or u.name ilike $1)"
    args.append(limit)
    # Spam (migration 099) is not counted once the column exists.
    sections, _ = await plan_guard.section_sql()
    list_sql = _LIST_SQL_TEMPLATE.replace("{usage}", _usage_columns(sections))
    rows = await pg.fetch(list_sql + where + f" order by p.created_at desc limit ${len(args)}", *args)
    names = plan_catalog.names(await plan_catalog.items())
    t = plan_guard.now()
    out = []
    for r in rows:
        eff = plans.effective(plan_guard.state_of(r, is_admin(dict(r))), t)
        out.append({
            "pro_id": r["pro_id"], "business_name": r["business_name"], "email": r["email"],
            "owner_name": r["owner_name"],
            **_state_out(r, eff, names),
            "usage": plans.usage(eff, r),
            "held_enquiries": int(r["held"] or 0),
            "open_request": r["open_request"],
            "open_request_name": names.get(r["open_request"]) if r["open_request"] else None,
            "repeat_of": r["repeat_of"],
        })
    return {"businesses": out, "plans": [{"key": k, "name": names.get(k, k)} for k in plans.PAID_PLANS]}


async def _locked_profile(con, pro_id: str) -> dict:
    row = await con.fetchrow(
        "select id::text as pro_id, plan, plan_status, trial_ends_at, plan_ended_at "
        "from pro_profiles where id::text = $1 for update", pro_id)
    if not row:
        raise HTTPException(404, "Betrieb nicht gefunden")
    return dict(row)


def _before(row: dict) -> dict:
    return {"plan": row["plan"], "status": row["plan_status"],
            "trial_ends_at": _iso(row["trial_ends_at"])}


class ActivateIn(BaseModel):
    plan: str = Field(pattern="^(solo|team|solo_plus|team_plus)$")


@admin_router.post("/plans/{pro_id}/activate")
async def admin_activate(pro_id: str, body: ActivateIn, admin: dict = Depends(require_admin)):
    async with pg.transaction() as con:
        before = await _locked_profile(con, pro_id)
        await con.execute(
            "update pro_profiles set plan = $2, plan_status = 'active', plan_activated_at = now(), "
            "plan_activated_by = $3, plan_ended_at = null where id::text = $1",
            pro_id, body.plan, admin["id"])
        await _event(pro_id, admin, "activate", {"plan": body.plan, "before": _before(before)}, con=con)
        # The business's open "Plan anfragen" is answered by this: closed,
        # and recorded like a request marked done by hand.
        req = await con.fetchrow(
            "update plan_requests set done_at = now(), done_by = $2 "
            "where pro_id::text = $1 and done_at is null returning id::text as id, plan",
            pro_id, admin["id"])
        if req:
            await _event(pro_id, admin, "request_done",
                         {"plan": req["plan"], "request_id": req["id"], "by": "activate"}, con=con)
    # Activating a plan releases every held enquiry at once. The plan is
    # active either way; one that could not be written stays held, is
    # reported, and goes with the next activation.
    release_failed = False
    try:
        released = await web_leads.release(pro_id)
    except Exception:  # noqa: BLE001
        logger.exception("plan activation: releasing held enquiries failed")
        released, release_failed = 0, True
    if released:
        await _event(pro_id, admin, "release", {"count": released})
    names = plan_catalog.names(await plan_catalog.items())
    try:
        from services.notify import notify_pro
        text = f"Ihr Plan {names.get(body.plan, body.plan)} ist aktiv."
        if released:
            text += (f" {released} wartende Anfrage steht jetzt in Anfragen." if released == 1
                     else f" {released} wartende Anfragen stehen jetzt in Anfragen.")
        await notify_pro(pro_id, kind="plan_active", title=f"Plan {names.get(body.plan, body.plan)} aktiv",
                         body=text, link_to="/anfragen" if released else "/billing",
                         personal_data=False)
    except Exception:  # noqa: BLE001 — the plan is active either way
        logger.exception("plan activation: notification failed")
    return {"ok": True, "plan": body.plan, "released": released,
            "release_failed": release_failed,
            "still_held": await web_leads.held_count(pro_id) if release_failed else 0}


class ExtendIn(BaseModel):
    days: int = Field(ge=1, le=plans.MAX_EXTEND_DAYS)


@admin_router.post("/plans/{pro_id}/extend")
async def admin_extend(pro_id: str, body: ExtendIn, admin: dict = Depends(require_admin)):
    async with pg.transaction() as con:
        before = await _locked_profile(con, pro_id)
        if before["plan_status"] == "active":
            raise HTTPException(409, "Der Betrieb hat einen aktiven Plan; eine Testphase gibt es "
                                     "nur ohne Plan.")
        row = await con.fetchrow(
            "update pro_profiles set plan = 'explorer', plan_status = 'trial', plan_ended_at = null, "
            "trial_ends_at = greatest(coalesce(trial_ends_at, now()), now()) "
            "+ make_interval(days => $2) where id::text = $1 returning trial_ends_at",
            pro_id, body.days)
        await _event(pro_id, admin, "extend", {"days": body.days, "before": _before(before),
                                               "trial_ends_at": _iso(row["trial_ends_at"])}, con=con)
    return {"ok": True, "trial_ends_at": _iso(row["trial_ends_at"])}


@admin_router.post("/plans/{pro_id}/end")
async def admin_end(pro_id: str, admin: dict = Depends(require_admin)):
    async with pg.transaction() as con:
        before = await _locked_profile(con, pro_id)
        await con.execute(
            "update pro_profiles set plan_status = 'ended', plan_ended_at = now() where id::text = $1",
            pro_id)
        await _event(pro_id, admin, "end", {"before": _before(before)}, con=con)
    return {"ok": True}


@admin_router.get("/plans/{pro_id}/events")
async def admin_plan_events(pro_id: str, _: dict = Depends(require_admin)):
    rows = await pg.fetch(
        "select id, action, detail, actor_email, created_at from plan_events "
        "where pro_id::text = $1 order by created_at desc, id desc limit 200", pro_id)
    return {"events": [{"id": r["id"], "action": r["action"],
                        "detail": web_leads.payload_json(r["detail"]),
                        "actor_email": r["actor_email"], "created_at": _iso(r["created_at"])}
                       for r in rows]}


@admin_router.get("/plan-requests")
async def admin_plan_requests(status: str = Query(default="open", pattern="^(open|done|all)$"),
                              _: dict = Depends(require_admin)):
    cond = {"open": "r.done_at is null", "done": "r.done_at is not null", "all": "true"}[status]
    rows = await pg.fetch(
        "select r.id::text as id, r.pro_id::text as pro_id, r.plan, r.created_at, r.done_at, "
        "p.business_name, u.email::text as email, p.plan as current_plan, p.plan_status, "
        "d.email::text as done_by_email "
        "from plan_requests r join pro_profiles p on p.id = r.pro_id "
        "join users u on u.id = p.user_id left join users d on d.id = r.done_by "
        f"where {cond} order by r.created_at desc limit 500")
    names = plan_catalog.names(await plan_catalog.items())
    return {"requests": [{**{k: r[k] for k in ("id", "pro_id", "plan", "business_name", "email",
                                               "current_plan", "plan_status", "done_by_email")},
                          "plan_name": names.get(r["plan"], r["plan"]),
                          "created_at": _iso(r["created_at"]), "done_at": _iso(r["done_at"])}
                         for r in rows]}


@admin_router.post("/plan-requests/{request_id}/done")
async def admin_plan_request_done(request_id: str, admin: dict = Depends(require_admin)):
    async with pg.transaction() as con:
        row = await con.fetchrow(
            "update plan_requests set done_at = now(), done_by = $2 "
            "where id::text = $1 and done_at is null returning pro_id::text as pro_id, plan",
            request_id, admin["id"])
        if not row:
            raise HTTPException(404, "Keine offene Anfrage")
        await _event(row["pro_id"], admin, "request_done", {"plan": row["plan"], "request_id": request_id},
                     con=con)
    return {"ok": True}
