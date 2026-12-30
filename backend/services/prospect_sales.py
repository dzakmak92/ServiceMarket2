"""From prospect to account: invite links and the prospect ↔ user link.

The pipeline ended in labels. Now a prospect can carry the ServiceMarket
account it became (prospects.user_id, migration 073), either because the
business signed up through its invite link or because the owner linked an
existing account by e-mail. Nothing here sets a price or a plan: which plan
a new account gets is the product's decision, not the Prospector's.
"""
from __future__ import annotations

import hashlib
import json
import re
import secrets
from typing import Any, Iterable, Optional

INVITE_DAYS = 60
SHARE_DAYS = 30
# Stages a new account moves a prospect out of. A later stage (customer) or
# a closed one is left as the owner set it.
BEFORE_TRIAL = ("new", "researched", "contacted", "replied", "demo")

# A demo is a 60-day draft, except once the business bought: a prospect linked
# to an account (user_id) or at stage "customer" keeps its demos, because the
# demo may be the only copy of the website that was sold. So does a prospect
# with a site in the customer-sites registry (migration 103), whatever its
# stage: the site may have been built from that demo. The nightly purge, the
# admin view, the drawer list, the list and map flags and the share link all
# use these.
# A customer that objected keeps 'customer' in objection_kept_stage
# (migration 105): the block sets its stage to do_not_contact. Read through
# to_jsonb so the clause works before that migration too.
_KEPT_BY_ACCOUNT = (
    "exists (select 1 from prospects kp where kp.id = {demo}.prospect_id "
    "and (kp.user_id is not null or kp.status = 'customer' "
    "or to_jsonb(kp) ->> 'objection_kept_stage' = 'customer'))")
_KEPT_BY_SITE = "exists (select 1 from customer_sites ks where ks.prospect_id = {demo}.prospect_id)"

# Whether migration 103 is applied. Until it is, the registry clause is left
# out, so code deployed before the migration keeps working (sites_ready).
_sites = False


async def sites_ready(pg) -> bool:
    """Checks once per process until the table exists, then stays true.
    For read paths only: an error answers False. The nightly purge, which
    deletes, asks the database itself (cron_jobs._prospect_purge)."""
    global _sites
    if not _sites:
        try:
            _sites = bool(await pg.fetchval("select to_regclass('customer_sites') is not null"))
        except Exception:  # noqa: BLE001 — no database: the caller's own query answers
            return False
    return _sites


def demo_kept_sql(demo: str, sites: Optional[bool] = None) -> str:
    """SQL: the demo aliased `demo` is exempt from the 60-day limit. `sites`
    says whether the registry exists; left out, the cached `sites_ready`
    answer is used."""
    with_sites = _sites if sites is None else sites
    parts = [_KEPT_BY_ACCOUNT] + ([_KEPT_BY_SITE] if with_sites else [])
    return "(" + " or ".join(parts).format(demo=demo) + ")"


def demo_live_sql(demo: str) -> str:
    """SQL: a demo that can still be opened and shared: inside its 60 days,
    or kept. The list, the map, the drawer and the share link all use it."""
    return f"({demo}.delete_after >= current_date or {demo_kept_sql(demo)})"


def demo_kept_reason(p: dict) -> Optional[str]:
    """Why a prospect's demos are exempt from the 60-day limit: "account"
    (linked to an account), "customer" (stage, or the stage it had when an
    objection was kept for the owner), "site" (a site in the
    registry; `has_site` is set by prospector_routes._load), or None."""
    if p.get("user_id"):
        return "account"
    if p.get("status") == "customer" or p.get("objection_kept_stage") == "customer":
        return "customer"
    if p.get("has_site"):
        return "site"
    return None


def demo_kept(p: dict) -> bool:
    """Whether a prospect's demos are exempt from the 60-day limit."""
    return demo_kept_reason(p) is not None


def new_token() -> str:
    return secrets.token_urlsafe(24)


def token_hash(token: str) -> str:
    return hashlib.sha256((token or "").encode("utf-8")).hexdigest()


