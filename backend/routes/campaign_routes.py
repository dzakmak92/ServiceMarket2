"""Kampagnen (owner only) and the public preview page a letter points to.

Owner API (require_admin), prefix /api/campaigns:
  GET    ""                          list with figures (each business counted once)
  POST   ""                          new draft {name, area?, country?, prospect_ids?}
  GET    /settings · PUT /settings   the sender shown in letters and e-mails, the
                                     switch for campaign e-mail (off by default) and
                                     for presumed consent to call German businesses
  GET    /templates                  texts per channel, with use and A/B figures
  POST   /templates · PATCH /templates/{tid} · POST /templates/{tid}/copy · DELETE /templates/{tid}
  GET    /variables                  the {{variables}} a text can use
  GET    /email-backlog              what switching e-mail on would send at once (sends nothing)
  POST   /tick                       run due e-mail steps now (also hourly: the campaign_tick job,
                                     services/cron_jobs, /api/cron/campaign_tick; never from a GET)
  GET    /{cid}                      the file: steps (dates, per-step counts), recipients, figures
  PATCH  /{cid}                      name, area, country, start_at, end_on
  DELETE /{cid}                      a draft only
  PUT    /{cid}/steps                replace the steps (draft or paused)
  POST   /{cid}/start · /pause · /resume · /finish
  POST   /{cid}/recipients           {prospect_ids}
  PATCH  /{cid}/recipients/{rid}     outcome {state, termin_at?, note?}
  DELETE /{cid}/recipients/{rid}     a draft drops the row; a started campaign marks it removed
  POST   /{cid}/recipients/{rid}/events   {kind call|note|reply|returned, outcome?, body?, step_n?};
                                     returned stops every later letter and postcard to the business
                                     until its address is corrected (migration 102)
  POST   /{cid}/recipients/{rid}/invite   invite link for the business (Prospector's invite), logged here
  POST   /{cid}/recipients/{rid}/invite/send  the same, e-mailed to the address with consent
  POST   /{cid}/recipients/{rid}/email/{n} {action confirm|release}: an e-mail whose sending is unclear
  GET    /{cid}/preview?rid=&template_id=  a text filled in for one business
  GET    /{cid}/print?step=&rids=    printable letters/postcards (A4/A6, QR code)
  POST   /{cid}/steps/{n}/printed    {recipient_ids}: the batch went in the post
  GET    /{cid}/events               the log, newest first
  GET    /{cid}/export.csv

Public API (no login), prefix /api/campaign-open:
  GET  /{code}            what the preview page shows; counts a visit
  GET  /{code}/demo       the business's preview website (sandboxed HTML)
  POST /{code}/callback   call-back request, optional consent ticks; an e-mail consent
                          gets its confirmation link (double opt-in, services/optin)
  POST /{code}/objection  objection: blocked at once and for good; erased at once, after
                          OBJECTION_GRACE_DAYS, or (account, customer) flagged for the owner
  GET/POST /optin/{token} the confirmation link of an e-mail consent (routes/outreach_routes)

Every step and every business goes through services.campaigns.decide(): the
contact rules of the Prospector (channels()), the block list, the data the
channel needs, the step's audience. Nothing here sends an e-mail unless the
owner switched campaign e-mail on, and then only to the address a business
gave its consent for; each e-mail step goes to a business at most once (a
unique claim, migration 096). Nothing prints a letter for a business that
objected.
"""
from __future__ import annotations

import csv
import html
import io
import logging
import os
from datetime import date, datetime, time, timedelta, timezone
from time import monotonic
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field

import auth
from auth import require_admin
from db import pg
from routes import owner_catalog_routes as owner_cat
from routes import prospector_routes as pr
from services import admin_audit
from services import campaigns as cmp
from services import local_time, mailer, optin
from services import outreach
from services import prospect_guard as guard
from services import prospect_sales as sales
from services import trades

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/campaigns", tags=["campaigns"])
public_router = APIRouter(prefix="/campaign-open", tags=["campaigns"])

NOINDEX = {"X-Robots-Tag": "noindex, nofollow, noarchive", "Cache-Control": "no-store"}


def _site(request: Request) -> str:
    return (os.environ.get("FRONTEND_URL") or str(request.base_url)).rstrip("/")


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ── Shared reads ───────────────────────────────────────────────────────

async def _prices() -> dict:
    cat = owner_cat._merge(owner_cat._base(), await owner_cat._rows())
    out = {}
    for g in cat["groups"]:
        for i in g.get("items", []):
            out[i["key"]] = i.get("price")
    return out


def _privacy_block() -> Optional[str]:
    return (owner_cat._base().get("outreach") or {}).get("privacy_block")


async def _settings() -> dict:
    row = await pg.fetchrow("select * from campaign_settings where id = 1")
    return row or {}


async def _campaign(cid: str) -> dict:
    try:
        c = await pg.fetchrow("select c.*, c.id::text as id from campaigns c where c.id = $1::uuid", cid)
    except Exception:  # noqa: BLE001 — a malformed id is a missing one
        c = None
    if not c:
        raise HTTPException(404, "Campaign not found")
    return c


async def _steps(cid: str) -> list[dict]:
    return await pg.fetch(
        "select s.*, s.id::text as id, s.template_id::text as template_id, "
        "s.template_b_id::text as template_b_id, t.name as template_name, tb.name as template_b_name "
        "from campaign_steps s left join campaign_templates t on t.id = s.template_id "
        "left join campaign_templates tb on tb.id = s.template_b_id "
        "where s.campaign_id = $1::uuid order by s.n", cid)


RECIPIENT_SQL = """
select r.id::text as id, r.prospect_id::text as prospect_id, r.code, r.variant, r.state, r.ended_reason,
       r.visits, r.first_visit_at, r.last_visit_at, r.replied_at, r.callback_at, r.callback_note,
       r.termin_at, r.added_at,
       p.name, p.owner_name, p.street, p.address, p.postal_code, p.city, p.region, p.country,
       p.phone, p.email::text as email, p.website, p.web_label, p.web_score, p.rating::float8 as rating,
       p.review_count, p.legal_form, p.sole_proprietor, p.status, p.do_not_contact,
       p.consent_email_at, p.consent_phone_at, p.category_key, p.ref_code, p.source,
       p.email_consent_address::text as email_consent_address, p.user_id::text as user_id,
       p.invite_expires_at, p.linked_at,
       -- migration 102, read through jsonb so the file still opens before it
       (to_jsonb(p) ->> 'invite_created_at')::timestamptz as invite_created_at,
       (to_jsonb(p) ->> 'letter_returned_at')::timestamptz as letter_returned_at,
       to_jsonb(p) ->> 'letter_returned_note' as letter_returned_note,
       -- migration 105: the double opt-in of the e-mail consent, and an
       -- objection that waits for its grace period or for the owner.
       (to_jsonb(p) ->> 'email_optin_confirmed_at')::timestamptz as email_optin_confirmed_at,
       (to_jsonb(p) ->> 'objection_erase_after')::timestamptz as objection_erase_after,
       (to_jsonb(p) ->> 'objection_review_at')::timestamptz as objection_review_at,
       to_jsonb(p) ->> 'objection_review_note' as objection_review_note,
       -- The owner's file also shows a demo kept past its 60 days for a
       -- customer (sales.demo_live_sql, filled in per call, the website handover); its public link is
       -- closed then (_by_code), so it has no end date, does not count as a
       -- preview a letter can point to, and is marked demo_kept.
       d.id::text as demo_id,
       case when d.delete_after >= current_date then d.delete_after end as demo_until,
       (d.id is not null and d.delete_after < current_date) as demo_kept
  from campaign_recipients r
  join prospects p on p.id = r.prospect_id
  left join lateral (
    select dd.id, dd.delete_after from prospect_demos dd
     where dd.prospect_id = p.id and dd.kind = 'site' and __DEMO_LIVE__
     order by (dd.delete_after >= current_date) desc, dd.created_at desc limit 1) d on true
"""


async def _recipient_sql() -> str:
    """RECIPIENT_SQL with the demo rule of this moment: the customer-sites
    clause joins once migration 103 is there (sales.sites_ready)."""
    await sales.sites_ready(pg)
    return RECIPIENT_SQL.replace("__DEMO_LIVE__", sales.demo_live_sql("dd"))


async def _recipients(cid: str, rid: Optional[str] = None) -> list[dict]:
    if rid:
        rows = await pg.fetch(await _recipient_sql() + " where r.campaign_id = $1::uuid and r.id = $2::uuid", cid, rid)
    else:
        rows = await pg.fetch(await _recipient_sql() + " where r.campaign_id = $1::uuid order by p.name", cid)
    await _with_handover(rows)
    return rows


async def _with_handover(rows: list[dict]) -> None:
    """For a business with an account: whether it was opened through an
    invite (migration 102), when, and the state of the trade taken from the
    prospect, which waits for the admin ("handover"; null for an account
    linked by hand in the Prospector or before migration 102)."""
    users = sorted({r["user_id"] for r in rows if r.get("user_id")})
    for r in rows:
        r["handover"] = None
    if not users or not await sales.ready(pg):
        return
    found = await pg.fetch(
        "select h.user_id::text as user_id, h.linked_at, h.confirmed_at, h.trades, "
        "(select t.status from trade_change_requests t join pro_profiles pp on pp.id = t.pro_id "
        "  where pp.user_id = h.user_id and t.source = 'invite' order by t.created_at desc limit 1) as trade_status "
        "from account_handovers h where h.user_id = any($1::uuid[])", users)
    by_user = {h["user_id"]: h for h in found}
    for r in rows:
        h = by_user.get(r.get("user_id"))
        if h:
            r["handover"] = {"linked_at": h["linked_at"], "onboarded": h["confirmed_at"] is not None,
                             "trades": [trades.LABELS.get(t, t) for t in (h["trades"] or [])],
                             "trade_status": h["trade_status"]}


async def _done(cid: str) -> dict[str, set]:
    """Steps already printed, sent or called, per recipient."""
    rows = await pg.fetch(
        "select recipient_id::text as rid, step_n from campaign_events "
        "where campaign_id = $1::uuid and step_n is not null "
        "and kind in ('letter_printed', 'email_sent', 'call')", cid)
    out: dict[str, set] = {}
    for r in rows:
        out.setdefault(r["rid"], set()).add(r["step_n"])
    return out


def _today(c: dict) -> date:
    return local_time.today(c.get("country") or "AT")


def _rules(rec: dict, settings: dict) -> dict:
    """The Prospector's contact rules with the owner's setting for German calls."""
    return pr.channels(rec, bool(settings.get("de_presumed_phone")))


def _decide(c: dict, step: dict, rec: dict, done: dict, today: date, settings: dict) -> dict:
    # E-mail counts as on only with the campaign sender set (migration 105):
    # a switch left on without CAMPAIGN_MAIL_FROM sends nothing.
    return cmp.decide(step=step, rec=rec, prospect=rec, rules=_rules(rec, settings), end_on=c["end_on"],
                      today=today, start_at=c.get("start_at") if c["status"] != "draft" else None,
                      done_steps=done.get(rec["id"], set()), has_demo=bool(rec.get("demo_until")),
                      country=c.get("country") or "AT", email_enabled=outreach.email_on(settings))


async def _prospect_log(con, pid: str, kind: str, outcome: Optional[str], body: str,
                        by: Optional[str] = None, *, status: Optional[str] = None) -> None:
    """Mirror a campaign event in the business's own log in the Prospector,
    and move its status forward (never back)."""
    await con.execute(
        "insert into prospect_activities (prospect_id, kind, outcome, body, created_by) "
        "values ($1::uuid, $2, $3, $4, $5::uuid)", pid, kind, outcome, body[:5000], by)
    order = ["new", "researched", "contacted", "replied", "demo", "trial", "customer"]
    if status == "not_interested":
        await con.execute(
            "update prospects set status = 'not_interested', last_activity_at = now() "
            "where id = $1::uuid and status not in ('customer', 'do_not_contact')", pid)
    elif status in order:
        lower = order[:order.index(status)]
        await con.execute(
            "update prospects set status = $2, last_activity_at = now() "
            "where id = $1::uuid and status = any($3::text[])", pid, status, lower)
    else:
        await con.execute("update prospects set last_activity_at = now() where id = $1::uuid", pid)


# ── Settings, variables ────────────────────────────────────────────────

SENDER_FIELDS = ("sender_name", "sender_company", "sender_address", "sender_email", "sender_phone")
SWITCHES = ("email_enabled", "de_presumed_phone")


class SettingsIn(BaseModel):
    sender_name: Optional[str] = Field(default=None, max_length=120)
    sender_company: Optional[str] = Field(default=None, max_length=160)
    sender_address: Optional[str] = Field(default=None, max_length=300)
    sender_email: Optional[str] = Field(default=None, max_length=200)
    sender_phone: Optional[str] = Field(default=None, max_length=60)
    # Both off by default (migration 096). Left out of a request, they stay
    # as they are: the sender dialog does not touch them.
    email_enabled: Optional[bool] = None
    de_presumed_phone: Optional[bool] = None


def _sender_info() -> dict:
    """The campaign sender (CAMPAIGN_MAIL_FROM, migration 105): campaign mail
    goes out from it and from nothing else."""
    return {"campaign_sender": mailer.campaign_sender(), "email_block_reason": outreach.email_block_reason()}


