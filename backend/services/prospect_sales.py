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
# demo may be the only copy of the website that was sold. The nightly purge,
# the admin view, the drawer list, the list and map flags and the share
# link all use these.
DEMO_KEPT_SQL = (
    "exists (select 1 from prospects kp where kp.id = {demo}.prospect_id "
    "and (kp.user_id is not null or kp.status = 'customer'))")


# A demo that can still be opened and shared: inside its 60 days, or kept.
# The list, the map, the drawer and the share link all use it.
DEMO_LIVE_SQL = "({demo}.delete_after >= current_date or " + DEMO_KEPT_SQL + ")"


def demo_kept(p: dict) -> bool:
    """Whether a prospect's demos are exempt from the 60-day limit."""
    return bool(p.get("user_id")) or p.get("status") == "customer"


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


def prefill_result(prefill: dict, submitted: dict) -> dict:
    """What the business did with each pre-filled field at onboarding:
    accepted (kept as offered), edited, or cleared."""
    out = {}
    for k in PREFILL_FIELDS:
        if not prefill.get(k):
            continue
        got = _norm(submitted.get(k))
        out[k] = "cleared" if not got else "accepted" if got == _norm(prefill[k]) else "edited"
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
    # The business is a customer now: no campaign writes to it again.
    rows = await con.fetch(
        "update campaign_recipients set state = 'customer', ended_reason = 'customer', "
        "replied_at = coalesce(replied_at, now()), updated_at = now() "
        "where prospect_id = $1::uuid and state not in ('customer', 'removed') "
        "returning id::text as id, campaign_id::text as campaign_id", pid)
    for r in rows:
        await con.execute(
            "insert into campaign_events (campaign_id, recipient_id, kind, outcome, body) "
            "values ($1::uuid, $2::uuid, 'customer', 'account_opened', $3)",
            r["campaign_id"], r["id"], f"{p['name']}: Konto über die Einladung eröffnet")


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
