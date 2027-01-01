"""Writing a business's stored plan (pro_profiles.plan / plan_status).

The one place that switches a plan on or off, used by the admin's plan desk
(routes/plan_routes.py) and by the Abo (services/abo.py), so both leave the
same trace in plan_events and release held enquiries alike. What a plan
allows is services/plans.py.
"""
from __future__ import annotations

import json
import logging
from typing import Optional

from db import pg
from repositories import staff
from services import plan_catalog, plans, web_leads

logger = logging.getLogger(__name__)


def _iso(v):
    return v.isoformat() if v is not None else None


async def event(pro_id: str, actor: Optional[dict], action: str, detail: dict, con=None) -> None:
    run = con.execute if con is not None else pg.execute
    await run(
        "insert into plan_events (pro_id, actor_id, actor_email, action, detail) "
        "values ($1, $2, $3, $4, $5::jsonb)",
        pro_id, (actor or {}).get("id"), (actor or {}).get("email"), action,
        json.dumps(detail, default=str))


async def locked_profile(con, pro_id: str) -> Optional[dict]:
    row = await con.fetchrow(
        "select id::text as pro_id, plan, plan_status, trial_ends_at, plan_ended_at "
        "from pro_profiles where id::text = $1 for update", pro_id)
    return dict(row) if row else None


def before(row: dict) -> dict:
    return {"plan": row["plan"], "status": row["plan_status"],
            "trial_ends_at": _iso(row["trial_ends_at"])}


async def activate(con, prev: dict, plan: str, actor: Optional[dict], **detail) -> None:
    """Switch the plan on inside the caller's transaction, `prev` being the
    locked profile. Call `after_activation` once it has committed."""
    pro_id = prev["pro_id"]
    await con.execute(
        "update pro_profiles set plan = $2, plan_status = 'active', plan_activated_at = now(), "
        "plan_activated_by = $3, plan_ended_at = null where id::text = $1",
        pro_id, plan, (actor or {}).get("id"))
    if not plans.MATRIX[plan]["team"]:
        await staff.end_all_sessions(con, pro_id)
    await event(pro_id, actor, "activate", {"plan": plan, "before": before(prev), **detail}, con=con)
    # The business's open "Plan anfragen" is answered by this: closed, and
    # recorded like a request marked done by hand.
    req = await con.fetchrow(
        "update plan_requests set done_at = now(), done_by = $2 "
        "where pro_id::text = $1 and done_at is null returning id::text as id, plan",
        pro_id, (actor or {}).get("id"))
    if req:
        await event(pro_id, actor, "request_done",
                    {"plan": req["plan"], "request_id": req["id"], "by": "activate"}, con=con)


async def end(con, prev: dict, actor: Optional[dict], **detail) -> None:
    await con.execute(
        "update pro_profiles set plan_status = 'ended', plan_ended_at = now() where id::text = $1",
        prev["pro_id"])
    await staff.end_all_sessions(con, prev["pro_id"])
    await event(prev["pro_id"], actor, "end", {"before": before(prev), **detail}, con=con)


async def after_activation(pro_id: str, plan: str, actor: Optional[dict]) -> dict:
    """Release every held enquiry at once and tell the business. The plan is
    active either way; an enquiry that could not be written stays held, is
    reported, and goes with the next activation."""
    release_failed = False
    try:
        released = await web_leads.release(pro_id)
    except Exception:  # noqa: BLE001
        logger.exception("plan activation: releasing held enquiries failed")
        released, release_failed = 0, True
    if released:
        await event(pro_id, actor, "release", {"count": released})
    names = plan_catalog.names(await plan_catalog.items())
    try:
        from services.notify import notify_pro
        text = f"Ihr Plan {names.get(plan, plan)} ist aktiv."
        if released:
            text += (f" {released} wartende Anfrage steht jetzt in Anfragen." if released == 1
                     else f" {released} wartende Anfragen stehen jetzt in Anfragen.")
        await notify_pro(pro_id, kind="plan_active", title=f"Plan {names.get(plan, plan)} aktiv",
                         body=text, link_to="/anfragen" if released else "/billing",
                         personal_data=False)
    except Exception:  # noqa: BLE001 — the plan is active either way
        logger.exception("plan activation: notification failed")
    return {"released": released, "release_failed": release_failed,
            "still_held": await web_leads.held_count(pro_id) if release_failed else 0}