@router.get("/settings")
async def get_settings(_: dict = Depends(require_admin)):
    s = await _settings()
    return {**{k: s.get(k) for k in SENDER_FIELDS}, **{k: bool(s.get(k)) for k in SWITCHES},
            "mailer": mailer.configured(), "mail_from": mailer.campaign_sender(), **_sender_info(),
            "email_effective": outreach.email_on(s)}


@router.put("/settings")
async def put_settings(body: SettingsIn, admin: dict = Depends(require_admin)):
    raw = body.model_dump(exclude_unset=True)
    d = {k: (raw[k] or "").strip() or None for k in SENDER_FIELDS if k in raw}
    if d.get("sender_email") and not mailer.clean_reply_to(d["sender_email"]):
        raise HTTPException(422, "Die E-Mail-Adresse des Absenders sieht nicht richtig aus.")
    sw = {k: bool(raw[k]) for k in SWITCHES if raw.get(k) is not None}
    # Campaign e-mail has its own sending address on its own subdomain
    # (CAMPAIGN_MAIL_FROM). Without it the switch does not go on: nothing
    # falls back to the platform's sender. Switching off always works.
    if sw.get("email_enabled") and outreach.email_block_reason():
        raise HTTPException(409, {"code": "no_campaign_sender", "detail": outreach.email_block_reason()})
    before = await _settings()
    cols = list(d) + list(sw)
    if cols:
        args = [*(d[k] for k in d), *(sw[k] for k in sw)]
        sets = ", ".join(f"{k} = ${i}" for i, k in enumerate(cols, start=1))
        await pg.execute(
            f"insert into campaign_settings (id, {', '.join(cols)}) values (1, "
            + ", ".join(f"${i}" for i in range(1, len(cols) + 1))
            + f") on conflict (id) do update set {sets}, updated_at = now()", *args)
    # A switch that changes what may be sent or called is the owner's
    # decision: it lands in the audit log, and in the log of every campaign
    # that is still open.
    labels = {"email_enabled": ("E-Mail-Versand für Kampagnen", "eingeschaltet", "ausgeschaltet"),
              "de_presumed_phone": ("Mutmaßliche Einwilligung für Anrufe bei deutschen Betrieben",
                                    "eingeschaltet", "ausgeschaltet")}
    for k, v in sw.items():
        if bool(before.get(k)) != v:
            name, on, off = labels[k]
            # The record that does not depend on an open campaign: the
            # append-only audit log (migration 007).
            await pg.execute(
                "insert into audit_log (user_id, entity, action, detail) values ($1::uuid, 'campaign_settings', $2, "
                "jsonb_build_object('setting', $3::text, 'from', $4::boolean, 'to', $5::boolean, 'text', $6::text))",
                admin.get("id"), f"setting_{k}", k, bool(before.get(k)), v, f"{name} {on if v else off}")
            await pg.execute(
                "insert into campaign_events (campaign_id, kind, outcome, body, created_by) "
                "select id, 'campaign', $1, $2, $3::uuid from campaigns where status <> 'done'",
                f"setting_{k}", f"Einstellung „{name}“ {on if v else off}", admin.get("id"))
    return await get_settings(admin)


@router.get("/variables")
async def get_variables(_: dict = Depends(require_admin)):
    prices = await _prices()
    return {"variables": [{"name": v, "help": cmp.VARIABLE_HELP[v]} for v in cmp.VARIABLES],
            "prices": {"website": prices.get("website"), "solo_plus": prices.get("solo_plus")},
            "privacy_block": _privacy_block()}


@router.get("/email-backlog")
async def email_backlog(_: dict = Depends(require_admin)):
    """What switching campaign e-mail on would start: the e-mail steps that
    would be due at once in the running campaigns, and to how many
    businesses. The switch's confirmation shows it, so a backlog (steps whose
    day passed while e-mail was off) is no surprise. Sends nothing."""
    settings = {**await _settings(), "email_enabled": True}
    mails, businesses, camps = 0, set(), 0
    for c in await pg.fetch("select c.*, c.id::text as id from campaigns c where c.status = 'running'"):
        steps = [s for s in await _steps(c["id"]) if s["channel"] == "email" and s["enabled"]]
        if not steps:
            continue
        recs, done, today = await _recipients(c["id"]), await _done(c["id"]), _today(c)
        n = 0
        for st in steps:
            for r in recs:
                if _decide(c, st, r, done, today, settings)["state"] == "due" and cmp.email_to(r):
                    n += 1
                    businesses.add(r["prospect_id"])
        mails += n
        camps += 1 if n else 0
    return {"mails": mails, "businesses": len(businesses), "campaigns": camps}


# ── Templates ──────────────────────────────────────────────────────────

class TemplateIn(BaseModel):
    channel: str = Field(pattern="^(letter|postcard|email|call)$")
    name: str = Field(min_length=1, max_length=160)
    purpose: Optional[str] = Field(default=None, max_length=400)
    subject: Optional[str] = Field(default=None, max_length=300)
    body: str = Field(min_length=1, max_length=20000)


