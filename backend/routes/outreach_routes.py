"""Outreach hardening (go-live Wave 2, migration 105): the owner's routes,
the confirmation link of an e-mail consent, and the work of three jobs.

Owner API (require_admin), prefix /api/outreach (plans.NOT_TENANT_PREFIXES):
  GET    /status                          campaign sender, grace period, retention (dry run)
  GET    /retention                       how many prospects the retention job would delete now
  POST   /prospects/{pid}/optin-mail      send (again) the confirmation link of a pending consent
  POST   /prospects/{pid}/objection-review  the owner checked a flagged objection: flag off, block stays
  GET    /campaigns/{cid}/builds          bulk preview builds: candidates, queue, cap, cost
  POST   /campaigns/{cid}/builds          queue a build for every candidate {expected}
  DELETE /campaigns/{cid}/builds          cancel what is still queued

Public (no login), prefix /api/campaign-open (plans.NOT_TENANT_PREFIXES):
  GET  /optin/{token}   what the confirmation page shows (does not redeem)
  POST /optin/{token}   {confirm: true}: redeem the link (single use)

Jobs (services/cron_jobs): objection_erasure (erase_due_objections),
prospect_retention (purge_retention), demo_build_queue (process_build_queue).

Prospects and campaigns are the owner's own data, not a tenant's: every
route here is admin only, and a business account gets 403
(tests/test_outreach_db.py).
"""
from __future__ import annotations

import asyncio
import logging
import os
from time import monotonic
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from auth import require_admin
from db import pg
from services import mailer, optin, outreach
from services import site_builder, site_builder_chat

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/outreach", tags=["outreach"])
public_router = APIRouter(prefix="/campaign-open", tags=["outreach"])

NOINDEX = {"X-Robots-Tag": "noindex, nofollow, noarchive", "Cache-Control": "no-store"}


def _site(request: Optional[Request] = None) -> str:
    env = (os.environ.get("FRONTEND_URL") or "").rstrip("/")
    if env or request is None:
        return env
    return str(request.base_url).rstrip("/")


async def _ready() -> None:
    if not await optin.ready():
        raise HTTPException(503, "Datenbank-Migration 105_outreach_hardening.sql fehlt")


# ── Status ─────────────────────────────────────────────────────────────

@router.get("/status")
async def status(_: dict = Depends(require_admin)):
    """The owner's decisions that are still environment variables, and
    whether campaign e-mail can go out from its own sender."""
    return {"campaign_sender": mailer.campaign_sender(), "email_block_reason": outreach.email_block_reason(),
            "campaign_sender_problem": mailer.campaign_sender_problem(),
            "mailer": mailer.configured(), "objection_grace_days": outreach.objection_grace_days(),
            "retention": await retention_info()}


# ── Retention of prospects who never answered ──────────────────────────

# A prospect is due when every one of these holds: no account, no consent
# (e-mail or phone), not blocked (an objection has its own path), never
# answered (stage, call-back, appointment, reply in any campaign, or a log
# entry that records an answer: a call that reached someone, an e-mail
# marked replied, any meeting, a call-back request), no follow-up planned
# for today or later, not in an open campaign, no site in the
# customer-sites registry, no account handover, no open invite, no build
# running or queued, not waiting for the owner's review or an objection
# erasure, and its last activity (or, never contacted, its import) lies more
# than PROSPECT_RETENTION_DAYS back. "not_interested" is an answer, and the
# reason not to write again: kept. Whether never-contacted imports belong in
# this is an owner decision (DEPLOY.md, "Owner decisions pending"); the
# screen says that they do.
_RETENTION_WHERE = """
p.user_id is null and p.consent_email_at is null and p.consent_phone_at is null
and not p.do_not_contact
and p.status not in ('replied', 'demo', 'trial', 'customer', 'not_interested', 'do_not_contact')
and coalesce(p.last_activity_at, p.created_at) < now() - make_interval(days => $1)
and (p.next_follow_up is null or p.next_follow_up < current_date)
and not exists (select 1 from prospect_activities a where a.prospect_id = p.id
                and ((a.kind = 'call' and a.outcome like 'reached%') or (a.kind = 'email' and a.outcome = 'replied')
                     or a.kind = 'meeting' or a.outcome = 'callback_request'))
and (p.invite_expires_at is null or p.invite_expires_at < now())
and p.objection_review_at is null and p.objection_erase_after is null
and not exists (select 1 from campaign_recipients r where r.prospect_id = p.id
                and (r.replied_at is not null or r.callback_at is not null or r.termin_at is not null
                     or r.state in ('callback', 'termin', 'customer')))
and not exists (select 1 from campaign_recipients r join campaigns c on c.id = r.campaign_id
                where r.prospect_id = p.id and c.status in ('draft', 'running', 'paused')
                and r.state not in ('removed', 'ended'))
and not exists (select 1 from prospect_build_queue q where q.prospect_id = p.id and q.status in ('queued', 'started'))
and not exists (select 1 from prospect_builds b where b.prospect_id = p.id
                and b.status in ('researching', 'building', 'finishing'))
__SITES__
"""


