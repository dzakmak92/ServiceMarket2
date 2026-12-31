"""Admin: users, bans and which calculators each pro may use.

The admin panel (frontend/src/pages/admin) called /api/admin/users and
/api/admin/users/{id}/ban long before anything answered them. This router
answers those two, plus the per-pro calculator switch: the admin enables the
Gewerke a pro holds a trade licence (Gewerbeschein) for.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from auth import require_admin
from db import pg
from services import storage, trades, widget_cache

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/trades")
async def list_trades(_: dict = Depends(require_admin)):
    """The switchable calculators, in display order, with the default set."""
    return {
        "trades": [{"key": k, "label": trades.LABELS.get(k, k)} for k in trades.ALL_TRADES],
        # Nothing until the business chooses its trade (migration 091).
        "default": [],
    }


@router.get("/price-index")
async def price_index_cells(country: Optional[str] = Query(default=None, pattern="^(AT|DE)$"),
                            _: dict = Depends(require_admin)):
    """The pooled price index as it stands (migration 086): exposable cells
    only (n >= 5 from at least three businesses), no business or customer
    data. The feed a catalogue / VortexUnit export reads."""
    from services import price_index
    cells = await price_index.cells_for_export(country)
    return {"cells": cells, "total": len(cells),
            "min_n": price_index.MIN_N, "min_businesses": price_index.MIN_BUSINESSES}


@router.post("/price-index/recompute")
async def price_index_recompute(_: dict = Depends(require_admin)):
    """Rebuild the index now rather than at the next daily run."""
    from services import price_index
    return await price_index.recompute()


@router.get("/users")
async def list_users(role: Optional[str] = Query(default=None, pattern="^(tradesperson|customer|staff|admin)$"),
                     q: Optional[str] = None,
                     year: Optional[int] = None,
                     page: int = Query(default=1, ge=1),
                     per_page: int = Query(default=25, ge=1, le=200),
                     _: dict = Depends(require_admin)):
    where = ["u.deleted_at is null"]
    args: list = []
    if role:
        args.append(role)
        where.append(f"u.role::text = ${len(args)}")
    if q:
        args.append(f"%{q.strip()}%")
        n = len(args)
        where.append(f"(u.name ilike ${n} or u.email::text ilike ${n} or coalesce(u.city, '') ilike ${n}"
                     f" or coalesce(p.business_name, '') ilike ${n})")
    if year:
        args.append(year)
        where.append(f"extract(year from u.created_at) = ${len(args)}")
    cond = " and ".join(where)

    total = await pg.fetchval(
        f"select count(*) from users u left join pro_profiles p on p.user_id = u.id where {cond}", *args)
    args += [per_page, (page - 1) * per_page]
    rows = await pg.fetch(
        f"""
        select u.id::text as id, u.name, u.email::text as email, u.role::text as role, u.country,
               u.city, u.phone, u.lang, u.created_at, u.onboarding_complete, u.is_email_verified,
               coalesce(u.banned, false) as banned,
               -- read through jsonb so the list still works before migration 074
               (to_jsonb(u) ->> 'last_login_at')::timestamptz as last_login_at,
               p.id::text as pro_id, p.business_name, p.licence_status, p.enabled_trades
          from users u
          left join pro_profiles p on p.user_id = u.id
         where {cond}
         order by u.created_at desc
         limit ${len(args) - 1} offset ${len(args)}
        """, *args)
    users = []
    for r in rows:
        r = dict(r)
        stored = r.pop("enabled_trades")
        r["enabled_trades"] = trades.effective(stored) if r["pro_id"] else None
        r["trades_custom"] = stored is not None
        users.append(r)
    return {"users": users, "total": total, "page": page, "per_page": per_page}


class BanIn(BaseModel):
    banned: bool


@router.patch("/users/{user_id}/ban")
async def set_ban(user_id: str, body: BanIn, admin: dict = Depends(require_admin)):
    if str(admin.get("id") or admin.get("_id")) == user_id:
        raise HTTPException(400, "You cannot ban yourself")
    done = await pg.fetchval(
        "update users set banned = $2, updated_at = now() where id::text = $1 returning id::text",
        user_id, body.banned)
    if not done:
        raise HTTPException(404, "User not found")
    return {"id": done, "banned": body.banned}


@router.get("/users/{user_id}/handover")
async def user_handover(user_id: str, _: dict = Depends(require_admin)):
    """Where a business came from (migration 102): the prospect, the campaign
    and the invite that opened its account, the demo kept for its website,
    and what it did with the pre-filled fields at onboarding. Null for an
    account that was not opened through an invite; such an account may
    still have been linked to a prospect by hand in the Prospector
    (`linked_prospect`). A malformed id or a database before migration 102
    has no origin; any other failure is a 500, so the screen can say so
    instead of showing "no invite"."""
    import uuid as _uuid
    from services import prospect_sales
    try:
        user_id = str(_uuid.UUID(user_id))
    except ValueError:
        return {"handover": None, "linked_prospect": None}
    linked = await pg.fetchrow(
        "select id::text as id, ref_code, name, status, linked_at from prospects "
        "where user_id = $1::uuid order by linked_at desc nulls last limit 1", user_id)
    if not await prospect_sales.ready(pg):
        return {"handover": None, "linked_prospect": linked}
    h = await prospect_sales.handover_for(pg, user_id)
    if not h:
        return {"handover": None, "linked_prospect": linked}
    demo = None
    if h.get("demo_id"):
        demo = await pg.fetchrow(
            "select d.id::text as id, d.title, d.created_at, d.delete_after, "
            + prospect_sales.demo_kept_sql("d", sites=await prospect_sales.sites_ready(pg)) + " as kept "
            "from prospect_demos d where d.id = $1::uuid", h["demo_id"])
    prospect = None
    if h.get("prospect_id"):
        prospect = await pg.fetchrow(
            "select id::text as id, ref_code, name, status from prospects where id = $1::uuid", h["prospect_id"])
    req = await pg.fetchrow(
        "select r.id::text as id, r.status, r.requested_trades, r.current_trades, r.decided_at "
        "from trade_change_requests r join pro_profiles p on p.id = r.pro_id "
        "where p.user_id = $1::uuid and r.source = 'invite' order by r.created_at desc limit 1", user_id)
    trade_req = None
    if req:
        trade_req = dict(req)
        trade_req["labels"] = {k: trades.LABELS.get(k, k)
                               for k in {*req["requested_trades"], *req["current_trades"]}}
    return {"linked_prospect": linked, "handover": {
        "prospect": prospect, "prospect_ref": h.get("prospect_ref"),
        "campaign": ({"id": h.get("campaign_id"), "code": h.get("campaign_code"), "name": h.get("campaign_name")}
                     if h.get("campaign_code") else None),
        "invite_created_at": h.get("invite_created_at"), "linked_at": h.get("linked_at"),
        "demo": demo, "prefill": h.get("prefill") or {}, "result": h.get("result"),
        "confirmed_at": h.get("confirmed_at"),
        "trades": h["trades"], "trade_labels": {k: trades.LABELS.get(k, k) for k in h["trades"]},
        "trade_request": trade_req,
    }}


class TradesIn(BaseModel):
    trades: list[str]


@router.patch("/users/{user_id}/trades")
async def set_trades(user_id: str, body: TradesIn, _: dict = Depends(require_admin)):
    """Switch a pro's calculators. Takes the full list of enabled trades."""
    chosen = trades.clean(body.trades)
    cats = await pg.fetchval(
        "select service_categories from pro_profiles where user_id::text = $1", user_id)
    # The profile's categories follow, so the public profile never names a
    # trade the business cannot calculate (migration 091).
    done = await pg.fetchval(
        "update pro_profiles set enabled_trades = $2, service_categories = $3, updated_at = now() "
        "where user_id::text = $1 returning id::text",
        user_id, chosen, trades.categories_for(chosen, cats))
    if not done:
        raise HTTPException(404, "Pro profile not found")
    widget_cache.invalidate_pro(done)
    return {"enabled_trades": chosen, "trades_custom": True}


