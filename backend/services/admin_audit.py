"""The admin audit trail (migration 106): one row per change an admin makes.

How a row is written. `auth.require_admin` is the guard of every admin and
owner route (admin, owner catalogue and sites, Prospector, campaigns, trade
approvals, plans, privacy requests, feedback). It is a dependency with
`yield`: once the route has finished without an error, and the method
changes something (POST, PUT, PATCH, DELETE), it calls `write_for_request`,
which writes the row before the answer leaves. A route that fails writes
nothing (it changed nothing). So a new admin route is audited by having
the guard every admin route already has; there is no call to forget.

What the row says comes from ACTIONS: the route's action name and the kind
of thing it changes. tests/test_admin_audit.py walks every mounted route and
fails when a mutating admin route is missing from ACTIONS (or one in ACTIONS
no longer exists), the way the plan gate's walk does for tenant routes. A
route missing from ACTIONS is still written (action = method and path), so
a gap costs a name, never a row.

The target id is the last id in the path ({pid}, {cid}/{rid} → rid); the
other path ids go into details. A route that creates something can name the
new id with `note(target_id=...)`, and add a detail the request alone does
not show.

Details are short and stripped: the names of the fields sent, and values
only where they are a flag, a number or a short code under a key that is
known to hold no personal data (status, plan, outcome ...). Free text, names,
addresses, e-mail addresses, phone numbers, passwords, codes and tokens are
never stored, only that the field was sent. The caller's address is kept as
a keyed hash, never in the clear.

Retention: AUDIT_RETENTION_DAYS (unset or 0 = keep). The nightly
security_traces job deletes older rows (purge_expired).
"""
from __future__ import annotations

import contextvars
import hashlib
import hmac
import ipaddress
import json
import logging
import os
import re
from typing import Any, Optional

log = logging.getLogger(__name__)

MUTATING = frozenset({"POST", "PUT", "PATCH", "DELETE"})