async def _retention_where() -> str:
    extra = []
    if await pg.fetchval("select to_regclass('customer_sites') is not null"):
        extra.append("and not exists (select 1 from customer_sites s where s.prospect_id = p.id)")
    if await pg.fetchval("select to_regclass('account_handovers') is not null"):
        extra.append("and not exists (select 1 from account_handovers h where h.prospect_id = p.id)")
    return _RETENTION_WHERE.replace("__SITES__", "\n".join(extra))


# How many due businesses the dry run lists by name (the count is all).
RETENTION_LIST = 100


async def retention_info() -> dict:
    """The dry run: how many prospects the retention job would delete now,
    and which (the oldest RETENTION_LIST by name, reference number and last
    activity), so the owner sees them before the nightly job runs. Off
    (PROSPECT_RETENTION_DAYS unset): nothing is counted or deleted."""
    days = outreach.retention_days()
    if not days or not await optin.ready():
        return {"enabled": False, "days": None, "due": None}
    where = await _retention_where()
    due = await pg.fetchval(f"select count(*) from prospects p where {where}", days)
    items = await pg.fetch(
        f"select p.id::text as id, p.name, p.ref_code, p.city, p.last_activity_at, p.created_at "
        f"from prospects p where {where} order by coalesce(p.last_activity_at, p.created_at) "
        f"limit {RETENTION_LIST}", days)
    return {"enabled": True, "days": days, "due": int(due or 0), "items": [dict(x) for x in items]}


@router.get("/retention")
async def retention(_: dict = Depends(require_admin)):
    return await retention_info()


RETENTION_BATCH = 200


async def purge_retention(budget_s: float = 30.0, progress: Optional[dict] = None) -> dict:
    """The prospect_retention job: delete the prospects that are due (with
    their demos, builds, log and campaign rows, which go with the row). An
    erasure record keeps the date, reason and reference number, without
    anyone's name. No block-list entry: the business did not object, a later
    import may find it again. Off when PROSPECT_RETENTION_DAYS is unset."""
    days = outreach.retention_days()
    if not days:
        return {"prospect_retention": "off"}
    if not await optin.ready():
        return {}
    started = monotonic()
    where = await _retention_where()
    deleted = 0
    more = False
    while True:
        if monotonic() - started > budget_s:
            more = True
            break
        async with pg.transaction() as con:
            ids = [r["id"] for r in await con.fetch(
                f"select p.id from prospects p where {where} "
                f"order by p.created_at limit {RETENTION_BATCH} for update skip locked", days)]
            # The campaigns keep a count: their figures are counted from the
            # rows that go with the prospect.
            await con.execute(
                "update campaigns c set retention_deleted = c.retention_deleted + x.n from ("
                "  select campaign_id, count(distinct prospect_id)::int as n from campaign_recipients "
                "  where prospect_id = any($1::uuid[]) group by campaign_id) x where c.id = x.campaign_id", ids)
            rows = await con.fetch("delete from prospects p where p.id = any($1::uuid[]) returning p.ref_code", ids)
            for r in rows:
                await con.execute(
                    "insert into prospect_erasures (ref_code, reason, keys_hashed) values ($1, $2, 0)",
                    r["ref_code"], f"Aufbewahrungsfrist abgelaufen ({days} Tage ohne Antwort und ohne Einwilligung)")
        deleted += len(rows)
        if progress is not None:
            progress["prospects_retention_deleted"] = deleted
        if len(ids) < RETENTION_BATCH:
            break
    return {"prospects_retention_deleted": deleted, "prospect_retention_left": more}