# ── Trade change requests (migration 091) ─────────────────────────────
# A business changes or adds a trade only with its Gewerbeschein; the admin
# reads the document here and approves or declines.

@router.get("/trade-requests")
async def trade_requests(status: str = Query(default="pending",
                                             pattern="^(pending|approved|declined|withdrawn|all)$"),
                         _: dict = Depends(require_admin)):
    """Requests, oldest open first (newest first for decided ones)."""
    order = "r.created_at" if status == "pending" else "r.created_at desc"
    cond = "" if status == "all" else "and r.status = $1"
    args = [] if status == "all" else [status]
    rows = await pg.fetch(
        f"""
        select r.*, p.business_name, p.licence_status, u.name as user_name,
               u.email::text as user_email, u.id::text as user_id
          from trade_change_requests r
          join pro_profiles p on p.id = r.pro_id
          join users u on u.id = p.user_id
         where u.deleted_at is null {cond}
         order by {order}
         limit 200
        """, *args)
    out = []
    for r in rows:
        d = dict(r)
        d["id"] = str(d["id"])
        d["pro_id"] = str(d["pro_id"])
        d["decided_by"] = str(d["decided_by"]) if d.get("decided_by") else None
        d["licence_url"] = await _signed(d.pop("licence_ref"))
        d["labels"] = {k: trades.LABELS.get(k, k)
                       for k in {*d["current_trades"], *d["requested_trades"]}}
        out.append(d)
    return {"requests": out, "pending": await pg.fetchval(
        "select count(*) from trade_change_requests where status = 'pending'")}


