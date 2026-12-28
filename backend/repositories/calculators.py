"""Anfragen-Rechner storage (migration 093): one website calculator per
business, and the hit rows behind its rate limit.

Every accessor is scoped: by `pro_id` for the settings page, by the public
key for the widget. A public key resolves to exactly one calculator and so
to exactly one business; nothing here takes a business id from a visitor.
"""
from __future__ import annotations

import secrets
from typing import Any, Optional

from db import pg

COLUMNS = ("id, pro_id, public_key, enabled, allowed_origins, job_keys, headline, "
           "privacy_url, accent, created_at, updated_at")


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


async def by_key(public_key: str) -> Optional[dict]:
    return await pg.fetchrow(
        f"select {COLUMNS} from website_calculators where public_key = $1", public_key)


async def update(pro_id: str, data: dict[str, Any]) -> dict:
    if not data:
        return await for_pro(pro_id)
    await for_pro(pro_id)
    sql, args = pg.build_update("website_calculators", data, "pro_id = $1", [pro_id],
                                returning=COLUMNS)
    return await pg.fetchrow(sql, *args)


async def rotate(pro_id: str) -> dict:
    await for_pro(pro_id)
    return await pg.fetchrow(
        f"update website_calculators set public_key = $2 where pro_id = $1 returning {COLUMNS}",
        pro_id, new_key())


# ── Rate limit ─────────────────────────────────────────────────────────
async def hits_since(calculator_id: str, kind: str, seconds: int,
                     ip_hash: Optional[str] = None) -> tuple[int, Optional[float]]:
    """(count, seconds until the oldest counted hit leaves the window)."""
    row = await pg.fetchrow(
        "select count(*) as n, "
        "       extract(epoch from (min(created_at) + make_interval(secs => $3) - now())) as wait "
        "  from calculator_hits "
        " where calculator_id = $1 and kind = $2 "
        "   and created_at > now() - make_interval(secs => $3) "
        "   and ($4::text is null or ip_hash = $4)",
        calculator_id, kind, float(seconds), ip_hash)
    wait = row["wait"]
    return int(row["n"]), (float(wait) if wait is not None else None)


async def record_hit(calculator_id: str, kind: str, ip_hash: str) -> None:
    await pg.execute(
        "insert into calculator_hits (calculator_id, kind, ip_hash) values ($1, $2, $3)",
        calculator_id, kind, ip_hash)


async def purge_hits(days: int = 2) -> int:
    """Rate-limit rows older than `days` (daily /api/me/purge-due)."""
    return await pg.fetchval(
        "with d as (delete from calculator_hits "
        "where created_at < now() - make_interval(days => $1) returning 1) "
        "select count(*) from d", days)