# ── Objection: erasure after the grace period ──────────────────────────

async def erase_due_objections(budget_s: float = 30.0, progress: Optional[dict] = None) -> dict:
    """The objection_erasure job: businesses that objected through their
    campaign link and whose grace period (OBJECTION_GRACE_DAYS) is over are
    erased (Art. 17), as an objection without a grace period is at once.
    One that has become an account or a customer in between is flagged for
    the owner instead."""
    if not await optin.ready():
        return {}
    from routes import campaign_routes as cr
    from routes import prospector_routes as pr
    started = monotonic()
    rows = await pg.fetch(
        "select id::text as id from prospects where objection_erase_after <= now() and do_not_contact "
        "and objection_review_at is null order by objection_erase_after limit 200")
    erased = flagged = failed = 0
    more = False
    for x in rows:
        if monotonic() - started > budget_s:
            more = True
            break
        try:
            cur = await pr._load(x["id"])
        except HTTPException:
            continue                      # erased with a duplicate a moment ago
        try:
            flag, gone = await _erase_one(cr, pr, cur)
        except Exception:  # noqa: BLE001 — one business must not stop the rest
            logger.exception("objection erasure failed for one business")
            failed += 1
            continue
        flagged += flag
        erased += gone
        if progress is not None:
            progress.update(objections_erased=erased, objections_flagged=flagged, objections_failed=failed)
    return {"objections_erased": erased, "objections_flagged": flagged, "objections_failed": failed,
            "objections_left": more}


async def _erase_one(cr, pr, cur: dict) -> tuple[int, int]:
    """One business whose grace period is over, in its own transaction:
    (flagged, erased)."""
    flagged = erased = 0
    async with pg.transaction() as con:
        group = await pr._erasure_group(con, cur)
        gids = [g["id"] for g in group]
        keep = await cr.keep_note(con, gids)
        cids = await con.fetch(
            "select distinct campaign_id::text as cid from campaign_recipients "
            "where prospect_id = any($1::uuid[])", gids)
        if keep:
            await con.execute(
                "update prospects set objection_review_at = now(), objection_review_note = $2, "
                "objection_erase_after = null where id = any($1::uuid[])", gids, keep)
            # Blocked since the objection: only a customer is known now
            # (the campaign recipient's state), not the earlier stage.
            await cr.keep_stages(con, {k: v for k, v in (await cr.kept_stages(con, gids)).items()
                                       if v == "customer"})
            flagged += 1
        else:
            for c in cids:
                await con.execute("update campaigns set objections_erased = objections_erased + 1 "
                                  "where id = $1::uuid", c["cid"])
                await con.execute(
                    "insert into campaign_events (campaign_id, kind, outcome, body) values ($1::uuid, 'state', "
                    "'objection_erased', 'Ein Betrieb hatte über den Link widersprochen – nach der Frist "
                    "gelöscht')", c["cid"])
            await pr.erase_in(con, cur, "Widerspruch (Art. 21) über den Kampagnen-Link, nach der Frist", None)
            erased += 1
    return flagged, erased