class TradeDecisionIn(BaseModel):
    approve: bool
    note: Optional[str] = None


@router.post("/trade-requests/{request_id}/decide")
async def decide_trade_request(request_id: str, body: TradeDecisionIn,
                               admin: dict = Depends(require_admin)):
    """Approve: the business's trades become the requested list (Folierung
    stays as it was) and the profile's categories follow. Decline: nothing
    changes but the request. Either way the business is told."""
    from services.notify import notify_pro
    note = (body.note or "").strip()[:1000] or None
    admin_id = str(admin.get("id") or admin.get("_id") or "") or None
    async with pg.transaction() as con:
        req = await con.fetchrow(
            "select * from trade_change_requests where id::text = $1 for update", request_id)
        if not req:
            raise HTTPException(404, "Antrag nicht gefunden")
        if req["status"] != "pending":
            raise HTTPException(409, "Über diesen Antrag ist bereits entschieden")
        if body.approve:
            prof = await con.fetchrow(
                "select enabled_trades, service_categories from pro_profiles where id = $1 for update",
                req["pro_id"])
            keep_fol = trades.FOLIERUNG in (prof["enabled_trades"] or [])
            new = trades.clean([*req["requested_trades"], *([trades.FOLIERUNG] if keep_fol else [])])
            await con.execute(
                "update pro_profiles set enabled_trades = $2, service_categories = $3, "
                "updated_at = now() where id = $1",
                req["pro_id"], new, trades.categories_for(new, prof["service_categories"]))
        row = await con.fetchrow(
            "update trade_change_requests set status = $2, decided_by = $3::uuid, "
            "decision_note = $4, decided_at = now() where id = $1 returning *",
            req["id"], "approved" if body.approve else "declined", admin_id, note)
    if body.approve:
        widget_cache.invalidate_pro(req["pro_id"])
    names = ", ".join(trades.LABELS.get(t, t) for t in row["requested_trades"])
    if row.get("source") == "invite":
        # The trade came with the invite (migration 102): the business never
        # filed a request, so it is not told about "its request".
        added = ", ".join(trades.LABELS.get(t, t) for t in row["requested_trades"]
                          if t not in (row["current_trades"] or []))
        if body.approve:
            title = "Gewerk bestätigt"
            text = f"Das Gewerk aus Ihrer Einladung ist bestätigt: {added}. Ihre Gewerke: {names}."
        else:
            title = "Gewerk aus der Einladung nicht bestätigt"
            text = (f"Das Gewerk aus Ihrer Einladung ({added}) konnten wir nicht bestätigen."
                    + (f" Begründung: {note}" if note else "")
                    + " Eine Änderung beantragen Sie in den Einstellungen unter Gewerk mit Ihrem Gewerbeschein.")
    elif body.approve:
        title, text = "Gewerk freigegeben", f"Ihr Antrag ist freigegeben. Ihre Gewerke: {names}."
    else:
        title = "Gewerk-Antrag abgelehnt"
        text = "Ihr Antrag auf die Gewerke " + names + " wurde abgelehnt." + (
            f" Begründung: {note}" if note else "")
    await notify_pro(str(row["pro_id"]), kind="trade_request", title=title, body=text,
                     link_to="/settings?tab=services_areas", personal_data=False)
    d = dict(row)
    d["id"] = str(d["id"])
    d["pro_id"] = str(d["pro_id"])
    d["decided_by"] = admin_id
    d.pop("licence_ref", None)
    return d