class TemplatePatch(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    purpose: Optional[str] = Field(default=None, max_length=400)
    subject: Optional[str] = Field(default=None, max_length=300)
    body: Optional[str] = Field(default=None, min_length=1, max_length=20000)


TEMPLATE_COLS = ("t.id::text as id, t.std_key, t.channel, t.name, t.purpose, t.subject, t.body, "
                 "t.is_standard, t.variant_of::text as variant_of, t.created_at, t.updated_at")


@router.get("/templates")
async def list_templates(_: dict = Depends(require_admin)):
    rows = await pg.fetch(f"select {TEMPLATE_COLS} from campaign_templates t "
                          "where t.archived_at is null order by t.channel, t.is_standard desc, t.name")
    # What each text did: businesses it went to, and how many of them then
    # visited the preview page or answered. Counted per business.
    stats = await pg.fetch(
        "select e.template_id::text as tid, count(distinct e.recipient_id)::int as sent, "
        "count(distinct e.recipient_id) filter (where r.visits > 0)::int as visited, "
        "count(distinct e.recipient_id) filter (where r.replied_at is not null or r.callback_at is not null)::int as answered, "
        "count(distinct e.recipient_id) filter (where e.kind = 'call' and e.outcome = 'reached')::int as reached "
        "from campaign_events e join campaign_recipients r on r.id = e.recipient_id "
        "where e.template_id is not null and e.kind in ('letter_printed', 'email_sent', 'call') "
        "group by e.template_id")
    by = {s["tid"]: s for s in stats}
    used = await pg.fetch(
        "select t.tid, array_agg(distinct c.name) as names from ("
        "  select template_id::text as tid, campaign_id from campaign_steps where template_id is not null"
        "  union select template_b_id::text, campaign_id from campaign_steps where template_b_id is not null) t "
        "join campaigns c on c.id = t.campaign_id group by t.tid")
    used_by = {u["tid"]: u["names"] for u in used}
    for t in rows:
        t["stats"] = by.get(t["id"]) or {"sent": 0, "visited": 0, "answered": 0, "reached": 0}
        t["used_in"] = used_by.get(t["id"]) or []
        t["variables"] = cmp.used_variables(t.get("subject"), t["body"])
    return {"templates": rows, "variables": [{"name": v, "help": cmp.VARIABLE_HELP[v]} for v in cmp.VARIABLES],
            "privacy_block": _privacy_block()}


async def _template(tid: str) -> dict:
    try:
        t = await pg.fetchrow(f"select {TEMPLATE_COLS} from campaign_templates t "
                              "where t.id = $1::uuid and t.archived_at is null", tid)
    except Exception:  # noqa: BLE001
        t = None
    if not t:
        raise HTTPException(404, "Template not found")
    return t


@router.post("/templates", status_code=201)
async def create_template(body: TemplateIn, _: dict = Depends(require_admin)):
    row = await pg.fetchrow(
        "insert into campaign_templates (channel, name, purpose, subject, body) values ($1, $2, $3, $4, $5) "
        "returning id::text as id", body.channel, body.name.strip(), body.purpose, body.subject, body.body)
    admin_audit.note(target_id=row["id"])
    return await _template(row["id"])


@router.patch("/templates/{tid}")
async def patch_template(tid: str, body: TemplatePatch, _: dict = Depends(require_admin)):
    await _template(tid)
    data = body.model_dump(exclude_unset=True)
    if not data:
        return await _template(tid)
    sets, args = [], [tid]
    for k, v in data.items():
        args.append(v.strip() if k == "name" and v else v)
        sets.append(f"{k} = ${len(args)}")
    await pg.execute(f"update campaign_templates set {', '.join(sets)}, updated_at = now() where id = $1::uuid", *args)
    return await _template(tid)


@router.post("/templates/{tid}/copy", status_code=201)
async def copy_template(tid: str, _: dict = Depends(require_admin)):
    """A version B of a text, linked to it for the A/B comparison."""
    t = await _template(tid)
    row = await pg.fetchrow(
        "insert into campaign_templates (channel, name, purpose, subject, body, variant_of) "
        "values ($1, $2, $3, $4, $5, $6::uuid) returning id::text as id",
        t["channel"], f"{t['name']} · Version B"[:160], t["purpose"], t["subject"], t["body"], t["id"])
    admin_audit.note(target_id=row["id"], copied_from=tid)
    return await _template(row["id"])


@router.delete("/templates/{tid}")
async def archive_template(tid: str, _: dict = Depends(require_admin)):
    t = await _template(tid)
    if t["is_standard"]:
        raise HTTPException(409, "Standard texts cannot be deleted – copy and change them instead")
    busy = await pg.fetchval(
        "select count(*) from campaign_steps s join campaigns c on c.id = s.campaign_id "
        "where (s.template_id = $1::uuid or s.template_b_id = $1::uuid) and c.status in ('running', 'paused')", tid)
    if busy:
        raise HTTPException(409, "This text is used by a running campaign")
    await pg.execute("update campaign_templates set archived_at = now() where id = $1::uuid", tid)
    return {"ok": True}


# ── Campaign list ──────────────────────────────────────────────────────

@router.get("")
async def list_campaigns(_: dict = Depends(require_admin)):
    # Reading the list never sends anything: e-mail steps go out from the
    # hourly job or the explicit POST /tick only.
    rows = await pg.fetch(
        "select c.id::text as id, c.code, c.name, c.area, c.country, c.status, c.start_at, c.started_at, "
        "c.finished_at, c.created_at, c.objections_erased, "
        "coalesce((to_jsonb(c) ->> 'retention_deleted')::int, 0) as retention_deleted, "
        "(select count(*) from campaign_recipients r where r.campaign_id = c.id and r.state <> 'removed')::int as n "
        "from campaigns c order by coalesce(c.start_at, c.created_at) desc")
    now = _now()
    contacted = await pg.fetch(
        "select campaign_id::text as cid, array_agg(distinct recipient_id::text) as ids from campaign_events "
        "where kind in ('letter_printed', 'email_sent', 'call') group by campaign_id")
    by_c = {r["cid"]: set(r["ids"]) for r in contacted}
    recs = await pg.fetch(
        "select r.campaign_id::text as cid, r.id::text as id, r.state, r.visits, r.replied_at, r.callback_at, r.termin_at "
        "from campaign_recipients r where r.state <> 'removed'")
    per: dict[str, list] = {}
    for r in recs:
        per.setdefault(r["cid"], []).append(r)
    total_ids: set = set()
    totals = {k: 0 for k in ("contacted", "visited", "answered", "termin", "customer")}
    for c in rows:
        f = cmp.funnel(per.get(c["id"], []), by_c.get(c["id"], set()))
        c["funnel"] = f
        c["display_status"] = cmp.display_status(c["status"], c.get("start_at"), now)
        c["day"] = cmp.campaign_day(c.get("start_at"), _today(c), c.get("country") or "AT") \
            if c["status"] in ("running", "paused") else None
        for k in totals:
            totals[k] += f[k]
        total_ids |= by_c.get(c["id"], set())
    totals["answer_rate"] = cmp.pct(totals["answered"], totals["contacted"])
    totals["visit_rate"] = cmp.pct(totals["visited"], totals["contacted"])
    totals["started"] = sum(1 for c in rows if c["status"] != "draft")
    blocked = await pg.fetchval("select count(*) from prospect_suppressions")
    return {"campaigns": rows, "totals": totals, "suppressions": blocked, "today": date.today().isoformat()}


class CampaignIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    area: Optional[str] = Field(default=None, max_length=300)
    country: Optional[str] = Field(default=None, pattern="^(AT|DE)$")
    prospect_ids: list[str] = Field(default_factory=list, max_length=2000)


DEFAULT_STEPS = (
    # (n, day, channel, std template, audience) – the owner's own outreach
    # order (Mein Katalog › Outreach): letter first, a postcard to those who
    # did not visit, then a call only where it is allowed.
    (1, 0, "letter", "letter_a", "all"),
    (2, 14, "postcard", "postcard", "no_visit"),
    (3, 21, "call", "call_first", "no_reply"),
)


@router.post("", status_code=201)
async def create_campaign(body: CampaignIn, admin: dict = Depends(require_admin)):
    async with pg.transaction() as con:
        row = await con.fetchrow(
            "insert into campaigns (name, area, country, created_by) values ($1, $2, $3, $4::uuid) "
            "returning id::text as id", body.name.strip(), body.area, body.country, admin.get("id"))
        cid = row["id"]
        for n, day, ch, key, aud in DEFAULT_STEPS:
            await con.execute(
                "insert into campaign_steps (campaign_id, n, day_offset, channel, template_id, audience) "
                "values ($1::uuid, $2, $3, $4, (select id from campaign_templates where std_key = $5), $6)",
                cid, n, day, ch, key, aud)
        await con.execute(
            "insert into campaign_events (campaign_id, kind, outcome, body, created_by) "
            "values ($1::uuid, 'campaign', 'created', 'Kampagne angelegt', $2::uuid)", cid, admin.get("id"))
        added = await _add_recipients(con, cid, body.prospect_ids, admin.get("id"))
    admin_audit.note(target_id=cid)
    out = await get_campaign(cid, admin)
    out["added"] = added
    return out


async def _add_recipients(con, cid: str, pids: list[str], by: Optional[str]) -> dict:
    """Adds businesses; skips unknown ids, duplicates already in the campaign
    and businesses that objected (they never enter a campaign)."""
    pids = list(dict.fromkeys(p for p in pids if p))
    if not pids:
        return {"added": 0, "blocked": 0, "already": 0}
    try:
        rows = await con.fetch(
            "select id::text as id, do_not_contact, status, duplicate_of from prospects where id = any($1::uuid[])", pids)
    except Exception:  # noqa: BLE001 — a malformed id
        raise HTTPException(422, "invalid prospect id")
    have = {r["prospect_id"] for r in await con.fetch(
        "select prospect_id::text as prospect_id from campaign_recipients where campaign_id = $1::uuid", cid)}
    added = blocked = already = 0
    n_existing = len(have)
    for r in rows:
        if r["id"] in have:
            already += 1
            continue
        if guard.blocked(dict(r)):
            blocked += 1
            continue
        variant = "B" if (n_existing + added) % 2 else "A"
        # A code clash is all but impossible (about 50 bits); drawing again
        # inside the transaction needs `on conflict`, not a caught error.
        for _ in range(5):
            ok = await con.fetchval(
                "insert into campaign_recipients (campaign_id, prospect_id, code, variant) "
                "values ($1::uuid, $2::uuid, $3, $4) on conflict (code) do nothing returning true",
                cid, r["id"], cmp.new_code(), variant)
            if ok:
                break
        else:
            raise HTTPException(500, "could not draw a link code")
        added += 1
    if added:
        await con.execute(
            "insert into campaign_events (campaign_id, kind, outcome, body, created_by) "
            "values ($1::uuid, 'campaign', 'recipients', $2, $3::uuid)",
            cid, f"{added} Betriebe hinzugefügt", by)
    return {"added": added, "blocked": blocked, "already": already}


# ── One campaign ───────────────────────────────────────────────────────

@router.get("/{cid}")
async def get_campaign(cid: str, _: dict = Depends(require_admin)):
    c = await _campaign(cid)
    steps = await _steps(cid)
    recs = await _recipients(cid)
    done = await _done(cid)
    today = _today(c)
    now = _now()
    settings = await _settings()
    last = {r["rid"]: r for r in await pg.fetch(
        "select distinct on (recipient_id) recipient_id::text as rid, kind, channel, outcome, body, step_n, created_at "
        "from campaign_events where campaign_id = $1::uuid and recipient_id is not null "
        "order by recipient_id, created_at desc", cid)}
    contacted = {rid for rid, s in done.items() if s}
    # E-mails whose sending is unclear (a timeout, a run stopped half way):
    # they count as done for sending, but the file says so and lets the
    # owner decide (resolve_claim).
    unclear = {(x["rid"], x["step_n"]) for x in await pg.fetch(
        "select recipient_id::text as rid, step_n from campaign_events where campaign_id = $1::uuid "
        "and kind = 'email_sent' and (outcome = 'unclear' or (outcome = 'sending' and created_at < now() - $2::interval))",
        cid, STALE_CLAIM)}
    for s in steps:
        s["date"] = cmp.step_day(c.get("start_at"), s["day_offset"], c.get("country") or "AT")
        s["counts"] = {}
        s["due_ids"] = []
    # The double opt-in of each business's e-mail consent (migration 105).
    optins = await optin.latest([r["prospect_id"] for r in recs])
    for r in recs:
        r["optin"] = optins.get(r["prospect_id"])
        rules = _rules(r, settings)
        r["rules"] = rules
        r["ready"] = cmp.readiness(r, rules, bool(r.get("demo_until")))
        r["last"] = last.get(r["id"])
        r["steps"] = {}
        r["contacted"] = r["id"] in contacted
        for s in steps:
            d = _decide(c, s, r, done, today, settings)
            if (r["id"], s["n"]) in unclear:
                d = {"state": "unclear", "reason": "email_unclear"}
            r["steps"][s["n"]] = d
            s["counts"][d["state"]] = s["counts"].get(d["state"], 0) + 1
            if d["state"] == "due":
                s["due_ids"].append(r["id"])
            elif c["status"] == "draft" and d["state"] == "later":
                # A draft shows who each step would reach.
                s["counts"]["would"] = s["counts"].get("would", 0) + 1
    active = [r for r in recs if r["state"] != "removed"]
    f = cmp.funnel(active, contacted)
    f["visit_rate"] = cmp.pct(f["visited"], f["contacted"])
    f["answer_rate"] = cmp.pct(f["answered"], f["contacted"])
    problems = _start_problems(c, steps, active, settings)
    nxt = _next_step(c, steps, active, today)
    todo = {
        "callbacks": [r["id"] for r in active if r["state"] == "callback"],
        "calls": sorted({rid for s in steps if s["channel"] == "call" for rid in s["due_ids"]}),
        "print": [{"n": s["n"], "channel": s["channel"], "ids": s["due_ids"]}
                  for s in steps if s["channel"] in cmp.PRINTED and s["due_ids"]],
        "termine": sorted(([{"id": r["id"], "at": r["termin_at"]} for r in active
                            if r.get("termin_at") and r["termin_at"] >= now - timedelta(hours=2)
                            and r["state"] == "termin"]), key=lambda x: x["at"]),
    }
    return {
        "campaign": {**c, "display_status": cmp.display_status(c["status"], c.get("start_at"), now),
                     "day": cmp.campaign_day(c.get("start_at"), today, c.get("country") or "AT")
                     if c["status"] in ("running", "paused") else None},
        "steps": steps, "recipients": recs, "funnel": f, "next": nxt, "todo": todo,
        "problems": problems, "mailer": mailer.configured(),
        "email_enabled": bool(settings.get("email_enabled")),
        "email_effective": outreach.email_on(settings), **_sender_info(),
        "objection_grace_days": outreach.objection_grace_days(),
        "de_presumed_phone": bool(settings.get("de_presumed_phone")),
        "settings_ok": bool(settings.get("sender_name") and settings.get("sender_address")),
        "events_total": await pg.fetchval("select count(*) from campaign_events where campaign_id = $1::uuid", cid),
        "today": today.isoformat(),
    }


def _start_problems(c: dict, steps: list[dict], recs: list[dict], settings: dict) -> list[str]:
    out = []
    if not recs:
        out.append("no_recipients")
    elif all(r["ready"]["state"] == "blocked" for r in recs):
        out.append("all_blocked")
    on = [s for s in steps if s["enabled"]]
    if not on:
        out.append("no_steps")
    if any(not s.get("template_id") for s in on):
        out.append("step_without_text")
    if not (settings.get("sender_name") and settings.get("sender_address")):
        out.append("no_sender")
    if c.get("start_at") is None:
        out.append("no_start")
    return out


def _next_step(c: dict, steps: list[dict], recs: list[dict], today: date) -> Optional[dict]:
    if c["status"] in ("done",):
        return None
    for s in steps:
        due = s["counts"].get("due", 0)
        if due:
            return {"n": s["n"], "channel": s["channel"], "date": s.get("date") or today, "count": due, "now": True}
    for s in steps:
        later = s["counts"].get("later", 0) + s["counts"].get("would", 0)
        if later and s["enabled"]:
            return {"n": s["n"], "channel": s["channel"], "date": s.get("date"), "count": later,
                    "send_time": s["send_time"], "now": False}
    return None


class CampaignPatch(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    area: Optional[str] = Field(default=None, max_length=300)
    country: Optional[str] = Field(default=None, pattern="^(AT|DE)$")
    start_at: Optional[datetime] = None
    end_on: Optional[list[str]] = None


@router.patch("/{cid}")
async def patch_campaign(cid: str, body: CampaignPatch, admin: dict = Depends(require_admin)):
    c = await _campaign(cid)
    data = body.model_dump(exclude_unset=True)
    if "start_at" in data and c["status"] not in ("draft", "paused") and not (
            c["status"] == "running" and c.get("start_at") and c["start_at"] > _now()):
        raise HTTPException(409, "A campaign that has started keeps its start")
    if "end_on" in data:
        data["end_on"] = [x for x in (data["end_on"] or []) if x in cmp.END_OPTIONS]
    if data.get("start_at") and data["start_at"].tzinfo is None:
        data["start_at"] = data["start_at"].replace(tzinfo=local_time.zone(c.get("country") or "AT"))
    sets, args = [], [cid]
    for k, v in data.items():
        args.append(v.strip() if isinstance(v, str) else v)
        sets.append(f"{k} = ${len(args)}")
    if sets:
        await pg.execute(f"update campaigns set {', '.join(sets)}, updated_at = now() where id = $1::uuid", *args)
    return await get_campaign(cid, admin)


async def _cancel_builds(con, cid: str, reason: str, prospect_id: Optional[str] = None) -> None:
    """Preview builds still waiting in the queue for this campaign (or for
    one business in it) are cancelled: a draft deleted, a campaign
    finished, a recipient removed (migration 105). A build that started
    runs on."""
    if not await optin.ready(con):
        return
    await con.execute(
        "update prospect_build_queue set status = 'cancelled', reason = $2, finished_at = now() "
        "where campaign_id = $1::uuid and status = 'queued' and ($3::uuid is null or prospect_id = $3::uuid)",
        cid, reason, prospect_id)


@router.delete("/{cid}")
async def delete_campaign(cid: str, _: dict = Depends(require_admin)):
    c = await _campaign(cid)
    if c["status"] != "draft":
        raise HTTPException(409, "Only a draft can be deleted – finish a started campaign instead")
    async with pg.transaction() as con:
        await _cancel_builds(con, cid, "campaign_deleted")
        await con.execute("delete from campaigns where id = $1::uuid", cid)
    return {"ok": True}


class StepIn(BaseModel):
    day_offset: int = Field(ge=0, le=365)
    channel: str = Field(pattern="^(letter|postcard|email|call)$")
    template_id: Optional[str] = None
    template_b_id: Optional[str] = None
    audience: str = Field(default="all", pattern="^(all|no_visit|no_reply)$")
    send_time: time = time(8, 30)
    enabled: bool = True


class StepsIn(BaseModel):
    steps: list[StepIn] = Field(max_length=12)


@router.put("/{cid}/steps")
async def put_steps(cid: str, body: StepsIn, admin: dict = Depends(require_admin)):
    c = await _campaign(cid)
    if c["status"] not in ("draft", "paused"):
        raise HTTPException(409, "Pause the campaign to change its steps")
    tpl = {t["id"]: t["channel"] for t in await pg.fetch(
        "select id::text as id, channel from campaign_templates where archived_at is null")}
    for s in body.steps:
        for t in (s.template_id, s.template_b_id):
            if t and tpl.get(t) != s.channel:
                raise HTTPException(422, "A step's text must be one of its channel")
    ordered = sorted(body.steps, key=lambda s: s.day_offset)
    async with pg.transaction() as con:
        # Steps that already went out keep their number, so the log stays right:
        # a paused campaign may only change steps nobody got yet.
        if c["status"] == "paused":
            sent = await con.fetchval(
                "select coalesce(max(step_n), 0) from campaign_events where campaign_id = $1::uuid "
                "and kind in ('letter_printed', 'email_sent', 'call')", cid)
            old = await con.fetch("select * from campaign_steps where campaign_id = $1::uuid and n <= $2 order by n",
                                  cid, sent)
            if len(ordered) < len(old) or any(
                    (o["day_offset"], o["channel"]) != (ordered[i].day_offset, ordered[i].channel)
                    for i, o in enumerate(old)):
                raise HTTPException(409, "Steps that already went out cannot be changed or removed")
        await con.execute("delete from campaign_steps where campaign_id = $1::uuid", cid)
        for i, s in enumerate(ordered, start=1):
            await con.execute(
                "insert into campaign_steps (campaign_id, n, day_offset, channel, template_id, template_b_id, "
                "audience, send_time, enabled) values ($1::uuid, $2, $3, $4, $5::uuid, $6::uuid, $7, $8, $9)",
                cid, i, s.day_offset, s.channel, s.template_id, s.template_b_id, s.audience, s.send_time, s.enabled)
    return await get_campaign(cid, admin)


class StartIn(BaseModel):
    start_at: Optional[datetime] = None


@router.post("/{cid}/start")
async def start_campaign(cid: str, body: StartIn, admin: dict = Depends(require_admin)):
    c = await _campaign(cid)
    if c["status"] != "draft":
        raise HTTPException(409, "This campaign has already started")
    start = body.start_at or c.get("start_at") or _now()
    if start.tzinfo is None:
        start = start.replace(tzinfo=local_time.zone(c.get("country") or "AT"))
    if start < _now() - timedelta(days=1):
        raise HTTPException(422, "The start lies in the past")
    await pg.execute("update campaigns set start_at = $2 where id = $1::uuid", cid, start)
    info = await get_campaign(cid, admin)
    if info["problems"]:
        await pg.execute("update campaigns set start_at = $2 where id = $1::uuid", cid, c.get("start_at"))
        raise HTTPException(409, {"code": "not_ready", "problems": info["problems"]})
    async with pg.transaction() as con:
        await con.execute("update campaigns set status = 'running', started_at = now(), updated_at = now() "
                          "where id = $1::uuid", cid)
        await con.execute(
            "insert into campaign_events (campaign_id, kind, outcome, body, created_by) values "
            "($1::uuid, 'campaign', 'started', $2, $3::uuid)", cid,
            f"Kampagne gestartet, Start {start.astimezone(local_time.zone(c.get('country') or 'AT')):%d.%m.%Y %H:%M}",
            admin.get("id"))
    return await get_campaign(cid, admin)


async def _set_status(cid: str, admin: dict, frm: tuple, to: str, label: str) -> dict:
    c = await _campaign(cid)
    if c["status"] not in frm:
        raise HTTPException(409, f"Not possible while the campaign is {c['status']}")
    async with pg.transaction() as con:
        await con.execute(
            "update campaigns set status = $2, updated_at = now()"
            + (", finished_at = now()" if to == "done" else "") + " where id = $1::uuid", cid, to)
        if to == "done":
            await _cancel_builds(con, cid, "campaign_done")
        await con.execute(
            "insert into campaign_events (campaign_id, kind, outcome, body, created_by) values "
            "($1::uuid, 'campaign', $2, $3, $4::uuid)", cid, to, label, admin.get("id"))
    return await get_campaign(cid, admin)


@router.post("/{cid}/pause")
async def pause_campaign(cid: str, admin: dict = Depends(require_admin)):
    return await _set_status(cid, admin, ("running",), "paused", "Kampagne pausiert")


@router.post("/{cid}/resume")
async def resume_campaign(cid: str, admin: dict = Depends(require_admin)):
    return await _set_status(cid, admin, ("paused",), "running", "Kampagne fortgesetzt")


@router.post("/{cid}/finish")
async def finish_campaign(cid: str, admin: dict = Depends(require_admin)):
    return await _set_status(cid, admin, ("running", "paused"), "done", "Kampagne abgeschlossen")


# ── Recipients ─────────────────────────────────────────────────────────

class RecipientsIn(BaseModel):
    prospect_ids: list[str] = Field(min_length=1, max_length=2000)


@router.post("/{cid}/recipients")
async def add_recipients(cid: str, body: RecipientsIn, admin: dict = Depends(require_admin)):
    c = await _campaign(cid)
    if c["status"] == "done":
        raise HTTPException(409, "This campaign is finished")
    async with pg.transaction() as con:
        added = await _add_recipients(con, cid, body.prospect_ids, admin.get("id"))
    out = await get_campaign(cid, admin)
    out["added"] = added
    return out


async def _recipient(cid: str, rid: str) -> dict:
    try:
        rows = await _recipients(cid, rid)
    except Exception:  # noqa: BLE001
        rows = []
    if not rows:
        raise HTTPException(404, "Recipient not found")
    return rows[0]


@router.delete("/{cid}/recipients/{rid}")
async def remove_recipient(cid: str, rid: str, admin: dict = Depends(require_admin)):
    c = await _campaign(cid)
    r = await _recipient(cid, rid)
    async with pg.transaction() as con:
        await _cancel_builds(con, cid, "recipient_removed", r["prospect_id"])
        if c["status"] == "draft":
            await con.execute("delete from campaign_recipients where id = $1::uuid", rid)
        else:
            await con.execute("update campaign_recipients set state = 'removed', ended_reason = 'removed', "
                              "updated_at = now() where id = $1::uuid", rid)
            await con.execute(
                "insert into campaign_events (campaign_id, recipient_id, kind, outcome, body, created_by) "
                "values ($1::uuid, $2::uuid, 'state', 'removed', $3, $4::uuid)",
                cid, rid, f"{r['name']} aus der Kampagne entfernt", admin.get("id"))
    return await get_campaign(cid, admin)


class OutcomeIn(BaseModel):
    state: str = Field(pattern="^(active|callback|termin|customer|no_interest|unreachable)$")
    termin_at: Optional[datetime] = None
    note: Optional[str] = Field(default=None, max_length=2000)


OUTCOME_LABEL = {"active": "wieder aktiv", "callback": "Rückruf offen", "termin": "Termin vereinbart",
                 "customer": "ist Kunde", "no_interest": "kein Interesse", "unreachable": "nicht erreichbar"}
OUTCOME_STATUS = {"termin": "replied", "customer": "customer", "no_interest": "not_interested",
                  "callback": "replied"}


@router.patch("/{cid}/recipients/{rid}")
async def set_outcome(cid: str, rid: str, body: OutcomeIn, admin: dict = Depends(require_admin)):
    await _campaign(cid)
    r = await _recipient(cid, rid)
    if r["do_not_contact"]:
        raise HTTPException(409, "This business objected")
    termin = body.termin_at
    if body.state == "termin" and not termin:
        raise HTTPException(422, "An appointment needs a date")
    async with pg.transaction() as con:
        await con.execute(
            "update campaign_recipients set state = $2, ended_reason = case when $2 = 'active' then null else $2 end, "
            "termin_at = coalesce($3, termin_at), replied_at = case when $2 in ('termin', 'customer', 'no_interest') "
            "then coalesce(replied_at, now()) else replied_at end, updated_at = now() where id = $1::uuid",
            rid, body.state, termin)
        text = f"{r['name']}: {OUTCOME_LABEL[body.state]}"
        if termin:
            text += f" am {termin.astimezone(local_time.zone(r.get('country') or 'AT')):%d.%m.%Y %H:%M}"
        if body.note:
            text += f" – {body.note.strip()}"
        kind = body.state if body.state in ("termin", "customer", "no_interest", "unreachable") else "state"
        await con.execute(
            "insert into campaign_events (campaign_id, recipient_id, kind, outcome, body, created_by) "
            "values ($1::uuid, $2::uuid, $3, $4, $5, $6::uuid)", cid, rid, kind, body.state, text, admin.get("id"))
        await _prospect_log(con, r["prospect_id"], "status" if body.state != "termin" else "meeting",
                            f"campaign_{body.state}", text, admin.get("id"), status=OUTCOME_STATUS.get(body.state))
    return await get_campaign(cid, admin)


class EventIn(BaseModel):
    kind: str = Field(pattern="^(call|note|reply|returned)$")
    outcome: Optional[str] = Field(default=None, pattern="^(reached|not_reached|voicemail)$")
    body: Optional[str] = Field(default=None, max_length=5000)
    step_n: Optional[int] = Field(default=None, ge=1, le=12)


@router.post("/{cid}/recipients/{rid}/events")
async def add_event(cid: str, rid: str, body: EventIn, admin: dict = Depends(require_admin)):
    c = await _campaign(cid)
    r = await _recipient(cid, rid)
    presumed = False
    if body.kind == "call":
        if not body.outcome:
            raise HTTPException(422, "A call needs its outcome")
        phone = _rules(r, await _settings())["phone"]
        if r["do_not_contact"] or (not phone["allowed"] and r["state"] != "callback"):
            raise HTTPException(409, {"code": phone["code"], "detail": "Calling this business is not allowed"})
        # A call on presumed consent (German business, owner's setting on)
        # is logged with its concrete reason, or not at all.
        presumed = bool(phone.get("presumed")) and r["state"] != "callback"
        if presumed and not (body.body or "").strip():
            raise HTTPException(422, {"code": "presumed_reason",
                                      "detail": "Deutschland, mutmaßliche Einwilligung: bitte den konkreten "
                                                "Anlass für diesen Anruf eintragen."})
    elif r["do_not_contact"]:
        raise HTTPException(409, "This business objected")
    step = None
    if body.step_n:
        step = next((s for s in await _steps(cid) if s["n"] == body.step_n), None)
    labels = {"call": "Anruf", "note": "Notiz", "reply": "Antwort", "returned": "Brief zurückgekommen"}
    out_l = {"reached": "erreicht", "not_reached": "nicht erreicht", "voicemail": "Mailbox"}
    text = labels[body.kind] + (f" · {out_l[body.outcome]}" if body.outcome else "") \
        + (f": {body.body.strip()}" if body.body and body.body.strip() and not presumed else "")
    if presumed:
        text += f" · {pr.PRESUMED_PREFIX}{body.body.strip()}"
    async with pg.transaction() as con:
        await con.execute(
            "insert into campaign_events (campaign_id, recipient_id, step_n, kind, channel, outcome, body, "
            "template_id, created_by) values ($1::uuid, $2::uuid, $3, $4, $5, $6, $7, $8::uuid, $9::uuid)",
            cid, rid, body.step_n if body.kind == "call" else None, body.kind,
            "call" if body.kind == "call" else None, body.outcome, text,
            (step or {}).get(_variant_col(r)) if body.kind == "call" else None, admin.get("id"))
        if body.kind == "reply":
            await con.execute("update campaign_recipients set replied_at = coalesce(replied_at, now()), "
                              "updated_at = now() where id = $1::uuid", rid)
        if body.kind == "returned" and await sales.ready(con):
            # Rücklauf (migration 102): every later letter and postcard to this
            # business stops, in this campaign and in every other, until the
            # address is corrected in the Prospector (patch_prospect clears it).
            await con.execute(
                "update prospects set letter_returned_at = now(), letter_returned_note = $2 "
                "where id = $1::uuid", r["prospect_id"], f"{c['name']}: {text}"[:1000])
        if body.kind == "call" and r["state"] == "callback" and body.outcome == "reached":
            await con.execute("update campaign_recipients set state = 'active', updated_at = now() "
                              "where id = $1::uuid", rid)
        await _prospect_log(con, r["prospect_id"],
                            {"call": "call", "note": "note", "reply": "note", "returned": "letter"}[body.kind],
                            f"campaign_{body.kind}", f"{c['name']}: {text}", admin.get("id"),
                            status="replied" if body.kind == "reply" else (
                                "contacted" if body.kind == "call" else None))
    return await get_campaign(cid, admin)


@router.post("/{cid}/recipients/{rid}/invite")
async def invite_recipient(cid: str, rid: str, request: Request, replace: bool = False,
                           admin: dict = Depends(require_admin)):
    """The Prospector's invite link for this business (sign-up pre-filled and
    linked to it), created from the campaign file and logged in its log.
    While an invite is open: 409 invite_open, unless `replace` (the owner
    confirmed that the earlier link stops working)."""
    c = await _campaign(cid)
    r = await _recipient(cid, rid)
    # Only for a business that showed interest (as the file offers it):
    # asked for a call-back, has an appointment, or became a customer.
    _invite_allowed(r)
    out = await pr.create_invite(r["prospect_id"], request, admin, campaign=c, replace=replace)
    until = out["expires_at"].astimezone(local_time.zone(r.get("country") or "AT"))
    await pg.execute(
        "insert into campaign_events (campaign_id, recipient_id, kind, outcome, body, created_by) "
        "values ($1::uuid, $2::uuid, 'note', 'invite', $3, $4::uuid)", cid, rid,
        f"{r['name']}: Einladung zur Registrierung erstellt, gültig bis {until:%d.%m.%Y}", admin.get("id"))
    return out


def _invite_allowed(r: dict) -> None:
    if r["do_not_contact"]:
        raise HTTPException(409, "Dieser Betrieb hat widersprochen – keine Einladung.")
    if r.get("user_id"):
        raise HTTPException(409, "Dieser Betrieb hat schon ein Konto.")
    if r["state"] not in ("callback", "termin", "customer") and not r.get("termin_at"):
        raise HTTPException(409, "Eine Einladung gibt es erst nach Rückrufwunsch, Termin oder Abschluss.")


# A second "Einladung senden" within this many minutes is refused, even when
# confirmed: a retry after a timeout, or a second tab, would put a second mail
# in the business's inbox and kill the link in the first.
INVITE_RESEND_MINUTES = 10


@router.post("/{cid}/recipients/{rid}/invite/send")
async def send_invite(cid: str, rid: str, request: Request, replace: bool = False,
                      admin: dict = Depends(require_admin)):
    """Einladung senden: a new invite link, e-mailed to the business.

    The rules of every campaign e-mail apply: only to the address the
    business gave its consent for (cmp.email_to), re-read right before the
    send (_sendable: no objection, consent still for this address, not on the
    block list), and only while the owner's switch "E-Mail-Versand für
    Kampagnen" (email_enabled) is on — with it off, no campaign e-mail of any
    kind goes out, and the file offers the link to copy instead. While an
    invite is open, only with `replace` (409 invite_open); within
    INVITE_RESEND_MINUTES of the last invite mail, not at all. A link that was
    made but not delivered stays valid, and the answer carries it so the
    owner can pass it on by hand."""
    c = await _campaign(cid)
    r = await _recipient(cid, rid)
    _invite_allowed(r)
    to = cmp.email_to(r)
    if not to:
        if cmp.consent_address(r):
            raise HTTPException(409, {"code": "optin_pending",
                                      "detail": "Die E-Mail-Einwilligung ist noch nicht über den Bestätigungslink "
                                                "bestätigt – Link kopieren und selbst weitergeben."})
        raise HTTPException(409, {"code": "no_consent_address",
                                  "detail": "Keine E-Mail-Adresse mit Einwilligung – Link kopieren und selbst weitergeben."})
    settings = await _settings()
    if not settings.get("email_enabled"):
        raise HTTPException(409, {"code": "email_off",
                                  "detail": "E-Mail-Versand für Kampagnen ist ausgeschaltet – Link kopieren und selbst "
                                            "weitergeben, oder den Versand in den Einstellungen einschalten."})
    if outreach.email_block_reason():
        raise HTTPException(409, {"code": "no_campaign_sender",
                                  "detail": outreach.email_block_reason() + " Link kopieren und selbst weitergeben."})
    if not mailer.configured():
        raise HTTPException(503, {"code": "mail_off",
                                  "detail": "Der Mail-Versand ist nicht eingerichtet – Link kopieren und selbst weitergeben."})
    if not await _sendable(r["prospect_id"], to):
        raise HTTPException(409, {"code": "not_sendable",
                                  "detail": "An diese Adresse darf gerade keine E-Mail gehen (Widerspruch, Einwilligung "
                                            "für eine andere Adresse oder Sperrliste)."})
    last = await pg.fetchval(
        "select max(e.created_at) from campaign_events e join campaign_recipients cr on cr.id = e.recipient_id "
        "where cr.prospect_id = $1::uuid and e.outcome in ('invite_sent', 'invite_unsent') "
        "and e.created_at > now() - make_interval(mins => $2)", r["prospect_id"], INVITE_RESEND_MINUTES)
    if last:
        raise HTTPException(409, {"code": "invite_recent",
                                  "detail": f"Die Einladung ging erst vor Kurzem raus. Eine weitere E-Mail ist frühestens "
                                            f"{INVITE_RESEND_MINUTES} Minuten danach möglich."})
    out = await pr.create_invite(r["prospect_id"], request, admin, campaign=c, replace=replace)
    until = out["expires_at"].astimezone(local_time.zone(r.get("country") or "AT"))
    site = _site(request)
    mail = cmp.invite_mail(name=r["name"], owner_name=r.get("owner_name"), url=out["url"],
                           until=until.date(), settings=settings,
                           footer=cmp.privacy_note(_privacy_block(), site, r["code"]))
    status = mailer.REFUSED
    # Once more right before the send: an objection may have come in while
    # the link was made.
    if await _sendable(r["prospect_id"], to):
        try:
            status = await mailer.send_status(to=to, subject=mail["subject"], text=mail["text"],
                                              reply_to=mailer.clean_reply_to(settings.get("sender_email")),
                                              sender=mailer.campaign_sender(),
                                              from_name=mailer.campaign_sender_name(),
                                              headers={"List-Unsubscribe": f"<{cmp.objection_url(site, r['code'])}>"})
        except Exception:  # noqa: BLE001 — the link exists either way
            logger.exception("invite mail failed for recipient %s", rid)
            status = mailer.REFUSED
    sent = status == mailer.SENT
    text = (f"{r['name']}: Einladung per E-Mail an {to} gesendet, gültig bis {until:%d.%m.%Y}" if sent else
            f"{r['name']}: Einladung erstellt, die E-Mail an {to} ging nicht sicher raus – Link selbst weitergeben")
    async with pg.transaction() as con:
        await con.execute(
            "insert into campaign_events (campaign_id, recipient_id, kind, channel, outcome, body, created_by) "
            "values ($1::uuid, $2::uuid, 'note', 'email', $3, $4, $5::uuid)", cid, rid,
            "invite_sent" if sent else "invite_unsent", text, admin.get("id"))
        await con.execute(
            "insert into prospect_activities (prospect_id, kind, outcome, body, created_by) "
            "values ($1::uuid, 'email', $2, $3, $4::uuid)", r["prospect_id"],
            "invite_sent" if sent else "invite_unsent",
            (f"Invite e-mailed to {to}" if sent else f"Invite e-mail to {to} not confirmed by the mail service")
            + f" ({c['code']})", admin.get("id"))
    return {**out, "sent": sent, "to": to}


def _variant_col(r: dict) -> str:
    return "template_b_id" if r.get("variant") == "B" else "template_id"


def _template_for(step: dict, r: dict) -> Optional[str]:
    """Version B goes to every second business when the step has one."""
    if r.get("variant") == "B" and step.get("template_b_id"):
        return step["template_b_id"]
    return step.get("template_id")


# ── Texts filled in ────────────────────────────────────────────────────

async def _fill(r: dict, template: dict, site: str, settings: dict, prices: dict) -> dict:
    values = cmp.variables(prospect=r, rec=r, settings=settings, prices=prices, site=site,
                           demo_until=r.get("demo_until"),
                           trade_label=(pr.CAT_BY_KEY.get(r.get("category_key")) or {}).get("label"))
    subject = cmp.render(template.get("subject"), values)
    body = cmp.render(template["body"], values)
    footer = cmp.privacy_note(_privacy_block(), site, r["code"]) if template["channel"] != "call" else None
    return {"subject": subject, "body": body, "footer": footer, "values": values,
            "missing": cmp.missing((template.get("subject") or "") + "\n" + template["body"], values),
            "url": values["demo_url"], "objection_url": cmp.objection_url(site, r["code"])}


def _unsubscribe(filled: dict) -> dict:
    """List-Unsubscribe for a campaign e-mail (marketing, so it belongs
    here, unlike on a document): the recipient's objection page, the same
    link the footer carries. A URL only, no List-Unsubscribe-Post: the
    objection page asks before it erases, which a one-click POST may not."""
    url = filled.get("objection_url")
    return {"List-Unsubscribe": f"<{url}>"} if url else {}


@router.get("/{cid}/preview")
async def preview(cid: str, request: Request, rid: str, template_id: str, _: dict = Depends(require_admin)):
    await _campaign(cid)
    r = await _recipient(cid, rid)
    t = await _template(template_id)
    s = await _settings()
    out = await _fill(r, t, _site(request), s, await _prices())
    # What the real send uses: the platform's sending address as From, the
    # sender from the campaign settings as Reply-To, and the address the
    # business consented for as To (nothing, without that consent).
    res = out
    res["from"] = mailer.campaign_sender()
    res["reply_to"] = mailer.clean_reply_to(s.get("sender_email"))
    res["to"] = cmp.email_to(r)
    res["consent_address"] = cmp.consent_address(r)
    res["email_enabled"] = bool(s.get("email_enabled"))
    res["email_effective"] = outreach.email_on(s)
    res["email_block_reason"] = outreach.email_block_reason()
    res["channel"] = t["channel"]
    return res


# ── Printing ───────────────────────────────────────────────────────────

PRINT_CSS = """
@page { size: A4; margin: 0; }
@page card { size: A6 landscape; margin: 0; }
* { box-sizing: border-box; }
body { margin: 0; font: 10.5pt/1.45 "Helvetica Neue", Arial, sans-serif; color: #111; }
.sheet { width: 210mm; height: 297mm; padding: 0 20mm 0 25mm; position: relative; page-break-after: always; overflow: hidden; }
.card { page: card; width: 148mm; height: 105mm; padding: 8mm 10mm; position: relative; page-break-after: always; overflow: hidden; }
.ret { position: absolute; top: 45mm; left: 25mm; font-size: 7pt; color: #444; border-bottom: .3pt solid #888; }
.addr { position: absolute; top: 50mm; left: 25mm; width: 85mm; height: 40mm; font-size: 10.5pt; }
.from { position: absolute; top: 27mm; right: 20mm; text-align: right; font-size: 8.5pt; color: #333; white-space: pre-line; }
.date { position: absolute; top: 98mm; right: 20mm; font-size: 10pt; }
.body { position: absolute; top: 107mm; left: 25mm; right: 20mm; white-space: pre-line; }
.subj { font-weight: bold; margin-bottom: 4mm; }
.qr { position: absolute; bottom: 38mm; right: 20mm; width: 30mm; text-align: center; font-size: 7pt; color: #333; }
.qr svg { width: 30mm; height: 30mm; }
.priv { position: absolute; bottom: 14mm; left: 25mm; right: 20mm; font-size: 7pt; color: #444; border-top: .3pt solid #aaa; padding-top: 2mm; }
.card .cbody { width: 88mm; white-space: pre-line; font-size: 9pt; }
.card .caddr { position: absolute; top: 40mm; right: 8mm; width: 50mm; font-size: 9pt; }
.card .qr { bottom: 18mm; right: auto; left: 10mm; bottom: 8mm; width: 22mm; }
.card .qr svg { width: 22mm; height: 22mm; }
.card .priv { left: 36mm; right: 8mm; bottom: 6mm; font-size: 5.8pt; border: 0; }
.bar { position: sticky; top: 0; background: #fffbe6; border-bottom: 1px solid #e0c060; padding: 8px 16px; font: 13px Arial; }
@media print { .bar { display: none; } }
"""


def _qr_svg(url: str) -> str:
    import segno
    return segno.make(url, error="m").svg_inline(scale=4, border=1, dark="#111")


def _addr_block(r: dict) -> str:
    lines = [r.get("name") or ""]
    if r.get("owner_name"):
        lines.append(f"z. H. {r['owner_name']}")
    lines.append(r.get("street") or (r.get("address") or "").split(",")[0])
    lines.append(f"{r.get('postal_code') or ''} {r.get('city') or ''}".strip())
    if r.get("country") == "DE":
        lines.append("DEUTSCHLAND")
    return "<br>".join(html.escape(x) for x in lines if x)


@router.get("/{cid}/print", response_class=HTMLResponse)
async def print_batch(cid: str, request: Request, step: int, rids: Optional[str] = None,
                      _: dict = Depends(require_admin)):
    """The letters (or postcards) of one step, one page each, for the browser
    to print. Only businesses this step is due for; the block list is checked
    again here, right before printing."""
    c = await _campaign(cid)
    st = next((s for s in await _steps(cid) if s["n"] == step), None)
    if not st or st["channel"] not in cmp.PRINTED:
        raise HTTPException(404, "No printed step with this number")
    wanted = set((rids or "").split(",")) - {""}
    recs = await _recipients(cid)
    done = await _done(cid)
    today = _today(c)
    settings = await _settings()
    batch = [r for r in recs if (not wanted or r["id"] in wanted)
             and _decide(c, st, r, done, today, settings)["state"] == "due"]
    prices = await _prices()
    site = _site(request)
    tz = local_time.zone(c.get("country") or "AT")
    ret = " · ".join(x for x in (settings.get("sender_company") or settings.get("sender_name"),
                                 (settings.get("sender_address") or "").replace("\n", ", ")) if x)
    frm = "\n".join(x for x in (settings.get("sender_name"), settings.get("sender_company"),
                                settings.get("sender_address"), settings.get("sender_phone"),
                                settings.get("sender_email")) if x)
    pages = []
    for r in batch:
        tid = _template_for(st, r)
        if not tid:
            continue
        t = await _template(tid)
        f = await _fill(r, t, site, settings, prices)
        qr = f'<div class="qr">{_qr_svg(f["url"])}<div>{html.escape(f["url"])}</div></div>'
        if st["channel"] == "letter":
            subj = f'<div class="subj">{html.escape(f["subject"])}</div>' if f["subject"] else ""
            pages.append(
                f'<section class="sheet"><div class="from">{html.escape(frm)}</div>'
                f'<div class="ret">{html.escape(ret)}</div><div class="addr">{_addr_block(r)}</div>'
                f'<div class="date">{datetime.now(tz):%d.%m.%Y}</div>'
                f'<div class="body">{subj}{html.escape(f["body"])}</div>{qr}'
                f'<div class="priv">{html.escape(f["footer"] or "")}</div></section>')
        else:
            pages.append(
                f'<section class="card"><div class="cbody">{html.escape(f["body"])}</div>'
                f'<div class="caddr">{_addr_block(r)}</div>{qr}'
                f'<div class="priv">{html.escape(f["footer"] or "")}</div></section>')
    one = len(pages) == 1
    label = {"letter": "Brief" if one else "Briefe", "postcard": "Postkarte" if one else "Postkarten"}[st["channel"]]
    bar = (f'<div class="bar"><b>{len(pages)} {label}</b> · Kampagne {html.escape(c["name"])} · Schritt {step}. '
           f'Drucken mit Strg+P (A4{", Postkarten A6 quer" if st["channel"] == "postcard" else ""}). '
           f'Danach in der Kampagne „Ja, als versendet eintragen“ wählen.</div>')
    if not pages:
        pages.append('<section class="sheet"><div class="body">Für diesen Schritt ist gerade nichts zu drucken.</div></section>')
    doc = (f'<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><title>{label} · {html.escape(c["name"])}</title>'
           f'<style>{PRINT_CSS}</style></head><body>{bar}{"".join(pages)}</body></html>')
    return HTMLResponse(doc, headers=NOINDEX)


class PrintedIn(BaseModel):
    recipient_ids: list[str] = Field(min_length=1, max_length=2000)


@router.post("/{cid}/steps/{n}/printed")
async def mark_printed(cid: str, n: int, body: PrintedIn, admin: dict = Depends(require_admin)):
    """The batch went in the post. Each business is checked again: one that
    objected in between is not marked sent (its letter should not go out)."""
    c = await _campaign(cid)
    st = next((s for s in await _steps(cid) if s["n"] == n), None)
    if not st or st["channel"] not in cmp.PRINTED:
        raise HTTPException(404, "No printed step with this number")
    recs = {r["id"]: r for r in await _recipients(cid)}
    done = await _done(cid)
    today = _today(c)
    settings = await _settings()
    marked, refused = 0, []
    label = {"letter": "Brief", "postcard": "Postkarte"}[st["channel"]]
    async with pg.transaction() as con:
        for rid in dict.fromkeys(body.recipient_ids):
            r = recs.get(rid)
            if not r:
                continue
            d = _decide(c, st, r, done, today, settings)
            if d["state"] != "due":
                if d["state"] != "done":
                    refused.append({"id": rid, "name": r["name"], "reason": d["reason"]})
                continue
            await con.execute(
                "insert into campaign_events (campaign_id, recipient_id, step_n, kind, channel, body, template_id, "
                "created_by) values ($1::uuid, $2::uuid, $3, 'letter_printed', $4, $5, $6::uuid, $7::uuid)",
                cid, rid, n, st["channel"], f"{label} gedruckt und versendet (Schritt {n})",
                _template_for(st, r), admin.get("id"))
            await _prospect_log(con, r["prospect_id"], "letter", "campaign_letter",
                                f"{c['name']}: {label} versendet (Schritt {n}), mit Datenschutzhinweis (Art. 14)",
                                admin.get("id"), status="contacted")
            await con.execute("update prospects set art14_notified_at = coalesce(art14_notified_at, now()) "
                              "where id = $1::uuid", r["prospect_id"])
            marked += 1
    out = await get_campaign(cid, admin)
    out["printed"] = {"marked": marked, "refused": refused}
    return out


# ── Log, export ────────────────────────────────────────────────────────

@router.get("/{cid}/events")
async def list_events(cid: str, kind: Optional[str] = None, rid: Optional[str] = None,
                      limit: int = Query(default=200, le=1000), _: dict = Depends(require_admin)):
    await _campaign(cid)
    groups = {"answers": ("reply", "callback"), "calls": ("call",),
              "steps": ("letter_printed", "email_sent", "step_skipped", "campaign"),
              "outcomes": ("termin", "customer", "no_interest", "unreachable", "state")}
    kinds = groups.get(kind or "")
    rows = await pg.fetch(
        "select e.id::text as id, e.recipient_id::text as rid, e.step_n, e.kind, e.channel, e.outcome, e.body, "
        "e.created_at, p.name as business, u.name as by_name from campaign_events e "
        "left join campaign_recipients r on r.id = e.recipient_id left join prospects p on p.id = r.prospect_id "
        "left join users u on u.id = e.created_by where e.campaign_id = $1::uuid "
        "and ($2::text[] is null or e.kind = any($2::text[])) and ($3::uuid is null or e.recipient_id = $3::uuid) "
        "order by e.created_at desc limit $4", cid, list(kinds) if kinds else None, rid, limit)
    return {"events": rows}


@router.get("/{cid}/export.csv")
async def export_csv(cid: str, _: dict = Depends(require_admin)):
    c = await _campaign(cid)
    recs = await _recipients(cid)
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["Betrieb", "Ort", "Status", "Besuche", "Antwort", "Termin", "Telefon", "E-Mail",
                "Einwilligung Telefon", "Einwilligung E-Mail", "E-Mail mit Einwilligung"])

    def cell(v: Any) -> str:
        s = "" if v is None else str(v)
        return "'" + s if s[:1] in ("=", "+", "-", "@") else s

    for r in recs:
        w.writerow([cell(x) for x in (
            r["name"], r["city"], r["state"], r["visits"],
            r["replied_at"].date().isoformat() if r.get("replied_at") else "",
            r["termin_at"].isoformat(timespec="minutes") if r.get("termin_at") else "",
            r["phone"], r["email"], "ja" if r.get("consent_phone_at") else "",
            # An e-mail consent is for one address (migration 096): "ja" only
            # with that address, which has its own column.
            "ja" if cmp.email_to(r) else "", cmp.email_to(r) or "")])
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8", headers={
        **NOINDEX, "Content-Disposition": f'attachment; filename="kampagne-{c["code"]}.csv"'})