# route key → (action, target type). Grouped by area, like the screens.
ACTIONS: dict[str, tuple[str, str]] = {
    # Admin: businesses, trades, documents, price index
    "POST /api/admin/price-index/recompute": ("price_index.recompute", "price_index"),
    "PATCH /api/admin/users/{user_id}/ban": ("user.ban", "user"),
    "PATCH /api/admin/users/{user_id}/trades": ("user.trades", "user"),
    "POST /api/admin/trade-requests/{request_id}/decide": ("trade_request.decide", "trade_request"),
    "PATCH /api/admin/pros/{pro_id}/verify": ("pro.verify_document", "pro"),
    "PATCH /api/admin/feedback/{feedback_id}": ("feedback.update", "feedback"),
    "PATCH /api/privacy/admin/requests/{request_id}": ("privacy_request.update", "privacy_request"),
    # Plans
    "POST /api/admin/plans/{pro_id}/activate": ("plan.activate", "pro"),
    "POST /api/admin/plans/{pro_id}/extend": ("plan.extend", "pro"),
    "POST /api/admin/plans/{pro_id}/end": ("plan.end", "pro"),
    "POST /api/admin/plan-requests/{request_id}/done": ("plan_request.done", "plan_request"),
    # Owner: catalogue and customer sites
    "PUT /api/owner/catalog/items/{key}": ("catalog.item_save", "catalog_item"),
    "POST /api/owner/sites": ("site.create", "site"),
    "PATCH /api/owner/sites/{sid}": ("site.update", "site"),
    "DELETE /api/owner/sites/{sid}": ("site.delete", "site"),
    "POST /api/owner/sites/{sid}/entries": ("site_entry.create", "site"),
    "PATCH /api/owner/sites/{sid}/entries/{eid}": ("site_entry.update", "site_entry"),
    "DELETE /api/owner/sites/{sid}/entries/{eid}": ("site_entry.delete", "site_entry"),
    "POST /api/owner/sites/{sid}/months/{ym}/bill": ("site_month.bill", "site_month"),
    "DELETE /api/owner/sites/{sid}/months/{ym}/bill": ("site_month.unbill", "site_month"),
    # Prospector
    "POST /api/prospector/suppressions": ("suppression.add", "suppression"),
    "DELETE /api/prospector/suppressions/{sid}": ("suppression.delete", "suppression"),
    "POST /api/prospector/views": ("prospector_view.save", "prospector_view"),
    "DELETE /api/prospector/views/{vid}": ("prospector_view.delete", "prospector_view"),
    "POST /api/prospector/source": ("prospector.source", "prospector_run"),
    "POST /api/prospector": ("prospect.create", "prospect"),
    "POST /api/prospector/bulk": ("prospect.bulk", "prospect"),
    "POST /api/prospector/check-websites": ("prospect.check_websites", "prospect"),
    "PATCH /api/prospector/{pid}": ("prospect.update", "prospect"),
    "DELETE /api/prospector/{pid}": ("prospect.erase", "prospect"),
    "POST /api/prospector/{pid}/activities": ("prospect_activity.create", "prospect"),
    "DELETE /api/prospector/{pid}/activities/{aid}": ("prospect_activity.delete", "prospect_activity"),
    "POST /api/prospector/{pid}/rescore": ("prospect.rescore", "prospect"),
    "POST /api/prospector/{pid}/demos": ("prospect_demo.create", "prospect"),
    "DELETE /api/prospector/{pid}/demos/{did}": ("prospect_demo.delete", "prospect_demo"),
    "DELETE /api/prospector/{pid}/letter-returned": ("prospect.letter_returned_undo", "prospect"),
    "POST /api/prospector/{pid}/invite": ("prospect.invite", "prospect"),
    "POST /api/prospector/{pid}/account": ("prospect.link_account", "prospect"),
    "DELETE /api/prospector/{pid}/account": ("prospect.unlink_account", "prospect"),
    "POST /api/prospector/{pid}/demos/{did}/share": ("prospect_demo.share", "prospect_demo"),
    "DELETE /api/prospector/{pid}/demos/{did}/share": ("prospect_demo.unshare", "prospect_demo"),
    "POST /api/prospector/{pid}/build": ("prospect.build_start", "prospect"),
    # Campaigns
    "PUT /api/campaigns/settings": ("campaign_settings.save", "campaign_settings"),
    "POST /api/campaigns/templates": ("campaign_template.create", "campaign_template"),
    "PATCH /api/campaigns/templates/{tid}": ("campaign_template.update", "campaign_template"),
    "POST /api/campaigns/templates/{tid}/copy": ("campaign_template.copy", "campaign_template"),
    "DELETE /api/campaigns/templates/{tid}": ("campaign_template.delete", "campaign_template"),
    "POST /api/campaigns": ("campaign.create", "campaign"),
    "PATCH /api/campaigns/{cid}": ("campaign.update", "campaign"),
    "DELETE /api/campaigns/{cid}": ("campaign.delete", "campaign"),
    "PUT /api/campaigns/{cid}/steps": ("campaign.steps", "campaign"),
    "POST /api/campaigns/{cid}/start": ("campaign.start", "campaign"),
    "POST /api/campaigns/{cid}/pause": ("campaign.pause", "campaign"),
    "POST /api/campaigns/{cid}/resume": ("campaign.resume", "campaign"),
    "POST /api/campaigns/{cid}/finish": ("campaign.finish", "campaign"),
    "POST /api/campaigns/{cid}/recipients": ("campaign_recipient.add", "campaign"),
    "DELETE /api/campaigns/{cid}/recipients/{rid}": ("campaign_recipient.remove", "campaign_recipient"),
    "PATCH /api/campaigns/{cid}/recipients/{rid}": ("campaign_recipient.outcome", "campaign_recipient"),
    "POST /api/campaigns/{cid}/recipients/{rid}/events": ("campaign_recipient.event", "campaign_recipient"),
    "POST /api/campaigns/{cid}/recipients/{rid}/invite": ("campaign_recipient.invite", "campaign_recipient"),
    "POST /api/campaigns/{cid}/recipients/{rid}/invite/send": ("campaign_recipient.invite_send", "campaign_recipient"),
    "POST /api/campaigns/{cid}/recipients/{rid}/email/{n}": ("campaign_recipient.email_resolve", "campaign_recipient"),
    "POST /api/campaigns/{cid}/steps/{n}/printed": ("campaign_step.printed", "campaign_step"),
    "POST /api/campaigns/tick": ("campaign.tick", "campaign"),
}