async def link(con, pid: str, user_id: str, note: str, by: Optional[str] = None, *,
               customer: bool = False) -> None:
    """Link the account, move an early stage to trial, log it. In `con`'s
    transaction. An objector stays blocked (the database keeps its stage).

    `customer`: the business opened its account through the invite (the
    handover below), so the stage becomes customer, whatever it was, except
    for an objector."""
    if customer:
        stage, moved = "case when status = 'do_not_contact' then status else 'customer' end", []
    else:
        stage, moved = "case when status = any($3::text[]) then 'trial' else status end", [list(BEFORE_TRIAL)]
    await con.execute(
        "update prospects set user_id = $2::uuid, linked_at = now(), invite_hash = null, "
        "invite_expires_at = null, last_activity_at = now(), "
        f"status = {stage} where id = $1::uuid", pid, user_id, *moved)
    await con.execute(
        "insert into prospect_activities (prospect_id, kind, outcome, body, created_by) "
        "values ($1::uuid, 'status', 'account_linked', $2, $3::uuid)", pid, note[:5000], by)
    # Its sites in the registry (migration 103) now belong to that account,
    # so the account's own erasure finds them.
    from repositories import customer_sites
    await customer_sites.link_business(con, pid, user_id)


async def invite_target(pg, token: str) -> Optional[dict]:
    """The prospect a still-valid invite token belongs to, if it may be used."""
    if not token or len(token) > 100:
        return None
    return await pg.fetchrow(
        "select id::text as id, name, email::text as email, category_key, user_id::text as user_id, "
        "do_not_contact from prospects where invite_hash = $1 and invite_expires_at > now()",
        token_hash(token))


async def claim_invite(pg, token: str, user_id: str, email: str) -> bool:
    """Called right after sign-up with an invite token. Never raises for a
    bad token: the account exists either way."""
    p = await invite_target(pg, token)
    if not p or p["user_id"] or p["do_not_contact"]:
        return False
    async with pg.transaction() as con:
        # Claimed again under the row lock: a second sign-up racing with the
        # same token finds it spent.
        pid = await con.fetchval(
            "select id::text from prospects where id = $1::uuid and invite_hash = $2 "
            "and invite_expires_at > now() and user_id is null "
            "and not coalesce(do_not_contact, false) for update", p["id"], token_hash(token))
        if not pid:
            return False
        await handover(con, pid, user_id, email)
    return True


# ── The handover: from prospect to customer (migration 102) ────────────
# When a business signs up with a valid invite, its account is linked to the
# prospect (stage customer), the prospect's campaign rows end as customer,
# and what the prospect record knows is offered as a pre-fill for the
# onboarding. Only plain business data is offered (PREFILL_FIELDS): never a
# tax number, a VAT ID, a legal form or a bank account. The trade taken from
# the prospect is not switched on: it waits for the admin in the existing
# trade-approval flow (trade_change_requests, source 'invite').

PREFILL_FIELDS = ("company_name", "address", "postal_code", "city", "country", "phone", "website")

# Prospector search categories that name a catalogue trade under another
# word. Everything else is taken only when it is a catalogue trade itself;
# a category without a calculator (Werbetechnik, Schlüsseldienst …) offers no
# trade, and the business picks its own.
CATEGORY_TRADE_ALIAS = {"hausmeister": "montage", "pv": "solar"}


def prospect_trades(category_key: Optional[str]) -> list[str]:
    """The catalogue trade a prospect's category stands for, if any."""
    from services import estimator
    t = CATEGORY_TRADE_ALIAS.get(category_key or "", category_key or "")
    return [t] if t in estimator.OFFERED_TRADES else []


def _txt(v: Any, n: int) -> Optional[str]:
    s = re.sub(r"\s+", " ", str(v or "")).strip()
    return s[:n] or None


def prefill_of(p: dict) -> dict:
    """What the prospect record offers the onboarding. Empty fields are left
    out, so the form never shows a blank as if it came from the invite."""
    street = p.get("street") or (str(p.get("address") or "").split(",")[0] or None)
    out = {
        "company_name": _txt(p.get("name"), 200),
        "address": _txt(street, 200),
        "postal_code": _txt(p.get("postal_code"), 10),
        "city": _txt(p.get("city"), 120),
        "country": p.get("country") if p.get("country") in ("AT", "DE") else None,
        "phone": _txt(p.get("phone"), 60),
        "website": _txt(p.get("website"), 500),
    }
    return {k: v for k, v in out.items() if v}


def _norm(v: Any) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip().casefold()