@router.post("/prospects/{pid}/objection-review")
async def objection_reviewed(pid: str, admin: dict = Depends(require_admin)):
    """The owner checked an objection of a business with an account or that
    is a customer: the flag goes, the block stays. Erasing it is the
    Prospector's own erase (DELETE /api/prospector/{pid})."""
    await _ready()
    try:
        row = await pg.fetchrow("select objection_review_at, objection_review_note from prospects "
                                "where id = $1::uuid", pid)
    except Exception:  # noqa: BLE001 — a malformed id is a missing one
        row = None
    if not row:
        raise HTTPException(404, "Prospect not found")
    if not row["objection_review_at"]:
        raise HTTPException(409, "Für diesen Betrieb ist kein Widerspruch zu prüfen.")
    from services import prospect_guard as guard
    async with pg.transaction() as con:
        # The flag was set on every row of the business (its duplicates
        # too): the review clears it on all of them.
        gids = await guard.twin_group(con, [pid]) or [pid]
        done = await con.fetch(
            "update prospects set objection_review_at = null, objection_review_note = null "
            "where id = any($1::uuid[]) and objection_review_at is not null returning id::text as id", gids)
        await con.execute(
            "insert into prospect_activities (prospect_id, kind, outcome, body, created_by) "
            "select unnest($1::uuid[]), 'objection', 'objection_reviewed', $2, $3::uuid",
            [r["id"] for r in done] or [pid],
            "Widerspruch geprüft: Kundendaten bleiben, Werbung bleibt gesperrt", admin.get("id"))
    return {"ok": True, "cleared": len(done)}


# ── Double opt-in: the owner's resend, the public link ─────────────────

@router.post("/prospects/{pid}/optin-mail")
async def optin_mail(pid: str, request: Request, admin: dict = Depends(require_admin)):
    """Send the confirmation link (again) for the business's pending e-mail
    consent: a new link, the old one stops working. Only when campaign
    e-mail may go out at all."""
    await _ready()
    try:
        p = await pg.fetchrow(
            "select consent_email_at, email_consent_address::text as ca, email_optin_confirmed_at, do_not_contact "
            "from prospects where id = $1::uuid", pid)
    except Exception:  # noqa: BLE001
        p = None
    if not p:
        raise HTTPException(404, "Prospect not found")
    if p["do_not_contact"]:
        raise HTTPException(409, "Dieser Betrieb hat widersprochen.")
    if not p["consent_email_at"] or not p["ca"]:
        raise HTTPException(409, {"code": "no_consent_address", "detail": "Keine E-Mail-Einwilligung mit Adresse."})
    if p["email_optin_confirmed_at"]:
        raise HTTPException(409, {"code": "confirmed", "detail": "Die Einwilligung ist schon bestätigt."})
    why = optin.blocked_reason(await pg.fetchrow("select * from campaign_settings where id = 1") or {})
    if why:
        raise HTTPException(409, {"code": why, "detail": {
            "email_off": "E-Mail-Versand für Kampagnen ist ausgeschaltet.",
            "no_sender": outreach.email_block_reason() or outreach.NO_SENDER_REASON,
            "no_mailer": outreach.NO_MAILER_REASON}[why]})
    last = await pg.fetchrow(
        "select source, wording_version, wording, recipient_id::text as rid, requested_ip_hash from "
        "prospect_email_optins where prospect_id = $1::uuid and lower(address::text) = lower($2) "
        "order by requested_at desc limit 1", pid, p["ca"])
    async with pg.transaction() as con:
        if last:
            src, version, words = last["source"], last["wording_version"], last["wording"]
        else:
            # A consent from before migration 105: its way in from the log
            # (the form's v1 words, the owner's record, or 'legacy').
            src, version, words = await optin.origin(con, pid)
        oid = await optin.record(
            con, prospect_id=pid, address=p["ca"], source=src, wording_version=version, wording=words,
            ip_hash=(last or {}).get("requested_ip_hash"), by=admin.get("id"),
            recipient_id=(last or {}).get("rid"))
    if not oid:
        raise HTTPException(409, {"code": "optin_recent",
                                  "detail": f"Der Bestätigungslink ging erst vor Kurzem raus. Ein neuer ist frühestens "
                                            f"{outreach.OPTIN_RESEND_MINUTES} Minuten danach möglich."})
    st = await optin.send(oid, _site(request))
    return {"ok": st == mailer.SENT, "status": st, "to": p["ca"]}


class ConfirmIn(BaseModel):
    confirm: bool


@public_router.get("/optin/{token}")
async def optin_info(token: str):
    return Response(content=_json(await optin.lookup(token)), media_type="application/json", headers=NOINDEX)