# Written by the two-factor routes themselves (routes/mfa_routes.py): they
# are an admin's own security settings, not an admin route.
MFA_ACTIONS = ("mfa.enable", "mfa.disable", "mfa.recovery_regenerate", "mfa.recovery_login")

# Values kept for these keys only, and only as a short code (see _token).
SAFE_KEYS = frozenset({
    "status", "state", "outcome", "action", "kind", "type", "decision", "mode", "plan",
    "plan_key", "tier", "period", "channel", "step", "step_n", "steps", "role", "country",
    "trade", "trades", "enabled_trades", "category_key", "category", "categories", "months",
    "days", "until", "valid_until", "start_at", "end_on", "banned", "verified", "approved",
    "licence_status", "insurance_status", "meister_status", "doc", "document", "scope",
    "source", "priority", "visibility", "live_on", "ended_on", "domain_owner", "dns_owner",
    "reason_code", "limit", "enabled", "month", "test", "dry_run", "n", "count", "billing",
})
# Never even a length: these name secrets.
SECRET_KEYS = re.compile(r"pass|secret|token|code|otp|key|auth|cookie|session|iban|signature", re.I)
_TOKEN = re.compile(r"^[A-Za-z0-9_.:\-+]{1,40}$")
_ID = re.compile(r"^[0-9a-fA-F-]{8,40}$|^[0-9]{1,12}$|^[A-Za-z0-9_.:\-]{1,64}$")
MAX_FIELDS = 40
MAX_LIST = 20
MAX_DETAILS_BYTES = 2000
MAX_BODY_BYTES = 256 * 1024

_NOTE: contextvars.ContextVar[Optional[dict]] = contextvars.ContextVar("admin_audit_note", default=None)


def route_key(method: str, path: str) -> str:
    return f"{method.upper()} {path}"


def action_for(method: str, path: str) -> tuple[str, Optional[str]]:
    """(action, target type) for a route; unknown routes are named by their
    method and path rather than skipped."""
    hit = ACTIONS.get(route_key(method, path))
    if hit:
        return hit
    return f"{method.lower()} {path}", None


def begin() -> contextvars.Token:
    """A fresh note for the request now running (auth.require_admin)."""
    return _NOTE.set({})


def end(token: contextvars.Token) -> None:
    try:
        _NOTE.reset(token)
    except ValueError:  # reset from another context: nothing to undo there
        pass


def note(*, target_id: Any = None, **details: Any) -> None:
    """For a route: name the id it created, or add a detail the request does
    not carry. Ignored outside an audited request."""
    cur = _NOTE.get()
    if cur is None:
        return
    if target_id is not None:
        cur["target_id"] = str(target_id)
    if details:
        cur.setdefault("details", {}).update(_clean_dict(details, depth=1))


# ── stripping ─────────────────────────────────────────────────────────

def _token(v: Any) -> bool:
    return isinstance(v, str) and bool(_TOKEN.match(v))


def _clean_value(key: str, v: Any, depth: int) -> Any:
    """The value to keep for one field, or ... (Ellipsis) to keep only its
    name."""
    if key not in SAFE_KEYS and SECRET_KEYS.search(key):
        return ...
    if v is None or isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v
    if key in SAFE_KEYS:
        if _token(v):
            return v
        if isinstance(v, list) and len(v) <= MAX_LIST and all(_token(x) or isinstance(x, (int, float, bool)) for x in v):
            return v
    if isinstance(v, list):
        return {"count": len(v)}
    if isinstance(v, dict) and depth > 0:
        return _clean_dict(v, depth - 1)
    return ...


def _clean_dict(d: dict, depth: int = 1) -> dict:
    out: dict = {}
    sent: list[str] = []
    for k in list(d.keys())[:MAX_FIELDS]:
        key = str(k)[:40]
        val = _clean_value(key, d[k], depth)
        if val is ...:
            sent.append(key)
        else:
            out[key] = val
    if sent:
        out["_sent"] = sorted(sent)
    return out