def prefill_result(prefill: dict, submitted: dict, confirmed: Optional[Iterable[str]] = None) -> dict:
    """What the business did with each pre-filled field at onboarding:
    accepted (kept as offered and confirmed field by field), unconfirmed
    (sent back unchanged without its confirmation: an API client or an older
    app), edited, or cleared. `changed_to` keeps the new value of an edited
    field for the admin view."""
    ok = set(confirmed or ())
    out: dict = {}
    changed: dict = {}
    for k in PREFILL_FIELDS:
        if not prefill.get(k):
            continue
        got = _norm(submitted.get(k))
        if not got:
            out[k] = "cleared"
        elif got == _norm(prefill[k]):
            out[k] = "accepted" if k in ok else "unconfirmed"
        else:
            out[k] = "edited"
            changed[k] = _txt(submitted.get(k), 500)
    if changed:
        out["changed_to"] = changed
    return out


def split_trades(chosen: Iterable[str], from_invite: Iterable[str]) -> tuple[list[str], list[str]]:
    """The catalogue trades the business chose at onboarding, split into its
    own choice (switched on as usual) and the ones taken from the prospect
    (waiting for the admin's confirmation)."""
    taken = set(from_invite or ())
    chosen = list(dict.fromkeys(chosen or ()))
    return [t for t in chosen if t not in taken], [t for t in chosen if t in taken]


async def chosen_demo(con, pid: str) -> Optional[str]:
    """The demo the business was shown: its newest website demo, one still
    inside its 60 days first."""
    return await con.fetchval(
        "select id::text from prospect_demos where prospect_id = $1::uuid and kind = 'site' "
        "order by (delete_after >= current_date) desc, created_at desc limit 1", pid)


_ready = False


async def ready(con) -> bool:
    """Whether migration 102 is applied. Before it, an invite still links
    the account as it did (stage trial), without the pre-fill."""
    global _ready
    if not _ready:
        _ready = bool(await con.fetchval(
            "select to_regclass('account_handovers') is not null"))
    return _ready


async def handover(con, pid: str, user_id: str, email: str) -> None:
    """In `con`'s transaction, the prospect's row already locked: link the
    new account (stage customer), end its campaign rows as customer, and keep
    the pre-fill, the campaign, the invite date and the demo for the
    onboarding, the admin view and the website handover."""
    if not await ready(con):
        await link(con, pid, user_id, f"Account opened through the invite link: {email}")
        return
    p = await con.fetchrow(
        "select p.id::text as id, p.ref_code, p.name, p.street, p.address, p.postal_code, p.city, "
        "p.country, p.phone, p.website, p.category_key, p.invite_created_at, "
        "p.invite_campaign_id::text as campaign_id, c.code as campaign_code, c.name as campaign_name "
        "from prospects p left join campaigns c on c.id = p.invite_campaign_id where p.id = $1::uuid", pid)
    demo = await chosen_demo(con, pid)
    via = f" (campaign {p['campaign_code']})" if p["campaign_code"] else ""
    await link(con, pid, user_id, f"Account opened through the invite link{via}: {email}", customer=True)
    await con.execute(
        "insert into account_handovers (user_id, prospect_id, prospect_ref, campaign_id, campaign_code, "
        "campaign_name, invite_created_at, demo_id, prefill, trades) "
        "values ($1::uuid, $2::uuid, $3, $4::uuid, $5, $6, $7, $8::uuid, $9::jsonb, $10) "
        "on conflict (user_id) do nothing",
        user_id, pid, p["ref_code"], p["campaign_id"], p["campaign_code"], p["campaign_name"],
        p["invite_created_at"], demo, json.dumps(prefill_of(p)), prospect_trades(p["category_key"]))
    # The business is a customer now: no campaign writes to it again. Only
    # the campaign the invite came from counts it as answered and won; every
    # other campaign it is in just ends for it ('ended', reason customer), so
    # a draft or a campaign that never reached it shows no contact, answer
    # or customer it did not produce (cmp.funnel).
    rows = await con.fetch(
        "update campaign_recipients set "
        "state = case when campaign_id = $2::uuid then 'customer' else 'ended' end, "
        "ended_reason = 'customer', "
        "replied_at = case when campaign_id = $2::uuid then coalesce(replied_at, now()) else replied_at end, "
        "updated_at = now() "
        "where prospect_id = $1::uuid and state not in ('customer', 'removed') "
        "and (campaign_id = $2::uuid or state <> 'ended') "
        "returning id::text as id, campaign_id::text as campaign_id, state", pid, p["campaign_id"])
    for r in rows:
        won = r["state"] == "customer"
        await con.execute(
            "insert into campaign_events (campaign_id, recipient_id, kind, outcome, body) "
            "values ($1::uuid, $2::uuid, $3, $4, $5)",
            r["campaign_id"], r["id"], "customer" if won else "state",
            "account_opened" if won else "account_opened_elsewhere",
            f"{p['name']}: Konto über die Einladung eröffnet" if won else
            f"{p['name']}: Konto eröffnet (Einladung aus einer anderen Kampagne oder dem Prospector) – "
            "endet hier ohne Zählung als Kunde")