@public_router.post("/optin/{token}")
async def optin_confirm(token: str, body: ConfirmIn, request: Request):
    if not body.confirm:
        raise HTTPException(422, "confirm")
    from routes import site_open_routes
    res = await optin.confirm(token, site_open_routes._ip_hash(request))
    code = {"confirmed": 200, "expired": 410, "wrong_address": 409}.get(res["state"], 404)
    return Response(content=_json(res), status_code=code, media_type="application/json", headers=NOINDEX)


def _json(o) -> str:
    import json
    return json.dumps(o, ensure_ascii=False, default=str)


# ── Bulk preview builds from a campaign file ───────────────────────────

# Recipients of the campaign who would get a preview build: still in the
# campaign, not blocked, no preview at all (a live one, or one kept for a
# customer), no build running, none queued.
_CANDIDATES = """
select distinct p.id::text as id from campaign_recipients r join prospects p on p.id = r.prospect_id
 where r.campaign_id = $1::uuid and r.state not in ('removed', 'ended', 'no_interest')
   and not p.do_not_contact and p.status not in ('do_not_contact', 'customer') and p.user_id is null
   and not exists (select 1 from prospect_demos d where d.prospect_id = p.id and d.kind = 'site'
                   and d.delete_after >= current_date)
   and not exists (select 1 from prospect_builds b where b.prospect_id = p.id
                   and b.status in ('researching', 'building', 'finishing'))
   and not exists (select 1 from prospect_build_queue q where q.prospect_id = p.id
                   and q.status in ('queued', 'started'))
"""


# Why a queue entry needs no build any more (the candidate rule above, read
# again when the job gets to it), as a reason code, or null. The entry is
# then skipped with that reason, before any money is spent: the business
# objected, has an account or is a customer, the campaign was deleted or
# finished, the recipient was removed, ended or said no, or it has a preview
# by now.
_STALE_REASON = """
case
  when p.do_not_contact or p.status = 'do_not_contact' then 'blocked'
  when p.user_id is not null or p.status = 'customer' then 'customer'
  when q.campaign_id is null then 'campaign_gone'
  when c.status = 'done' then 'campaign_done'
  when not exists (select 1 from campaign_recipients r where r.campaign_id = q.campaign_id
                   and r.prospect_id = q.prospect_id and r.state not in ('removed', 'ended', 'no_interest'))
    then 'recipient_gone'
  when exists (select 1 from prospect_demos d where d.prospect_id = p.id and d.kind = 'site'
               and d.delete_after >= current_date) then 'has_demo'
end
"""


async def skip_stale(status: str = "queued", entry: Optional[str] = None) -> int:
    """Mark queue entries (all with `status`, or the one `entry`) that need
    no build any more as skipped, with the reason. Returns how many."""
    rows = await pg.fetch(
        f"with v as (select q.id, {_STALE_REASON} as why from prospect_build_queue q "
        "join prospects p on p.id = q.prospect_id left join campaigns c on c.id = q.campaign_id "
        "where q.status = $1 and ($2::uuid is null or q.id = $2::uuid)) "
        "update prospect_build_queue q set status = 'skipped', finished_at = now(), reason = v.why "
        "from v where v.id = q.id and v.why is not null and q.status = $1 returning q.id", status, entry)
    return len(rows)


# A claimed entry whose start was cut off (the job's time limit, the
# platform's, a database error) is looked at again after this long.
INTERRUPTED_AFTER_MIN = 10