# ── The automatic part: e-mail steps ───────────────────────────────────

# A claim still 'sending' after this long belongs to a run that was stopped
# (the function's time limit, a crash): whether its mail went out is unclear.
STALE_CLAIM = timedelta(minutes=10)
# Resend keeps an idempotency key for 24 hours; a retry under the same key
# within that time cannot deliver twice. A margin for clock and queue.
IDEMPOTENT_FOR = timedelta(hours=20)
# A tick runs inside one serverless call with a time limit (vercel.json
# maxDuration 60 s; the hourly campaign_tick job in services/cron_jobs has
# its own budget below that): no new send starts after this many seconds.
TICK_BUDGET_S = 30.0


async def _sendable(prospect_id: str, to: str) -> bool:
    """Re-read right before a send: the business has not objected, its
    consent is still for this address and confirmed through the opt-in link
    (migration 105), and the address is not on the block list (plain or
    hashed, the address or its domain)."""
    return bool(await pg.fetchval(
        "select p.consent_email_at is not null and not p.do_not_contact and p.status <> 'do_not_contact' "
        "and (to_jsonb(p) ->> 'email_optin_confirmed_at') is not null "
        "and lower(p.email_consent_address::text) = lower($2::text) "
        "and not exists (select 1 from prospect_suppressions s "
        "  join prospect_suppression_keys(null::text, null::text, null::text, $2::text, null::text[], p.country) k "
        "    on k.kind = s.kind and k.value = s.value) "
        "from prospects p where p.id = $1::uuid", prospect_id, to))


