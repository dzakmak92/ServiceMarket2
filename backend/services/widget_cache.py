"""Short in-process cache for the website widget's read-only answers
(GET /api/site-open/{key}/config and /jobs/{job_key}), W3 performance.

Every page view of a business's website asks /config, and each answer took
two database reads (the calculator row by public key, then the business's
profile). This keeps both, per public key, for a short time in the process
that answered:

  * an enabled calculator for TTL_LIVE seconds;
  * an unknown key or a switched-off calculator only for TTL_SHORT seconds,
    so a key someone just switched on, or a scan of made-up keys, costs at
    most one read per few seconds and is never remembered for long.

**What is never served from here.** The enquiry, estimate and contact POSTs
read the calculator fresh, so a switched-off or rotated key takes no
enquiry from the moment it is saved. The app's own live preview (the
settings page, origin FRONTEND_URL) reads fresh too, so the owner sees a
saved change at once. Origin checks are always made per request against
the calculator row; nothing about the origin is cached.

**Invalidation.** Saving the calculator (repositories/calculators.update,
rotate), the profile fields the widget shows (name, city, country, hourly
rate, trades) and an account's erasure call `invalidate_pro`. That clears
this process only: on a serverless platform other instances keep their copy
until it expires. A read that was under way when an invalidation came is
not stored (a generation counter, see `lookup`), so a save is never
followed by the old row being cached again here.

**How stale an answer can be.** Up to TTL_LIVE seconds in another
instance's memory. The HTTP side (Cache-Control / ETag in site_open_routes)
then allows browsers, and the CDN where the URL names the origin, another
TTL_LIVE seconds, but the answer carries an `Age` header with the seconds
it already spent here, and a cache that honours `Age` (browsers do) counts
those against its max-age. So a change reaches every visitor within about
TTL_LIVE seconds where caches honour `Age`, and within 2 x TTL_LIVE seconds
(two minutes) at the very worst. An answer that says the calculator is not
available (`available: false`) is kept only TTL_SHORT seconds here and is
revalidated on every use over HTTP, so switching it on shows quickly.

Entries are read-only: callers get copies.
"""
from __future__ import annotations

import time
from typing import Optional

from db import pg

TTL_LIVE = 60.0
TTL_SHORT = 5.0
MAX_ENTRIES = 2000

PROFILE_SQL = (
    "select p.business_name, p.business_city, p.invoice_country, p.hourly_rate, "
    "       p.enabled_trades, u.name "
    "  from pro_profiles p join users u on u.id = p.user_id "
    " where p.id = $1")

# public key -> (expires at, calculator row or None, profile or None, stored at)
_entries: dict[str, tuple[float, Optional[dict], Optional[dict], float]] = {}
_stats = {"hits": 0, "misses": 0}
_clock = time.monotonic
# Bumped by every invalidation. A lookup that started before one stores
# nothing: its reads may predate the save that caused it.
_generation = 0


def _now() -> float:
    return _clock()


def _bump() -> None:
    global _generation
    _generation += 1


async def load_profile(pro_id: str) -> dict:
    return await pg.fetchrow(PROFILE_SQL, pro_id) or {}


async def lookup(public_key: str) -> tuple[Optional[dict], Optional[dict]]:
    """(calculator row, profile) for a public key, from the cache when it
    is fresh, else from the database. (None, None) for an unknown key."""
    from repositories import calculators as repo  # import here: repo imports us

    hit = _entries.get(public_key)
    if hit and hit[0] > _now():
        _stats["hits"] += 1
        return (dict(hit[1]) if hit[1] else None), (dict(hit[2]) if hit[2] is not None else None)
    _stats["misses"] += 1
    started = _generation
    calc = await repo.by_key(public_key)
    profile = await load_profile(str(calc["pro_id"])) if calc else None
    if _generation == started:
        ttl = TTL_LIVE if calc and calc.get("enabled") else TTL_SHORT
        if len(_entries) >= MAX_ENTRIES:
            _evict()
        now = _now()
        _entries[public_key] = (now + ttl, calc, profile, now)
    return (dict(calc) if calc else None), (dict(profile) if profile is not None else None)


def age(public_key: str) -> float:
    """Seconds the fresh entry for this key has been held (0 without one):
    sent as the `Age` header, so HTTP caches count it against max-age."""
    hit = _entries.get(public_key)
    now = _now()
    if not hit or hit[0] <= now:
        return 0.0
    return max(0.0, now - hit[3])


def shorten(public_key: str, ttl: float = TTL_SHORT) -> None:
    """Keep this key's entry at most `ttl` seconds more: for an answer that
    says the calculator is not available, which an admin's approval or the
    business's next job can change at any moment."""
    hit = _entries.get(public_key)
    if hit:
        _entries[public_key] = (min(hit[0], _now() + ttl), *hit[1:])


def _evict() -> None:
    """Drop expired entries; if none were, the oldest-expiring half."""
    now = _now()
    for k in [k for k, v in _entries.items() if v[0] <= now]:
        _entries.pop(k, None)
    if len(_entries) >= MAX_ENTRIES:
        for k, _ in sorted(_entries.items(), key=lambda kv: kv[1][0])[: MAX_ENTRIES // 2]:
            _entries.pop(k, None)


def invalidate_key(public_key: Optional[str]) -> None:
    _bump()
    if public_key:
        _entries.pop(public_key, None)


def invalidate_pro(pro_id) -> None:
    """Forget every entry of one business (its current key, and an old key
    it just rotated away from)."""
    _bump()
    pid = str(pro_id)
    for k in [k for k, v in _entries.items() if v[1] and str(v[1].get("pro_id")) == pid]:
        _entries.pop(k, None)


def clear() -> None:
    _bump()
    _entries.clear()
    _stats["hits"] = _stats["misses"] = 0


def stats() -> dict:
    return {**_stats, "entries": len(_entries)}