def clean_body(body: Any) -> dict:
    """A request body as audit details: field names always, values only
    where they are safe (see the module docstring)."""
    if isinstance(body, dict):
        return _clean_dict(body, depth=1)
    if isinstance(body, list):
        return {"items": len(body)}
    return {}


def _fit(details: dict) -> dict:
    raw = json.dumps(details, default=str, ensure_ascii=False)
    if len(raw.encode("utf-8")) <= MAX_DETAILS_BYTES:
        return details
    keep = {k: details[k] for k in ("ids", "query") if k in details}
    keep["truncated"] = True
    keep["fields"] = sorted(details.get("body", {}).keys())[:MAX_FIELDS] if isinstance(details.get("body"), dict) else []
    return keep


# ── the caller's address ───────────────────────────────────────────────

def client_ip(request) -> Optional[str]:
    fwd = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    cand = fwd or (request.client.host if request.client else None)
    if not cand:
        return None
    try:
        return str(ipaddress.ip_address(cand))
    except ValueError:
        return None


def ip_hash(ip: Optional[str]) -> Optional[str]:
    """Keyed SHA-256 of the address, so the same caller can be followed
    through the trail without the address being stored. Its own key,
    derived from JWT_SECRET, so it matches no other hash in the database."""
    if not ip:
        return None
    secret = os.environ.get("JWT_SECRET") or ""
    key = hmac.new(secret.encode("utf-8"), b"admin-audit-ip-v1", hashlib.sha256).digest()
    return hmac.new(key, ip.encode("utf-8"), hashlib.sha256).hexdigest()[:32]


# ── writing ────────────────────────────────────────────────────────────

async def record(*, actor_id: Optional[str], action: str, method: str = "POST",
                 route: Optional[str] = None, target_type: Optional[str] = None,
                 target_id: Optional[str] = None, details: Optional[dict] = None,
                 ip: Optional[str] = None, con=None) -> None:
    """Write one row. Raises on a database error; the caller decides."""
    from db import pg
    run = con.execute if con is not None else pg.execute
    await run(
        "insert into admin_audit (actor_id, action, method, route, target_type, target_id, "
        "details, ip_hash) values ($1::uuid, $2, $3, $4, $5, $6, $7::jsonb, $8)",
        actor_id, action[:120], method.upper()[:10], (route or "")[:200] or None,
        (target_type or "")[:60] or None, (str(target_id)[:120] if target_id is not None else None),
        json.dumps(_fit(details or {}), default=str, ensure_ascii=False), ip_hash(ip))


async def _body_of(request) -> Any:
    ctype = (request.headers.get("content-type") or "").lower()
    if "json" not in ctype:
        return None
    try:
        raw = await request.body()
    except Exception:  # noqa: BLE001 — a stream already read as a form
        return None
    if not raw or len(raw) > MAX_BODY_BYTES:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


async def write_for_request(request, user: dict) -> None:
    """The row for an admin route that has just succeeded. Never raises: the
    change is made and committed by now, and a 500 would only make the admin
    try it again. A failure is logged loudly instead."""
    method = request.method.upper()
    if method not in MUTATING:
        return
    route = request.scope.get("route")
    path = getattr(route, "path", None) or request.url.path
    action, target_type = action_for(method, path)
    params = {k: str(v)[:120] for k, v in (request.path_params or {}).items()}
    names = list(params.keys())
    target_id = params.get(names[-1]) if names else None
    ids = {k: params[k] for k in names[:-1]}
    noted = _NOTE.get() or {}
    if noted.get("target_id"):
        if target_id is not None:
            ids[names[-1]] = target_id
        target_id = noted["target_id"]
    details: dict = {}
    if ids:
        details["ids"] = ids
    query = {k: v for k, v in request.query_params.items()}
    if query:
        details["query"] = _clean_dict(query, depth=0)
    body = clean_body(await _body_of(request))
    if body:
        details["body"] = body
    if noted.get("details"):
        details["note"] = noted["details"]
    try:
        await record(actor_id=str(user.get("id") or user.get("_id") or "") or None,
                     action=action, method=method, route=path, target_type=target_type,
                     target_id=target_id, details=details, ip=client_ip(request))
    except Exception:  # noqa: BLE001 — see the docstring
        log.error("admin audit row NOT written for %s %s by %s", method, path,
                  user.get("id"), exc_info=True)


