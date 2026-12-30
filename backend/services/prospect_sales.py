"""From prospect to account: invite links and the prospect ↔ user link.

The pipeline ended in labels. Now a prospect can carry the ServiceMarket
account it became (prospects.user_id, migration 073), either because the
business signed up through its invite link or because the owner linked an
existing account by e-mail. Nothing here sets a price or a plan: which plan
a new account gets is the product's decision, not the Prospector's.
"""
from __future__ import annotations

import hashlib
import secrets
from typing import Optional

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
_KEPT_BY_ACCOUNT = (
    "exists (select 1 from prospects kp where kp.id = {demo}.prospect_id "
    "and (kp.user_id is not null or kp.status = 'customer'))")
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
    (linked to an account), "customer" (stage), "site" (a site in the
    registry; `has_site` is set by prospector_routes._load), or None."""
    if p.get("user_id"):
        return "account"
    if p.get("status") == "customer":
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


async def link(con, pid: str, user_id: str, note: str, by: Optional[str] = None) -> None:
    """Link the account, move an early stage to trial, log it. In `con`'s
    transaction. An objector stays blocked (the database keeps its stage)."""
    await con.execute(
        "update prospects set user_id = $2::uuid, linked_at = now(), invite_hash = null, "
        "invite_expires_at = null, last_activity_at = now(), "
        "status = case when status = any($3::text[]) then 'trial' else status end "
        "where id = $1::uuid", pid, user_id, list(BEFORE_TRIAL))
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
        await link(con, p["id"], user_id, f"Account opened through the invite link: {email}")
    return True