async def _mailed_lately() -> dict[str, list[datetime]]:
    """When each business last got a campaign e-mail (any campaign, sent or
    possibly sent), for the rule: at most one campaign e-mail per business
    and day."""
    rows = await pg.fetch(
        "select r.prospect_id::text as pid, e.created_at from campaign_events e "
        "join campaign_recipients r on r.id = e.recipient_id "
        "where e.kind = 'email_sent' and e.created_at > now() - interval '2 days'")
    out: dict[str, list[datetime]] = {}
    for x in rows:
        out.setdefault(x["pid"], []).append(x["created_at"])
    return out


async def _finish_claim(claim: str, status: str, c: dict, r: dict, st_n: int, subject: str) -> bool:
    """Record what a send came to. Returns whether it went out."""
    if status == mailer.SENT:
        async with pg.transaction() as con:
            await con.execute(
                "update campaign_events set outcome = 'sent', body = $2, created_at = now() "
                "where id = $1::uuid", claim, f"E-Mail gesendet: {subject}")
            await _prospect_log(con, r["prospect_id"], "email", "campaign_email",
                                f"{c['name']}: E-Mail „{subject}“ (Schritt {st_n})", None, status="contacted")
        return True
    if status == mailer.UNCLEAR:
        # It may have gone out: the claim stays, so nothing sends it again
        # blindly. The next tick retries it under the same idempotency key
        # where the provider has one; else the owner decides in the file.
        await pg.execute(
            "update campaign_events set outcome = 'unclear', body = $2 where id = $1::uuid",
            claim, f"E-Mail-Versand unklar: {subject}")
        return False
    # Certainly not sent (refused, or no mailer): the claim goes, a later
    # tick may try again.
    await pg.execute("delete from campaign_events where id = $1::uuid and outcome in ('sending', 'unclear')", claim)
    return False