async def recover_interrupted() -> dict:
    """Entries left 'started' without a build: the start was cut off between
    the claim and writing the build's id, or the build row is gone. A build
    of that business begun since the claim is attached; otherwise the entry
    goes back to the queue once (the candidate rule is read again before it
    starts), and a second interruption marks it failed."""
    attached = await pg.fetchval(
        "with u as (update prospect_build_queue q set build_id = ("
        "  select b.id from prospect_builds b where b.prospect_id = q.prospect_id "
        "  and b.started_at >= q.started_at - interval '1 minute' order by b.started_at desc limit 1) "
        "where q.status = 'started' and q.build_id is null and q.started_at < now() - make_interval(mins => $1) "
        "and exists (select 1 from prospect_builds b where b.prospect_id = q.prospect_id "
        "            and b.started_at >= q.started_at - interval '1 minute') returning 1) "
        "select count(*) from u", INTERRUPTED_AFTER_MIN)
    failed = await pg.fetchval(
        "with u as (update prospect_build_queue set status = 'failed', finished_at = now(), "
        "reason = 'Start zweimal unterbrochen' where status = 'started' and build_id is null "
        "and started_at < now() - make_interval(mins => $1) and reason = 'interrupted' returning 1) select count(*) from u",
        INTERRUPTED_AFTER_MIN)
    requeued = await pg.fetchval(
        "with u as (update prospect_build_queue set status = 'queued', started_at = null, reason = 'interrupted' "
        "where status = 'started' and build_id is null and started_at < now() - make_interval(mins => $1) returning 1) "
        "select count(*) from u", INTERRUPTED_AFTER_MIN)
    return {"builds_attached": int(attached or 0), "builds_requeued": int(requeued or 0),
            "builds_interrupted_failed": int(failed or 0)}


async def _campaign(cid: str) -> dict:
    try:
        c = await pg.fetchrow("select id::text as id, name, status from campaigns where id = $1::uuid", cid)
    except Exception:  # noqa: BLE001
        c = None
    if not c:
        raise HTTPException(404, "Campaign not found")
    return c


async def build_overview(cid: str) -> dict:
    cands = await pg.fetch(_CANDIDATES, cid)
    q = {r["status"]: r["n"] for r in await pg.fetch(
        "select status, count(*)::int as n from prospect_build_queue where campaign_id = $1::uuid group by status", cid)}
    paid = not site_builder_chat.configured()
    lim, use = await site_builder.limits(pg), await site_builder.usage(pg)
    done = await pg.fetchrow(
        "select avg(cost_usd)::float8 as avg, count(*)::int as n from prospect_builds "
        "where status = 'done' and cost_usd is not null and coalesce(mode, 'api') <> 'chat'")
    n = len(cands)
    cost = outreach.build_cost(n=n, paid=paid, per_build_usd=site_builder.budget_usd(),
                               monthly_usd=lim["monthly_usd"], month_used_usd=use["month_usd"],
                               avg_cost_usd=(done or {}).get("avg"), finished=(done or {}).get("n") or 0)
    why = None
    try:
        why = await site_builder.capacity_error(pg, paid=paid)
    except Exception:  # noqa: BLE001 — shown as unknown, never a 500
        why = None
    return {"candidates": n, "queue": {k: q.get(k, 0) for k in
                                       ("queued", "started", "done", "failed", "skipped", "cancelled")},
            "cost": cost, "limits": {**lim, "running": use["running"]}, "waiting_reason": why,
            "builder": site_builder_chat.configured() or not site_builder.missing_config()}


@router.get("/campaigns/{cid}/builds")
async def builds(cid: str, _: dict = Depends(require_admin)):
    await _ready()
    await _campaign(cid)
    return await build_overview(cid)


class QueueIn(BaseModel):
    # The number the owner saw in the preview: a different number now (a
    # business added, a preview finished) is asked again, not queued blind.
    expected: int = Field(ge=0, le=5000)


@router.post("/campaigns/{cid}/builds")
async def queue_builds(cid: str, body: QueueIn, admin: dict = Depends(require_admin)):
    await _ready()
    c = await _campaign(cid)
    if c["status"] == "done":
        raise HTTPException(409, "Diese Kampagne ist abgeschlossen.")
    async with pg.transaction() as con:
        cands = [r["id"] for r in await con.fetch(_CANDIDATES, cid)]
        if len(cands) != body.expected:
            raise HTTPException(409, {"code": "changed", "expected": len(cands),
                                      "detail": f"Inzwischen wären es {len(cands)} Vorschauen – bitte neu bestätigen."})
        n = await con.fetchval(
            "with i as (insert into prospect_build_queue (campaign_id, prospect_id, queued_by) "
            "select $1::uuid, x, $3::uuid from unnest($2::uuid[]) x "
            "on conflict (prospect_id) where status in ('queued', 'started') do nothing returning 1) "
            "select count(*) from i", cid, cands, admin.get("id"))
        if n:
            await con.execute(
                "insert into campaign_events (campaign_id, kind, outcome, body, created_by) "
                "values ($1::uuid, 'campaign', 'builds_queued', $2, $3::uuid)", cid,
                f"{n} Vorschau-Builds in die Warteschlange gestellt", admin.get("id"))
    out = await build_overview(cid)
    out["added"] = int(n or 0)
    return out