async def handover_for(db, user_id: str) -> Optional[dict]:
    row = await db.fetchrow(
        "select h.*, h.id::text as id, h.user_id::text as user_id, h.prospect_id::text as prospect_id, "
        "h.campaign_id::text as campaign_id, h.demo_id::text as demo_id "
        "from account_handovers h where h.user_id = $1::uuid", user_id)
    if not row:
        return None
    row = dict(row)
    for k in ("prefill", "result"):
        if isinstance(row.get(k), str):
            row[k] = json.loads(row[k])
    row["trades"] = list(row.get("trades") or [])
    return row


# ── The trade taken from the prospect waits for the admin ──────────────
# Wherever a business first names its trades (the onboarding, or the first
# choice in Settings while none is stored), the ones its invite took from
# the prospect go into a trade_change_requests row with source 'invite',
# decided in the existing approval flow. The admins are told at once.

INVITE_TRADE_NOTE = "Gewerk aus Ihrer Einladung – wird von uns bestätigt."


async def invite_trades(con, user_id: str) -> Optional[list[str]]:
    """The catalogue trades this account's invite took from the prospect;
    None for an account not opened through an invite."""
    if not await ready(con):
        return None
    row = await con.fetchrow("select trades from account_handovers where user_id = $1::uuid", user_id)
    return list(row["trades"] or []) if row else None


async def request_invite_trades(con, pro_id, own: list[str], pending: list[str],
                                licence_ref: Optional[str] = None) -> bool:
    """In `con`'s transaction: the request for the trades taken from the
    prospect. False when one is already open (nothing changes then)."""
    from services import trades as trade_svc
    done = await con.fetchval(
        "insert into trade_change_requests (pro_id, current_trades, requested_trades, licence_ref, "
        "note, source) values ($1, $2, $3, $4, $5, 'invite') on conflict do nothing returning 1",
        pro_id, own, trade_svc.clean([*own, *pending]), licence_ref, INVITE_TRADE_NOTE)
    return bool(done)


async def notify_invite_trade(db, user_id: str, pending: list[str]) -> None:
    """Tell every admin, in the bell and by mail when a mailer is set up, that
    an invited business waits for its trade: until it is confirmed, the
    business has no catalogue and no calculator for it. Best effort, after
    the request is stored."""
    import logging
    from auth import ADMIN_EMAILS
    from services import mailer
    from services import trades as trade_svc
    log = logging.getLogger(__name__)
    try:
        who = await db.fetchrow(
            "select coalesce(nullif(p.business_name, ''), u.name, u.email::text) as name "
            "from users u left join pro_profiles p on p.user_id = u.id where u.id = $1::uuid", user_id)
        admins = await db.fetch(
            "select u.id, u.email::text as email, u.name from users u "
            "where u.deleted_at is null and (u.role = 'admin' or (u.is_email_verified "
            "and lower(u.email::text) = any($1::text[])))", sorted(ADMIN_EMAILS))
    except Exception:  # noqa: BLE001
        log.exception("invite trade: admin lookup failed")
        return
    business = (who and who["name"]) or "Ein Betrieb"
    names = ", ".join(trade_svc.LABELS.get(t, t) for t in pending)
    title = f"Gewerk bestätigen: {business} (Einladung)"[:200]
    body = (f"{business} hat sich über eine Einladung registriert und wartet auf die Bestätigung des "
            f"Gewerks {names}. Bis dahin hat der Betrieb dafür keinen Katalog und keine Kalkulation.")[:1000]
    for a in admins:
        if str(a["id"]) == str(user_id):
            continue
        try:
            await db.execute(
                "insert into notifications (user_id, kind, title, body, link_to) "
                "values ($1, 'trade_request', $2, $3, '/admin?tab=trades')", a["id"], title, body)
        except Exception:  # noqa: BLE001
            log.exception("invite trade: notification failed")
        if mailer.configured():
            try:
                await mailer.send(to=a["email"], subject=title, text=f"{mailer.greeting(a['name'])}\n\n{body}\n")
            except Exception:  # noqa: BLE001
                log.exception("invite trade: mail failed")