async def tick(cid: Optional[str] = None, site: Optional[str] = None, *, nightly: bool = False,
               hourly: bool = False, budget_s: float = TICK_BUDGET_S, progress: Optional[dict] = None) -> dict:
    """Send the e-mail steps that are due, for every running campaign (or
    one). Runs from the hourly campaign_tick job (services/cron_jobs,
    /api/cron/campaign_tick) and from the owner's explicit POST /tick, never
    from reading a page.

    Nothing goes out unless the owner switched campaign e-mail on, the
    campaign sender (CAMPAIGN_MAIL_FROM) is set and a mail provider is
    configured; then only to businesses whose consent is on record and
    confirmed through the opt-in link, and only to the address that consent
    was given for (decide(), email_to()), re-checked against the block list
    right before each send. Mail goes out from the campaign sender with a
    List-Unsubscribe header (the objection link); replies go to the
    sender's address from the settings.

    When: the hourly run (`hourly`, the campaign_tick job) sends a step
    from its send time on, on its own day and on every later day, so an
    overdue step never goes out in the night: it waits for its time on the
    next day. The owner's explicit run sends a step of today from its send
    time on and an overdue one at once. `nightly` (the old once-a-night run)
    sends the steps of the day it runs on without waiting for their send
    time. A business gets at most one campaign e-mail per day: a backlog
    (e-mail switched on late) goes out one step per day, not all at once.

    Before the steps, the confirmation links of consents that are still
    waiting for theirs go out (optin.send_pending: consents recorded while
    campaign e-mail could not go out, and those from before migration 105),
    a few per run, each once.

    Each step goes to a business at most once, even with two ticks running
    at the same time: before sending, the tick claims the step with an
    `email_sent` row that a unique index allows once per business and step
    (migration 096). Only the tick holding the claim sends, with the claim's
    id as the provider's idempotency key. A definite refusal gives the claim
    back; a send that may have gone out (timeout, 5xx, a run stopped half
    way) keeps it as 'unclear': retried under the same key while the
    provider honours it, otherwise shown in the file for the owner to
    decide. No new send starts after `budget_s` seconds.

    `progress` (the cron job's record, services/cron_jobs.progress) gets
    the counts after every send, so a run stopped from outside still says
    what went out."""
    started = monotonic()
    settings = await _settings()
    if not settings.get("email_enabled"):
        return {"sent": 0, "email_enabled": False, "mailer": mailer.configured()}
    sender = mailer.campaign_sender()
    if not sender:
        # Campaign mail only from its own sender (CAMPAIGN_MAIL_FROM), never
        # from the platform's: without it nothing goes out.
        return {"sent": 0, "email_enabled": True, "mailer": mailer.configured(), "campaign_sender": False}
    if not mailer.configured():
        return {"sent": 0, "email_enabled": True, "mailer": False}
    site = site or (os.environ.get("FRONTEND_URL") or "").rstrip("/")
    if not site:
        return {"sent": 0, "email_enabled": True, "mailer": True, "error": "FRONTEND_URL not set"}
    await pg.execute(
        "update campaign_events set outcome = 'unclear', "
        "body = replace(coalesce(body, ''), 'E-Mail wird gesendet:', 'E-Mail-Versand unklar:') "
        "where kind = 'email_sent' and outcome = 'sending' and created_at < now() - $1::interval", STALE_CLAIM)
    cs = await pg.fetch("select c.*, c.id::text as id from campaigns c where c.status = 'running'"
                        + (" and c.id = $1::uuid" if cid else ""), *([cid] if cid else []))
    prices = await _prices()
    reply_to = mailer.clean_reply_to(settings.get("sender_email"))
    lately = await _mailed_lately()
    sent = unclear = 0
    more = False

    def out_of_time() -> bool:
        return monotonic() - started > budget_s

    links: dict = {}
    if not cid:
        try:
            links = await optin.send_pending(site, deadline=out_of_time)
        except Exception:  # noqa: BLE001 — the steps go out regardless
            logger.exception("opt-in links: sending the pending ones failed")
        if progress is not None and links:
            progress.update(links)

    for c in cs:
        if out_of_time():
            more = True
            break
        steps = [s for s in await _steps(c["id"]) if s["channel"] == "email" and s["enabled"]]
        if not steps:
            continue
        recs = await _recipients(c["id"])
        by_id = {r["id"]: r for r in recs}
        done = await _done(c["id"])
        today = _today(c)
        zone = local_time.zone(c.get("country") or "AT")
        now_local = _now().astimezone(zone)

        def mailed_today(pid: str) -> bool:
            return any(t.astimezone(zone).date() == today for t in lately.get(pid, []))

        # Retries of sends whose outcome was unclear, under the same key.
        if mailer.idempotent():
            for u in await pg.fetch(
                    "select id::text as id, recipient_id::text as rid, step_n, template_id::text as tid "
                    "from campaign_events where campaign_id = $1::uuid and kind = 'email_sent' "
                    "and outcome = 'unclear' and created_at > now() - $2::interval", c["id"], IDEMPOTENT_FOR):
                r = by_id.get(u["rid"])
                to = cmp.email_to(r) if r else None
                if out_of_time():
                    more = True
                    break
                if not r or not to or not u["tid"] or not await _sendable(r["prospect_id"], to):
                    continue
                f = await _fill(r, await _template(u["tid"]), site, settings, prices)
                status = await mailer.send_status(
                    to=to, subject=f["subject"] or c["name"], text=f"{f['body']}\n\n--\n{f['footer']}",
                    reply_to=reply_to, idempotency_key=u["id"], headers=_unsubscribe(f), sender=sender,
                    from_name=mailer.campaign_sender_name())
                if await _finish_claim(u["id"], status, c, r, u["step_n"], f["subject"] or c["name"]):
                    sent += 1
                    if progress is not None:
                        progress["campaign_emails_sent"] = sent
        for st in steps:
            if not nightly and now_local.time() < st["send_time"] and (
                    hourly or cmp.step_day(c.get("start_at"), st["day_offset"], c.get("country") or "AT") == today):
                continue
            for r in recs:
                if _decide(c, st, r, done, today, settings)["state"] != "due":
                    continue
                if mailed_today(r["prospect_id"]):
                    continue      # one campaign e-mail per business and day
                to = cmp.email_to(r)
                tid = _template_for(st, r)
                if not tid or not to:
                    continue
                if out_of_time():
                    more = True
                    break
                t = await _template(tid)
                f = await _fill(r, t, site, settings, prices)
                if f["missing"] or not await _sendable(r["prospect_id"], to):
                    continue
                claim = await pg.fetchval(
                    "insert into campaign_events (campaign_id, recipient_id, step_n, kind, channel, outcome, body, "
                    "template_id) values ($1::uuid, $2::uuid, $3, 'email_sent', 'email', 'sending', $4, $5::uuid) "
                    "on conflict (recipient_id, step_n) where kind = 'email_sent' do nothing returning id::text",
                    c["id"], r["id"], st["n"], f"E-Mail wird gesendet: {f['subject']}", tid)
                done.setdefault(r["id"], set()).add(st["n"])
                if not claim:
                    continue      # another tick has it, or it went out already
                lately.setdefault(r["prospect_id"], []).append(_now())
                try:
                    status = await mailer.send_status(
                        to=to, subject=f["subject"] or c["name"], text=f"{f['body']}\n\n--\n{f['footer']}",
                        reply_to=reply_to, idempotency_key=claim, headers=_unsubscribe(f), sender=sender,
                    from_name=mailer.campaign_sender_name())
                except Exception:  # noqa: BLE001 — it may have gone out
                    logger.exception("campaign e-mail failed")
                    status = mailer.UNCLEAR
                if await _finish_claim(claim, status, c, r, st["n"], f["subject"] or c["name"]):
                    sent += 1
                elif status == mailer.UNCLEAR:
                    unclear += 1
                else:
                    done[r["id"]].discard(st["n"])
                    lately[r["prospect_id"]].pop()
                if progress is not None:
                    progress.update(campaign_emails_sent=sent, campaign_emails_unclear=unclear)
            if more:
                break
    return {"sent": sent, "unclear": unclear, "more": more, "email_enabled": True, "mailer": True, **links}


