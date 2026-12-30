"""Websites registry (migration 103): which sites belong to a business, and
what an erasure leaves of them.

Used by the account erasure (repositories/privacy), the Prospector's
erasure of a business (routes/prospector_routes.erase_in, also reached by a
campaign letter's objection link) and the prospect <-> account link
(services/prospect_sales). Every function takes a connection in the
caller's transaction and does nothing until migration 103 is applied.

A site belongs to a business when it names the business's profile
(customer_sites.pro_id), or when it names a Prospector business that is
linked to the business's account (prospects.user_id) and no other business.
The second case is the normal sales path: a site is registered for a
Prospector business before it has an account, and the account comes later.
"""
from __future__ import annotations

from typing import Optional


async def ready(con) -> bool:
    return bool(await con.fetchval("select to_regclass('customer_sites') is not null"))


async def site_ids_of_business(con, pro_id: Optional[str], user_id: Optional[str]) -> list[str]:
    """The sites of an account: by its profile, or by a Prospector business
    linked to it (unless the site names another business)."""
    if not await ready(con):
        return []
    rows = await con.fetch(
        "select s.id::text as id from customer_sites s "
        "where ($1::uuid is not null and s.pro_id = $1::uuid) "
        "   or ($2::uuid is not null and (s.pro_id is null or s.pro_id = $1::uuid) "
        "       and s.prospect_id in (select pr.id from prospects pr where pr.user_id = $2::uuid))",
        str(pro_id) if pro_id else None, str(user_id) if user_id else None)
    return [r["id"] for r in rows]


async def site_ids_of_prospects(con, prospect_ids: list[str]) -> list[str]:
    """The sites registered for these Prospector businesses only: a site that
    also names a business account belongs to that account, and the account's
    own erasure decides about it."""
    if not prospect_ids or not await ready(con):
        return []
    rows = await con.fetch(
        "select id::text as id from customer_sites "
        "where prospect_id = any($1::uuid[]) and pro_id is null", list(prospect_ids))
    return [r["id"] for r in rows]


async def erase_sites(con, site_ids: list[str]) -> dict:
    """What an erasure leaves of these sites.

    What was never billed goes: the log entries of months not marked
    "abgerechnet", and every site without a billed month (its log and DNS
    history with it). A billed month is the record behind an invoice the
    owner issued, so its entries stay with date, minutes, what was changed
    and the approval (kept like an invoice, disclosed in the deletion
    preview); who asked for it goes. A kept site keeps its domain, host and
    dates, is set to "beendet", and loses its notes, DNS records (current
    and earlier), version note and links to the Prospector."""
    out = {"sites_deleted": 0, "sites_kept": 0, "entries_deleted": 0}
    if not site_ids or not await ready(con):
        return out
    ids = list(site_ids)
    out["entries_deleted"] = int(await con.fetchval(
        """with d as (delete from customer_site_entries e
                       where e.site_id = any($1::uuid[])
                         and not exists (select 1 from customer_site_months m
                                          where m.site_id = e.site_id
                                            and m.month = date_trunc('month', e.work_date)::date)
                      returning 1) select count(*) from d""", ids))
    await con.execute(
        "update customer_site_entries set requested_by = null "
        "where site_id = any($1::uuid[]) and requested_by is not null", ids)
    if await con.fetchval("select to_regclass('customer_site_dns_history') is not null"):
        await con.execute("delete from customer_site_dns_history where site_id = any($1::uuid[])", ids)
    out["sites_deleted"] = int(await con.fetchval(
        "with d as (delete from customer_sites s where s.id = any($1::uuid[]) and not exists "
        "(select 1 from customer_site_months m where m.site_id = s.id) returning 1) "
        "select count(*) from d", ids))
    out["sites_kept"] = int(await con.fetchval(
        "with u as (update customer_sites set notes = null, dns_snapshot = null, dns_snapshot_at = null, "
        "published_version = null, prospect_id = null, source_demo_id = null, status = 'beendet', "
        "ended_on = coalesce(ended_on, current_date) where id = any($1::uuid[]) returning 1) "
        "select count(*) from u", ids))
    return out


async def link_business(con, prospect_id: str, user_id: str) -> int:
    """A Prospector business got its account: its sites without a business
    now name the account's profile (when the profile exists yet; the
    onboarding calls `adopt_for_user` once it does)."""
    if not await ready(con):
        return 0
    return int(await con.fetchval(
        "with u as (update customer_sites s set pro_id = pp.id from pro_profiles pp "
        "where pp.user_id = $2::uuid and s.prospect_id = $1::uuid and s.pro_id is null returning 1) "
        "select count(*) from u", prospect_id, user_id))


async def adopt_for_user(con, user_id: str) -> int:
    """The sites of every Prospector business linked to this account, and
    without a business yet, name the account's profile."""
    if not await ready(con):
        return 0
    return int(await con.fetchval(
        "with u as (update customer_sites s set pro_id = pp.id from prospects pr, pro_profiles pp "
        "where pr.user_id = $1::uuid and pp.user_id = $1::uuid and s.prospect_id = pr.id "
        "and s.pro_id is null returning 1) select count(*) from u", user_id))


async def unlink_business(con, prospect_id: str, user_id: str) -> int:
    """The account link of a Prospector business was removed (a wrong link):
    its sites stop naming that account's profile, unless a month of the site
    was already billed (that invoice went to the account, and the record
    behind it stays with it)."""
    if not await ready(con):
        return 0
    return int(await con.fetchval(
        "with u as (update customer_sites s set pro_id = null from pro_profiles pp "
        "where pp.user_id = $2::uuid and s.pro_id = pp.id and s.prospect_id = $1::uuid "
        "and not exists (select 1 from customer_site_months m where m.site_id = s.id) returning 1) "
        "select count(*) from u", prospect_id, user_id))