# ── Document verification ──────────────────────────────────────────────
# The Verifications tab called both of these and got 404, so a document a
# pro uploaded (Settings → Firmendokumente) could never be approved and the
# badge it is for never appeared.
_DOCS = ("licence", "insurance", "meister")


async def _signed(ref: Optional[str]) -> Optional[str]:
    if not ref:
        return None
    try:
        return await storage.signed_url_for(ref)
    except Exception:  # noqa: BLE001 — a broken ref must not hide the whole queue
        return None


@router.get("/verifications")
async def verifications(_: dict = Depends(require_admin)):
    """Pros with at least one document waiting for a decision, oldest first."""
    rows = await pg.fetch(
        """
        select p.id::text as id, p.business_name,
               p.licence_file_id, p.licence_status,
               p.insurance_file_id, p.insurance_status,
               p.meister_file_id, p.meister_status,
               u.name as user_name, u.email::text as user_email,
               u.phone as user_phone, u.country as user_country
          from pro_profiles p join users u on u.id = p.user_id
         where u.deleted_at is null
           and 'pending' in (p.licence_status, p.insurance_status, p.meister_status)
         order by p.updated_at
        """)
    pros = []
    for r in rows:
        r = dict(r)
        for k in _DOCS:
            r[f"{k}_url"] = await _signed(r.pop(f"{k}_file_id"))
        pros.append(r)
    return {"pros": pros}


class VerifyIn(BaseModel):
    licence_status: Optional[str] = None
    insurance_status: Optional[str] = None
    meister_status: Optional[str] = None


@router.patch("/pros/{pro_id}/verify")
async def verify_pro(pro_id: str, body: VerifyIn, _: dict = Depends(require_admin)):
    data = {k: v for k, v in body.model_dump(exclude_none=True).items()}
    if not data:
        raise HTTPException(400, "Nothing to change")
    if any(v not in ("missing", "pending", "verified", "rejected") for v in data.values()):
        raise HTTPException(400, "status must be missing, pending, verified or rejected")
    cols = list(data)
    sets = ", ".join(f"{c} = ${i}" for i, c in enumerate(cols, start=2))
    # The badges follow the statuses, in the same statement, so they cannot
    # disagree: a badge on the public profile is a claim the platform makes.
    row = await pg.fetchrow(
        f"""
        update pro_profiles set {sets}, updated_at = now()
         where id::text = $1
        returning id::text, licence_status, insurance_status, meister_status
        """, pro_id, *data.values())
    if not row:
        raise HTTPException(404, "Pro profile not found")
    await pg.execute(
        """
        update pro_profiles
           set is_licensed = (licence_status = 'verified'),
               is_verified = (licence_status = 'verified'),
               is_insured  = (insurance_status = 'verified')
         where id::text = $1
        """, pro_id)
    return dict(row)


# ── Website widgets running without clearance (migration 100) ─────────
# Switching the widget on needs a confirmed address, a verified licence and
# confirmed rates (routes/calculator_routes.py). A widget that was already
# running when that rule came in, or whose licence was later rejected, is
# not switched off silently: it is listed here for the admin to follow up.