@router.post("/tick")
async def run_tick(request: Request, _: dict = Depends(require_admin)):
    return await tick(site=_site(request))


class ClaimIn(BaseModel):
    action: str = Field(pattern="^(release|confirm)$")


@router.post("/{cid}/recipients/{rid}/email/{n}")
async def resolve_claim(cid: str, rid: str, n: int, body: ClaimIn, admin: dict = Depends(require_admin)):
    """An e-mail whose sending is unclear, decided by the owner: `confirm`
    (it arrived: counts as sent) or `release` (it did not: the next run
    sends it again)."""
    c = await _campaign(cid)
    r = await _recipient(cid, rid)
    claim = await pg.fetchrow(
        "select id::text as id, body from campaign_events where campaign_id = $1::uuid and recipient_id = $2::uuid "
        "and step_n = $3 and kind = 'email_sent' and outcome in ('unclear', 'sending') "
        "and (outcome = 'unclear' or created_at < now() - $4::interval)", cid, rid, n, STALE_CLAIM)
    if not claim:
        raise HTTPException(404, "Kein E-Mail-Versand mit unklarem Ausgang für diesen Schritt")
    subject = (claim["body"] or "").split(":", 1)[-1].strip()
    async with pg.transaction() as con:
        if body.action == "confirm":
            await con.execute("update campaign_events set outcome = 'sent', body = $2 where id = $1::uuid",
                              claim["id"], f"E-Mail gesendet (bestätigt): {subject}")
            await _prospect_log(con, r["prospect_id"], "email", "campaign_email",
                                f"{c['name']}: E-Mail „{subject}“ (Schritt {n}), Zustellung bestätigt",
                                admin.get("id"), status="contacted")
        else:
            await con.execute("delete from campaign_events where id = $1::uuid", claim["id"])
            await con.execute(
                "insert into campaign_events (campaign_id, recipient_id, step_n, kind, outcome, body, created_by) "
                "values ($1::uuid, $2::uuid, null, 'note', 'email_released', $3, $4::uuid)", cid, rid,
                f"E-Mail „{subject}“ (Schritt {n}) nicht angekommen: wird beim nächsten Lauf erneut gesendet",
                admin.get("id"))
    return await get_campaign(cid, admin)


# ── Public: the preview page a letter points to ────────────────────────

async def _by_code(code: str) -> Optional[dict]:
    if not cmp.valid_code(code):
        return None
    return await pg.fetchrow(
        "select r.id::text as id, r.campaign_id::text as campaign_id, r.prospect_id::text as prospect_id, "
        "r.code, r.state, r.visits, r.last_visit_at, r.callback_at, c.name as campaign_name, c.status as campaign_status, "
        "p.name, p.city, p.country, p.do_not_contact, p.status, p.email::text as email, "
        "d.id::text as demo_id, d.delete_after as demo_until "
        "from campaign_recipients r join campaigns c on c.id = r.campaign_id join prospects p on p.id = r.prospect_id "
        # The public preview closes after its 60 days, also for a customer
        # whose demo is kept for the website handover (sales.demo_kept_sql): kept
        # is for the owner's file and the handover, not a public link.
        "left join lateral (select id, delete_after from prospect_demos where prospect_id = p.id and kind = 'site' "
        "and delete_after >= current_date order by created_at desc limit 1) d on true where r.code = $1", code)


def _gone() -> HTTPException:
    return HTTPException(404, "Link nicht gefunden")


def _ip(request: Request) -> str:
    from routes import site_open_routes
    return site_open_routes._ip_hash(request)


@public_router.get("/{code}")
async def open_info(code: str, request: Request, peek: bool = Query(False)):
    """peek: the objection page loads the same facts without it being a visit."""
    r = await _by_code(code)
    if not r or r["do_not_contact"]:
        raise _gone()
    # A visit counts once per half hour: a reload is not a second visit.
    # The owner checking the page while signed in is not the business.
    now = _now()
    try:
        viewer = await auth.get_current_user_optional(request)
    except Exception:  # noqa: BLE001 — a broken cookie is an anonymous visitor
        viewer = None
    if auth.is_admin(viewer) or peek:
        pass
    elif not r["last_visit_at"] or r["last_visit_at"] < now - timedelta(minutes=30):
        first = not r["visits"]
        async with pg.transaction() as con:
            await con.execute(
                "update campaign_recipients set visits = visits + 1, first_visit_at = coalesce(first_visit_at, now()), "
                "last_visit_at = now() where id = $1::uuid", r["id"])
            await con.execute(
                "insert into campaign_events (campaign_id, recipient_id, kind, body) values ($1::uuid, $2::uuid, "
                "'visit', $3)", r["campaign_id"], r["id"],
                "Vorschau-Seite zum ersten Mal geöffnet" if first else "Vorschau-Seite wieder geöffnet")
            if first:
                await _prospect_log(con, r["prospect_id"], "note", "demo_viewed",
                                    f"{r['campaign_name']}: Vorschau-Seite geöffnet")
    else:
        await pg.execute("update campaign_recipients set last_visit_at = now() where id = $1::uuid", r["id"])
    s = await _settings()
    owner_view = auth.is_admin(viewer)
    from routes import site_open_routes
    return Response(content=_json({
        "business": r["name"], "city": r["city"], "demo": bool(r["demo_id"]),
        "valid_until": r["demo_until"].isoformat() if r["demo_until"] else None,
        "sender": {"name": s.get("sender_name"), "company": s.get("sender_company"),
                   "phone": s.get("sender_phone"), "email": s.get("sender_email")},
        "callback_requested": bool(r["callback_at"]),
        "turnstile_site_key": site_open_routes._turnstile_site_key(),
        "owner_view": owner_view,
        # The words next to the e-mail tick, by version: the version shown
        # comes back with the form and is stored with the consent.
        "consent_email_text": outreach.CONSENT_WORDING[outreach.CURRENT_WORDING],
        "consent_wording_version": outreach.CURRENT_WORDING,
        # The e-mail tick promises a confirmation mail: it is offered only
        # while that mail can go out (the owner's switch, CAMPAIGN_MAIL_FROM,
        # a mail provider). Otherwise the form asks for a call back only.
        "email_consent": optin.blocked_reason(s) is None,
        # What an objection does (OBJECTION_GRACE_DAYS; unset: erased at once).
        "objection_grace_days": outreach.objection_grace_days(),
    }), media_type="application/json", headers=NOINDEX)


def _json(o: Any) -> str:
    import json
    return json.dumps(o, ensure_ascii=False, default=str)


@public_router.get("/{code}/demo", response_class=HTMLResponse)
async def open_demo(code: str):
    r = await _by_code(code)
    if not r or r["do_not_contact"] or not r["demo_id"]:
        raise _gone()
    row = await pg.fetchrow("select html from prospect_demos where id = $1::uuid", r["demo_id"])
    if not row:
        raise _gone()
    return HTMLResponse(row["html"], headers={
        **NOINDEX, "Content-Disposition": "inline", "Content-Security-Policy": pr.DEMO_CSP,
        "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"})


class CallbackIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=60)
    email: Optional[str] = Field(default=None, max_length=200)
    when: Optional[str] = Field(default=None, max_length=80)
    message: Optional[str] = Field(default=None, max_length=1000)
    consent_phone: bool = False
    consent_email: bool = False
    website: Optional[str] = None            # honeypot: people leave it empty
    turnstile_token: Optional[str] = Field(default=None, max_length=4000)
    # The version of the e-mail consent words the page showed (migration
    # 105); an old page sends none: v1.
    consent_wording_version: Optional[str] = Field(default=None, max_length=40)


async def _limit(con, ip_hash: str, rid: str, per_ip_hour: int, per_code_day: int, kinds: tuple) -> None:
    """The form's rate limit, inside the caller's transaction (`con`).

    Two transaction locks (on the business's code, then on the address hash,
    always in that order) make parallel requests count one after another:
    each sees the rows the ones before it inserted, so a limit of 3 lets
    exactly 3 through however many arrive at once."""
    await con.execute("select pg_advisory_xact_lock(hashtextextended('campaign_form:' || $1, 0))", rid)
    await con.execute("select pg_advisory_xact_lock(hashtextextended('campaign_form_ip:' || $1, 0))", ip_hash)
    n_ip = await con.fetchval(
        "select count(*) from campaign_events where ip_hash = $1 and created_at > now() - interval '1 hour' "
        "and kind = any($2::text[])", ip_hash, list(kinds))
    n_code = await con.fetchval(
        "select count(*) from campaign_events where recipient_id = $1::uuid and created_at > now() - interval '1 day' "
        "and kind = any($2::text[])", rid, list(kinds))
    if n_ip >= per_ip_hour or n_code >= per_code_day:
        raise HTTPException(429, "Zu viele Anfragen – bitte später noch einmal versuchen.")


