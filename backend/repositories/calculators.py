"""Anfragen-Rechner storage (migrations 093, 095): one website calculator per
business, and the hit rows behind its rate limit. `mode` (095) says what the
widget shows: the calculator, a plain contact form, or both.

Every accessor is scoped: by `pro_id` for the settings page, by the public
key for the widget. A public key resolves to exactly one calculator and so
to exactly one business; nothing here takes a business id from a visitor.
"""
from __future__ import annotations

import secrets
from typing import Any, Optional

from db import pg
from services import widget_cache

# `mode` comes from migration 095: apply it before deploying this code.
COLUMNS = ("id, pro_id, public_key, enabled, allowed_origins, job_keys, headline, "
           "privacy_url, accent, contact_email, contact_phone, contact_saved_at, "
           "mode, created_at, updated_at")


def new_key() -> str:
    """24 url-safe characters (18 random bytes)."""
    return secrets.token_urlsafe(18)


async def for_pro(pro_id: str) -> dict:
    """The business's calculator, created (switched off) on first read."""
    row = await pg.fetchrow(f"select {COLUMNS} from website_calculators where pro_id = $1", pro_id)
    if row:
        return row
    # `on conflict do nothing`: two first reads at once both try to insert.
    await pg.execute(
        "insert into website_calculators (pro_id, public_key) values ($1, $2) "
        "on conflict (pro_id) do nothing", pro_id, new_key())
    return await pg.fetchrow(f"select {COLUMNS} from website_calculators where pro_id = $1", pro_id)


async def for_pro_locked(pro_id: str) -> Optional[dict]:
    """The business's calculator row, locked (`for update`) until the
    enclosing transaction ends. Only inside pg.bound_transaction()."""
    return await pg.fetchrow(
        f"select {COLUMNS} from website_calculators where pro_id = $1 for update", pro_id)


async def by_key(public_key: str) -> Optional[dict]:
    return await pg.fetchrow(
        f"select {COLUMNS} from website_calculators where public_key = $1", public_key)


async def update(pro_id: str, data: dict[str, Any]) -> dict:
    if not data:
        return await for_pro(pro_id)
    await for_pro(pro_id)
    sql, args = pg.build_update("website_calculators", data, "pro_id = $1", [pro_id],
                                returning=COLUMNS)
    row = await pg.fetchrow(sql, *args)
    # Inside a transaction the caller clears it again after commit.
    widget_cache.invalidate_pro(pro_id)
    return row


async def rotate(pro_id: str) -> dict:
    await for_pro(pro_id)
    row = await pg.fetchrow(
        f"update website_calculators set public_key = $2 where pro_id = $1 returning {COLUMNS}",
        pro_id, new_key())
    widget_cache.invalidate_pro(pro_id)  # the old key's entry too
    return row


# ── Rate limit ─────────────────────────────────────────────────────────
# A limit is (max hits, window in seconds, per address?). The per-address
# ones are counted for the calculator + kind + address hash, the others for
# the calculator + kind across all addresses.
Limit = tuple[int, int, bool]


class RateLimited(Exception):
    """Over a limit. `wait`: seconds until the oldest counted hit leaves the
    window."""

    def __init__(self, wait: float):
        super().__init__("rate limited")
        self.wait = wait


_COUNT_SQL = (
    "select count(*) as n, "
    "       extract(epoch from (min(created_at) + make_interval(secs => $3) - now())) as wait "
    "  from calculator_hits "
    " where calculator_id = $1 and kind = $2 "
    "   and created_at > now() - make_interval(secs => $3) "
    "   and ($4::text is null or ip_hash = $4)")


async def hits_since(calculator_id: str, kind: str, seconds: int,
                     ip_hash: Optional[str] = None, con=None) -> tuple[int, Optional[float]]:
    """(count, seconds until the oldest counted hit leaves the window).
    Without `con` a plain read: a cheap early refusal, not the limit itself
    (that is take_hit)."""
    args = (calculator_id, kind, float(seconds), ip_hash)
    row = await (con.fetchrow(_COUNT_SQL, *args) if con is not None else pg.fetchrow(_COUNT_SQL, *args))
    wait = row["wait"]
    return int(row["n"]), (float(wait) if wait is not None else None)


def lock_key(calculator_id: str, kind: str, ip_hash: str) -> str:
    return f"rechner-hit:{calculator_id}:{kind}:{ip_hash}"


async def _take(con, calculator_id: str, kind: str, ip_hash: str, limits: list[Limit]) -> None:
    # Held to the end of the transaction: the next request from the same
    # address on the same calculator counts only after this one committed
    # (or rolled back), so N parallel requests cannot all pass the count.
    await con.execute("select pg_advisory_xact_lock(hashtextextended($1, 0))",
                      lock_key(calculator_id, kind, ip_hash))
    for limit, window, per_address in limits:
        n, wait = await hits_since(calculator_id, kind, window,
                                   ip_hash if per_address else None, con=con)
        if n >= limit:
            raise RateLimited(wait if wait and wait > 0 else float(window))
    await con.execute(
        "insert into calculator_hits (calculator_id, kind, ip_hash) values ($1, $2, $3)",
        calculator_id, kind, ip_hash)


async def take_hit(calculator_id: str, kind: str, ip_hash: str, limits: list[Limit],
                   con=None) -> None:
    """Check every limit and record the hit, atomically. Raises RateLimited
    (and records nothing) when a limit is reached.

    With `con` it runs inside the caller's transaction, so the hit commits
    or rolls back with what it stands for (an enquiry: its lead); without,
    in a transaction of its own."""
    if con is not None:
        await _take(con, calculator_id, kind, ip_hash, limits)
        return
    async with pg.transaction() as c:
        await _take(c, calculator_id, kind, ip_hash, limits)


async def purge_hits(days: int = 2) -> int:
    """Rate-limit rows older than `days` (the nightly calculator_hits job,
    services/cron_jobs, /api/cron/calculator_hits)."""
    return await pg.fetchval(
        "with d as (delete from calculator_hits "
        "where created_at < now() - make_interval(days => $1) returning 1) "
        "select count(*) from d", days)