@router.delete("/campaigns/{cid}/builds")
async def cancel_builds(cid: str, admin: dict = Depends(require_admin)):
    """Cancel what is still queued. A build that already started runs on."""
    await _ready()
    await _campaign(cid)
    n = await pg.fetchval(
        "with u as (update prospect_build_queue set status = 'cancelled', reason = 'owner', finished_at = now() "
        "where campaign_id = $1::uuid and status = 'queued' returning 1) select count(*) from u", cid)
    if n:
        await pg.execute(
            "insert into campaign_events (campaign_id, kind, outcome, body, created_by) "
            "values ($1::uuid, 'campaign', 'builds_cancelled', $2, $3::uuid)", cid,
            f"{n} wartende Vorschau-Builds abgebrochen", admin.get("id"))
    out = await build_overview(cid)
    out["cancelled"] = int(n or 0)
    return out


# A start takes the research (up to 25 s) and the session start: none begins
# with less than this left of the job's budget.
START_NEEDS_S = 35.0
POLL_CAP_S = 9.5


async def start_one(pid: str, by: Optional[str]) -> dict:
    """Start one build (replaced in tests). Raises HTTPException when no
    build may start."""
    from routes import prospector_routes as pr
    return await pr.begin_build(pid, {"id": by}, (_site() or "") + "/api")


async def _advance_running(started: float, budget_s: float, res: dict) -> None:
    """Builds that only move when polled (API builds): the queue's job polls
    them, as the drawer would."""
    from routes import prospector_routes as pr
    if site_builder.missing_config():
        return
    store = site_builder.PgJobStore(pg)
    rows = await pg.fetch(
        "select b.id::text as id, b.prospect_id::text as pid from prospect_build_queue q "
        "join prospect_builds b on b.id = q.build_id where q.status = 'started' "
        "and b.status in ('researching', 'building', 'finishing') and coalesce(b.mode, 'api') <> 'chat'")
    for x in rows:
        if monotonic() - started > budget_s - POLL_CAP_S:
            break
        job = await store.get(x["id"])
        try:
            await asyncio.wait_for(site_builder.advance(store, site_builder.make_client, job,
                                                        starter=pr._build_starter(x["pid"])), POLL_CAP_S)
            res["builds_polled"] = res.get("builds_polled", 0) + 1
        except asyncio.TimeoutError:
            pass
        except Exception:  # noqa: BLE001 — the next run tries again
            logger.warning("bulk build: poll failed")