@router.get("/widget-flags")
async def widget_flags(_: dict = Depends(require_admin)):
    """Enabled widgets whose business would not be allowed to switch them
    on today, with what is missing (calculator_routes.clearance_missing)."""
    from routes.calculator_routes import clearance_missing
    from services import calculator_public as cp, email_verification
    rates = "p.rates_confirmed_at" if await email_verification.ready() else "null::timestamptz"
    rows = await pg.fetch(
        f"""
        select c.pro_id::text as pro_id, c.mode, c.updated_at as widget_updated_at,
               p.business_name, coalesce(p.licence_status, 'missing') as licence_status,
               {rates} as rates_confirmed_at, u.name as user_name, u.email::text as email,
               u.role::text as role, coalesce(u.is_email_verified, false) as is_email_verified
          from website_calculators c
          join pro_profiles p on p.id = c.pro_id
          join users u on u.id = p.user_id
         where c.enabled and u.deleted_at is null
         order by p.business_name nulls last, u.email
        """)
    flags = []
    for r in rows:
        r = dict(r)
        missing = clearance_missing(r, cp.mode_of(r))
        if not missing:
            continue
        flags.append({
            "pro_id": r["pro_id"], "business_name": r["business_name"],
            "user_name": r["user_name"], "email": r["email"], "mode": cp.mode_of(r),
            "missing": missing, "licence_status": r["licence_status"],
            "rates_confirmed_at": r["rates_confirmed_at"],
            "widget_updated_at": r["widget_updated_at"],
        })
    return {"flags": flags, "total": len(flags)}


# ── Overview ───────────────────────────────────────────────────────────
# The Overview tab called four routes that were never mounted and rendered
# the failure as "0 users / €0 MRR" while 22 accounts existed. These answer
# with counts the database actually holds. There is no MRR or fee revenue to
# report — no billing rail exists — so nothing here pretends there is.

@router.get("/stats")
async def stats(_: dict = Depends(require_admin)):
    row = await pg.fetchrow(
        """
        select
          (select count(*) from users where deleted_at is null) as total_users,
          (select count(*) from users where deleted_at is null and role = 'tradesperson') as total_pros,
          (select count(*) from users where deleted_at is null and role = 'tradesperson'
              and created_at >= now() - interval '30 days') as new_pros_30d,
          (select count(*) from users where deleted_at is null and role = 'tradesperson'
              and onboarding_complete) as onboarded_pros,
          (select count(*) from users where deleted_at is null and banned) as banned_users,
          (select count(*) from pro_profiles p join users u on u.id = p.user_id
            where u.deleted_at is null
              and 'pending' in (p.licence_status, p.insurance_status, p.meister_status)) as pending_verifications,
          (select count(*) from jobs where status in ('accepted', 'scheduled', 'in_progress')) as active_jobs,
          (select count(*) from jobs) as total_jobs,
          (select count(*) from quotes where created_at >= now() - interval '30 days') as quotes_30d,
          -- A Storno is a credit note, not an invoice that was written.
          (select count(*) from invoices where status in ('issued', 'delivered')
              and type <> 'storno' and issue_date >= current_date - 30) as invoices_30d,
          (select count(*) from feedback where status = 'open') as open_feedback
        """)
    return dict(row)


@router.get("/signups")
async def signups(months: int = Query(default=6, ge=1, le=24), _: dict = Depends(require_admin)):
    """New pro accounts per calendar month, oldest first, empty months included."""
    rows = await pg.fetch(
        """
        select to_char(m, 'YYYY-MM') as month,
               (select count(*) from users u
                 where u.role = 'tradesperson' and u.deleted_at is null
                   and u.created_at >= m and u.created_at < m + interval '1 month') as pros
          from generate_series(date_trunc('month', now()) - ($1 - 1) * interval '1 month',
                               date_trunc('month', now()), interval '1 month') as m
         order by m
        """, months)
    return {"series": rows}


@router.get("/recent-activity")
async def recent_activity(limit: int = Query(default=15, ge=1, le=50), _: dict = Depends(require_admin)):
    """Sign-ups and feedback, newest first. Structured, not prose, so the
    panel can word it in the admin's language."""
    rows = await pg.fetch(
        """
        (select 'signup' as kind, coalesce(nullif(p.business_name, ''), nullif(u.name, ''), u.email::text) as label,
                u.email::text as detail, u.created_at as at
           from users u left join pro_profiles p on p.user_id = u.id
          where u.deleted_at is null and u.role = 'tradesperson'
          order by u.created_at desc limit $1)
        union all
        (select 'feedback', coalesce(nullif(u.name, ''), u.email::text, '—'), f.subject, f.created_at
           from feedback f left join users u on u.id = f.user_id
          order by f.created_at desc limit $1)
        order by at desc
        limit $1
        """, limit)
    return {"events": rows}