@public_router.post("/{code}/callback")
async def open_callback(code: str, body: CallbackIn, request: Request):
    r = await _by_code(code)
    if not r or r["do_not_contact"]:
        raise _gone()
    if body.website:
        return Response(content=_json({"ok": True}), media_type="application/json", headers=NOINDEX)
    phone = (body.phone or "").strip()
    email = (body.email or "").strip()
    if not phone and not email:
        raise HTTPException(422, "Bitte Telefonnummer oder E-Mail angeben.")
    if email and not mailer.clean_reply_to(email):
        raise HTTPException(422, "Diese E-Mail-Adresse sieht nicht richtig aus.")
    if len(guard.digits(phone)) and len(guard.digits(phone)) < 6:
        raise HTTPException(422, "Diese Telefonnummer ist zu kurz.")
    from routes import site_open_routes
    if site_open_routes._turnstile_site_key():
        from services.turnstile import verify_turnstile_token
        if not await verify_turnstile_token(body.turnstile_token or ""):
            raise HTTPException(400, "Die Sicherheitsprüfung ist fehlgeschlagen – bitte noch einmal versuchen.")
    ip_hash = _ip(request)
    parts = [body.name.strip()]
    if phone:
        parts.append(f"Tel. {phone}")
    if email:
        parts.append(email)
    if body.when and body.when.strip():
        parts.append(f"„{body.when.strip()}“")
    note = " · ".join(parts) + (f" – {body.message.strip()}" if body.message and body.message.strip() else "")
    consent = []
    optin_id = None
    async with pg.transaction() as con:
        await _limit(con, ip_hash, r["id"], 10, 3, ("callback",))
        # One mail to the admins per business and hour; the in-app
        # notification and the file carry every request.
        mail_admins = not await con.fetchval(
            "select exists (select 1 from campaign_events where recipient_id = $1::uuid and kind = 'callback' "
            "and created_at > now() - interval '1 hour')", r["id"])
        await con.execute(
            "update campaign_recipients set state = case when state in ('active', 'unreachable') then 'callback' else state end, "
            "callback_at = now(), callback_note = $2, replied_at = coalesce(replied_at, now()), updated_at = now() "
            "where id = $1::uuid", r["id"], note[:1200])
        await con.execute(
            "insert into campaign_events (campaign_id, recipient_id, kind, body, ip_hash) "
            "values ($1::uuid, $2::uuid, 'callback', $3, $4)", r["campaign_id"], r["id"],
            f"Rückruf angefordert: {note}"[:5000], ip_hash)
        if body.consent_phone and phone:
            await con.execute("update prospects set consent_phone_at = coalesce(consent_phone_at, now()) "
                              "where id = $1::uuid", r["prospect_id"])
            consent.append("Telefon")
        if body.consent_email and email:
            # The consent is for the address typed into the form: that address
            # is stored with it, and campaign e-mail goes there only (B16).
            # An address stored before stays the business's address but gets
            # no campaign e-mail. A consent for a new address is a new consent.
            # A consent for another address than the one confirmed so far is
            # a new consent: it waits for its own confirmation (double
            # opt-in, migration 105).
            new_addr = await con.fetchval(
                "select consent_email_at is null or lower(email_consent_address::text) is distinct from lower($2::text) "
                "from prospects where id = $1::uuid", r["prospect_id"], email)
            await con.execute(
                "update prospects set "
                "consent_email_at = case when consent_email_at is null "
                "  or lower(email_consent_address::text) is distinct from lower($2::text) then now() "
                "  else consent_email_at end, "
                "email_consent_address = $2::text, email = coalesce(email, $2::text), "
                "emails = case when email is null or lower(email::text) = lower($2::text) "
                "  or exists (select 1 from unnest(coalesce(emails, '{}'::text[])) x where lower(x) = lower($2::text)) "
                "  then emails else array_append(coalesce(emails, '{}'::text[]), $2::text) end "
                "where id = $1::uuid", r["prospect_id"], email)
            if new_addr and await optin.ready(con):
                await con.execute("update prospects set email_optin_confirmed_at = null where id = $1::uuid",
                                  r["prospect_id"])
            version, words = outreach.wording(body.consent_wording_version)
            optin_id = await optin.record(con, prospect_id=r["prospect_id"], address=email, source="campaign_form",
                                          wording_version=version, wording=words, ip_hash=ip_hash,
                                          recipient_id=r["id"])
            consent.append("E-Mail")
        await _prospect_log(con, r["prospect_id"], "note", "callback_request",
                            f"{r['campaign_name']}: Rückruf angefordert – {note}", status="replied")
        if consent:
            await con.execute(
                "insert into prospect_activities (prospect_id, kind, outcome, body) values ($1::uuid, 'consent', "
                "'campaign_form', $2)", r["prospect_id"],
                f"Einwilligung über das Rückruf-Formular der Vorschau-Seite: "
                f"{', '.join(f'E-Mail an {email}' if x == 'E-Mail' else x for x in consent)} "
                f"({_now():%d.%m.%Y %H:%M} UTC)"
                + (f"; Wortlaut-Version {outreach.wording(body.consent_wording_version)[0]}, "
                   "gilt für E-Mails erst nach Bestätigung über den Link an diese Adresse"
                   if "E-Mail" in consent else ""))
        link = f"/owner/kampagnen/{r['campaign_id']}?r={r['id']}"
        await con.execute(
            "insert into notifications (user_id, kind, title, body, link_to) "
            "select id, 'campaign_callback', $1, $2, $3 from users where " + _admin_users(4),
            f"Rückruf: {r['name']}", note[:500], link,
            [e.lower() for e in auth._admin_emails()])
    # The mail names the business and links to the file, nothing more: what
    # the business typed stays in the database, where an objection erases
    # it (it would not reach copies in mailboxes and the provider's logs).
    # An answer to the mail goes straight to the business: to the address it
    # typed into the form, else the one stored for it.
    # The confirmation link for an e-mail consent goes to that address,
    # from the campaign sender, when campaign e-mail may go out at all (the
    # owner's switch, CAMPAIGN_MAIL_FROM, a provider); otherwise the consent
    # waits, unconfirmed, and the owner can send the link later.
    optin_status = None
    if optin_id:
        try:
            optin_status = await optin.send(optin_id, _site(request))
        except Exception:  # noqa: BLE001 — the request is recorded either way
            logger.exception("opt-in mail after a call-back failed")
            optin_status = "error"
    if mail_admins:
        await _mail_admins(f"Rückruf: {r['name']}",
                           f"{r['name']} hat über die Vorschau-Seite ({r['campaign_name']}) um einen Rückruf "
                           f"gebeten.\n\nName, Telefon und Nachricht stehen in der Kampagne: {_site(request)}{link}\n",
                           reply_to=email or r.get("email"))
    return Response(content=_json({"ok": True, "consent": consent,
                                   "optin_mail": optin_status == mailer.SENT}),
                    media_type="application/json", headers=NOINDEX)


# Who hears about a call-back: an admin, or an account on the admin list
# whose address is verified (the same rule as auth: an unverified account
# that merely registered the address is nobody's admin). Parameter n is
# that list.
def _admin_users(n: int) -> str:
    return (f"deleted_at is null and (role = 'admin' "
            f"or (is_email_verified and lower(email::text) = any(${n}::text[])))")


async def _mail_admins(subject: str, text: str, *, reply_to: Optional[str] = None) -> int:
    """Best effort, after the request is recorded: a failed mail must not
    turn the business's call-back request into an error."""
    if not mailer.configured():
        return 0
    n = 0
    try:
        rows = await pg.fetch(
            "select distinct email::text as email from users where email is not null and " + _admin_users(1),
            [e.lower() for e in auth._admin_emails()])
        for u in rows:
            if await mailer.send(to=u["email"], subject=subject, text=text, reply_to=reply_to):
                n += 1
    except Exception:  # noqa: BLE001
        logger.exception("campaign call-back mail to the admins failed")
    return n


class ObjectionIn(BaseModel):
    confirm: bool


@public_router.post("/{code}/objection")
async def open_objection(code: str, body: ObjectionIn, request: Request):
    """Art. 21 objection, as the letter promises. The business is blocked at
    once and for good (its identifiers stay on the block list as hashes):
    no further letter, postcard, e-mail or call, in any campaign. Then:

      · a business with an account, or that is a customer, is not erased
        automatically: it is flagged for the owner (objection_review_*,
        shown in the campaign file and the Prospector);
      · with OBJECTION_GRACE_DAYS set, its data is erased (Art. 17) after
        that many days by the objection_erasure job (services/cron_jobs);
      · unset (the default), it is erased at once, together with every
        campaign row about it. The campaigns keep only a count."""
    if not body.confirm:
        raise HTTPException(422, "confirm")
    r = await _by_code(code)
    if not r:
        raise _gone()
    if r["do_not_contact"]:
        return Response(content=_json({"ok": True, "already": True}), media_type="application/json", headers=NOINDEX)
    ip_hash = _ip(request)
    n_ip = await pg.fetchval(
        "select count(*) from campaign_events where ip_hash = $1 and kind = 'state' "
        "and outcome in ('objection_erased', 'objection_blocked', 'objection_kept') "
        "and created_at > now() - interval '1 hour'", ip_hash)
    if n_ip >= 5:
        raise HTTPException(429, "Zu viele Anfragen – bitte später noch einmal versuchen.")
    cur = await pr._load(r["prospect_id"])
    grace = outreach.objection_grace_days()
    has_105 = await optin.ready()
    result: dict = {"ok": True}
    async with pg.transaction() as con:
        group = await pr._erasure_group(con, cur)
        gids = [g["id"] for g in group]
        # Asked before the block: the block sets the stage to do_not_contact.
        keep = await keep_note(con, gids) if has_105 else None
        stages = await kept_stages(con, gids) if keep else None
        await guard.record_objection(con, [r["prospect_id"]], None, note="Widerspruch über den Kampagnen-Link",
                                     reason="Widerspruch (Art. 21) über den Kampagnen-Link")
        if has_105:
            # Queued preview builds for these businesses stop with the block.
            await con.execute(
                "update prospect_build_queue set status = 'cancelled', reason = 'objection', finished_at = now() "
                "where prospect_id = any($1::uuid[]) and status = 'queued'", gids)
        cids = await con.fetch(
            "select distinct campaign_id::text as cid from campaign_recipients where prospect_id = any($1::uuid[])", gids)
        if keep:
            await con.execute(
                "update prospects set objection_review_at = now(), objection_review_note = $2, "
                "objection_erase_after = null where id = any($1::uuid[])", gids, keep)
            await keep_stages(con, stages)
            for x in cids:
                await con.execute(
                    "insert into campaign_events (campaign_id, recipient_id, kind, outcome, body, ip_hash) "
                    "values ($1::uuid, $2::uuid, 'state', 'objection_kept', $3, $4)",
                    x["cid"], r["id"] if x["cid"] == r["campaign_id"] else None,
                    f"{r['name']}: {keep}", ip_hash)
            await con.execute(
                "insert into notifications (user_id, kind, title, body, link_to) "
                "select id, 'campaign_objection', $1, $2, $3 from users where " + _admin_users(4),
                f"Widerspruch prüfen: {r['name']}", keep[:500], f"/prospector?p={r['prospect_id']}",
                [e.lower() for e in auth._admin_emails()])
            result.update(erased=False, kept=True)
        elif grace:
            until = await con.fetchval(
                "update prospects set objection_erase_after = now() + make_interval(days => $2) "
                "where id = any($1::uuid[]) returning objection_erase_after", gids, grace)
            day = until.astimezone(local_time.zone(r.get("country") or "AT")).date()
            for x in cids:
                await con.execute(
                    "insert into campaign_events (campaign_id, recipient_id, kind, outcome, body, ip_hash) "
                    "values ($1::uuid, $2::uuid, 'state', 'objection_blocked', $3, $4)",
                    x["cid"], r["id"] if x["cid"] == r["campaign_id"] else None,
                    f"Widerspruch über den Link: gesperrt, die Daten werden am {day:%d.%m.%Y} gelöscht", ip_hash)
            result.update(erased=False, erase_on=day.isoformat())
        else:
            for x in cids:
                await con.execute("update campaigns set objections_erased = objections_erased + 1 where id = $1::uuid",
                                  x["cid"])
                await con.execute(
                    "insert into campaign_events (campaign_id, kind, outcome, body, ip_hash) values ($1::uuid, 'state', "
                    "'objection_erased', 'Ein Betrieb hat über den Link widersprochen – gesperrt und Daten gelöscht', $2)",
                    x["cid"], ip_hash)
            await pr.erase_in(con, cur, "Widerspruch (Art. 21) über den Kampagnen-Link", None)
            result.update(erased=True)
    return Response(content=_json(result), media_type="application/json", headers=NOINDEX)


async def kept_stages(con, gids: list[str]) -> dict[str, str]:
    """The stage each row of a business has before its objection is kept for
    the owner: 'customer' for every row when any row or campaign recipient
    says customer, else its own stage. The block trigger then sets the stage
    to do_not_contact; keep_stages stores these in objection_kept_stage, so a
    customer's demo stays exempt from the 60-day purge and the record still
    says it was a customer after the owner's review."""
    rows = await con.fetch(
        "select p.id::text as id, p.status, (p.status = 'customer' or exists (select 1 from campaign_recipients r "
        "where r.prospect_id = p.id and r.state = 'customer')) as customer from prospects p "
        "where p.id = any($1::uuid[])", gids)
    customer = any(r["customer"] for r in rows)
    return {r["id"]: "customer" if customer else r["status"] for r in rows}


async def keep_stages(con, stages: Optional[dict[str, str]]) -> None:
    if stages:
        await con.execute(
            "update prospects p set objection_kept_stage = x.stage from unnest($1::uuid[], $2::text[]) "
            "as x(id, stage) where p.id = x.id and x.stage <> 'do_not_contact'",
            list(stages), list(stages.values()))


async def keep_note(con, gids: list[str]) -> Optional[str]:
    """Why a business that objected is not erased automatically (it has an
    account or is a customer), as the German note for the owner, or None.
    Looks at every row of the business (its duplicates too)."""
    row = await con.fetchrow(
        "select bool_or(p.user_id is not null) as account, bool_or(p.status = 'customer') as customer, "
        "array(select distinct r.state from campaign_recipients r where r.prospect_id = any($1::uuid[])) as states "
        "from prospects p where p.id = any($1::uuid[])", gids)
    has_site = bool(await sales.sites_ready(con) and await con.fetchval(
        "select 1 from customer_sites where prospect_id = any($1::uuid[]) limit 1", gids))
    return outreach.keep_reason(user_id="x" if row and row["account"] else None,
                                status="customer" if row and row["customer"] else None,
                                has_site=has_site, recipient_states=(row or {}).get("states") or ())