async def process_build_queue(budget_s: float = 50.0, progress: Optional[dict] = None) -> dict:
    """The demo_build_queue job: recover entries whose start was cut off,
    poll the queue's running builds, close the entries whose build ended,
    skip entries that need no build any more (_STALE_REASON), and start
    queued builds while the monthly build budget and the concurrency limit
    allow (site_builder.capacity_error) and the job's time lasts. What
    cannot start waits, with the reason."""
    if not await optin.ready():
        return {}
    started = monotonic()
    res: dict = {"builds_started": 0, "builds_skipped": 0}
    res.update(await recover_interrupted())
    await _advance_running(started, budget_s, res)
    # Entries whose build ended.
    closed = await pg.fetchval(
        "with u as (update prospect_build_queue q set status = case when b.status = 'done' then 'done' else 'failed' end, "
        "finished_at = now(), reason = left(b.error, 300) from prospect_builds b "
        "where q.build_id = b.id and q.status = 'started' and b.status in ('done', 'failed') returning 1) "
        "select count(*) from u")
    res["builds_closed"] = int(closed or 0)
    # Entries that need no build any more, whatever the capacity.
    res["builds_skipped"] += await skip_stale()
    paid = not site_builder_chat.configured()
    if paid and site_builder.missing_config():
        # Not set up: the queue waits, nothing is marked failed.
        if await pg.fetchval("select exists (select 1 from prospect_build_queue where status = 'queued')"):
            res["waiting_reason"] = "Website-Builder nicht eingerichtet"
        res["builds_queued"] = int(await pg.fetchval(
            "select count(*) from prospect_build_queue where status = 'queued'") or 0)
        return res
    while monotonic() - started < budget_s - (START_NEEDS_S if paid else 5.0):
        try:
            await site_builder.expire_stuck(pg)
            why = await site_builder.capacity_error(pg, paid=paid)
        except Exception:  # noqa: BLE001
            why = "Website-Builder nicht eingerichtet"
        if why:
            res["waiting_reason"] = why
            break
        async with pg.transaction() as con:
            nxt = await con.fetchrow(
                "update prospect_build_queue set status = 'started', started_at = now() where id = ("
                "  select id from prospect_build_queue where status = 'queued' order by queued_at "
                "  for update skip locked limit 1) "
                "returning id::text as id, prospect_id::text as pid, queued_by::text as by")
        if not nxt:
            break
        # From the claim on, the entry is settled on every path: started
        # with its build, skipped, failed, or back in the queue. An
        # exception or a cancellation (the job's time limit) puts it back.
        settled = False
        try:
            # The candidate rule once more, right before money is spent.
            if await skip_stale("started", nxt["id"]):
                res["builds_skipped"] += 1
                settled = True
                continue
            try:
                job = await start_one(nxt["pid"], nxt["by"])
            except HTTPException as exc:
                if exc.status_code == 429:
                    # A ceiling reached between the check and the start: back
                    # in the queue, it waits for the next run.
                    await pg.execute("update prospect_build_queue set status = 'queued', started_at = null "
                                     "where id = $1::uuid", nxt["id"])
                    settled = True
                    res["waiting_reason"] = str(exc.detail)
                    break
                await pg.execute("update prospect_build_queue set status = 'failed', finished_at = now(), "
                                 "reason = $2 where id = $1::uuid", nxt["id"], str(exc.detail)[:300])
                settled = True
                continue
            except Exception as exc:  # noqa: BLE001
                logger.exception("bulk build: start failed")
                await pg.execute("update prospect_build_queue set status = 'failed', finished_at = now(), "
                                 "reason = $2 where id = $1::uuid", nxt["id"], type(exc).__name__)
                settled = True
                continue
            bid = (job or {}).get("id")
            failed = (job or {}).get("status") == "failed"
            await pg.execute(
                "update prospect_build_queue set build_id = $2::uuid, status = $3, reason = $4, "
                "finished_at = case when $3 = 'failed' then now() end where id = $1::uuid",
                nxt["id"], bid, "failed" if failed else "started",
                ((job or {}).get("error") or None) if failed else None)
            settled = True
            res["builds_started"] += 0 if failed else 1
            if progress is not None:
                progress.update(builds_started=res["builds_started"])
        finally:
            if not settled:
                # Cut off after the claim: a build begun meanwhile is found
                # by recover_interrupted; without one the entry waits again.
                try:
                    await pg.execute(
                        "update prospect_build_queue q set "
                        "status = case when q.reason = 'interrupted' then 'failed' else 'queued' end, "
                        "started_at = case when q.reason = 'interrupted' then q.started_at end, "
                        "finished_at = case when q.reason = 'interrupted' then now() end, "
                        "reason = case when q.reason = 'interrupted' then 'Start zweimal unterbrochen' "
                        "  else 'interrupted' end "
                        "where id = $1::uuid and status = 'started' and build_id is null "
                        "and not exists (select 1 from prospect_builds b where b.prospect_id = q.prospect_id "
                        "                and b.started_at >= q.started_at - interval '1 minute')", nxt["id"])
                except Exception:  # noqa: BLE001 — recover_interrupted catches it next run
                    logger.warning("bulk build: could not put an interrupted entry back")
    res["builds_queued"] = int(await pg.fetchval("select count(*) from prospect_build_queue where status = 'queued'") or 0)
    return res