# ── reading ────────────────────────────────────────────────────────────

def _filters(actor: Optional[str], action: Optional[str], target_type: Optional[str],
             target_id: Optional[str], date_from, date_to) -> tuple[str, list]:
    where, args = [], []
    if actor:
        args.append(actor)
        where.append(f"a.actor_id::text = ${len(args)}")
    if action:
        args.append(action)
        # "prospect" matches every prospect.* action; an exact name matches itself.
        where.append(f"(a.action = ${len(args)} or a.action like ${len(args)} || '.%')")
    if target_type:
        args.append(target_type)
        where.append(f"a.target_type = ${len(args)}")
    if target_id:
        args.append(target_id)
        where.append(f"a.target_id = ${len(args)}")
    if date_from:
        args.append(date_from)
        where.append(f"a.created_at >= (${len(args)}::date)::timestamp at time zone 'Europe/Vienna'")
    if date_to:
        args.append(date_to)
        where.append(f"a.created_at < ((${len(args)}::date + 1)::timestamp at time zone 'Europe/Vienna')")
    return (" where " + " and ".join(where)) if where else "", args


async def search(*, actor=None, action=None, target_type=None, target_id=None,
                 date_from=None, date_to=None, limit: int = 100, offset: int = 0) -> dict:
    from db import pg
    cond, args = _filters(actor, action, target_type, target_id, date_from, date_to)
    total = await pg.fetchval(f"select count(*) from admin_audit a{cond}", *args)
    rows = await pg.fetch(
        f"select a.id, a.created_at, a.actor_id::text as actor_id, "
        f"coalesce(u.name, '') as actor_name, coalesce(u.email::text, '') as actor_email, "
        f"a.action, a.method, a.route, a.target_type, a.target_id, a.details, a.ip_hash "
        f"from admin_audit a left join users u on u.id = a.actor_id{cond} "
        f"order by a.created_at desc, a.id desc limit ${len(args) + 1} offset ${len(args) + 2}",
        *args, limit, offset)
    out = []
    for r in rows:
        r = dict(r)
        d = r.get("details")
        r["details"] = json.loads(d) if isinstance(d, str) else (d or {})
        out.append(r)
    return {"entries": out, "total": int(total or 0), "limit": limit, "offset": offset}


async def facets() -> dict:
    """What the filters offer: the actors, actions and target types that
    occur."""
    from db import pg
    actors = await pg.fetch(
        "select a.actor_id::text as id, coalesce(u.name, '') as name, "
        "coalesce(u.email::text, '') as email, count(*)::int as n "
        "from admin_audit a left join users u on u.id = a.actor_id "
        "where a.actor_id is not null group by 1, 2, 3 order by n desc limit 100")
    actions = await pg.fetch(
        "select action, count(*)::int as n from admin_audit group by 1 order by 1 limit 500")
    types = await pg.fetch(
        "select target_type, count(*)::int as n from admin_audit "
        "where target_type is not null group by 1 order by 1")
    return {"actors": [dict(r) for r in actors],
            "actions": [dict(r) for r in actions],
            "target_types": [dict(r) for r in types]}


def retention_days() -> Optional[int]:
    raw = (os.environ.get("AUDIT_RETENTION_DAYS") or "").strip()
    if not raw:
        return None
    try:
        days = int(raw)
    except ValueError:
        log.warning("AUDIT_RETENTION_DAYS=%r is not a number; the audit trail is kept", raw)
        return None
    return days if days > 0 else None


async def purge_expired() -> int:
    """Rows older than AUDIT_RETENTION_DAYS; 0 when unset (keep)."""
    from db import pg
    days = retention_days()
    if days is None or not await pg.fetchval("select to_regclass('admin_audit') is not null"):
        return 0
    n = await pg.fetchval(
        "with d as (delete from admin_audit where created_at < now() - make_interval(days => $1) "
        "returning 1) select count(*) from d", days)
    return int(n or 0)
