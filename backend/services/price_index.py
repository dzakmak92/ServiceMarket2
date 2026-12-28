"""Pooled, anonymised price index from accepted quotes (cov-11, roadmap step 9).

Each business already learns its own rates from its accepted quotes. Nothing
pooled them, so the catalogue's market bands stayed a median 3x wide and no
regional price was ever measured. This builds the pool, under three rules:

* **Opt-in.** Only businesses that switched `price_index_opt_in` on in
  Settings contribute (migration 086, default off). Switching it off takes
  their quotes out at the next recompute, because the table is rebuilt from
  scratch every time rather than updated.
* **Anonymous by construction.** A cell holds a job, a rate key, a unit, a
  country, a two-digit postcode region, a period, and n / businesses / P25 /
  median / P75. No business, customer, quote or job id, no address beyond
  PLZ-2. The samples are read, reduced and dropped in one call.
* **Small cells do not exist.** A cell with fewer than `MIN_N` (5) accepted
  quotes or fewer than `MIN_BUSINESSES` (3) businesses is never written —
  the table's check constraints refuse it too — so no reader can expose one.
  The business floor is there because five quotes from one business would
  otherwise publish that business's own price.

The price pooled is what the customer accepted per unit, net, after the line
and the document discount, with the estimator's uplift (condition, access,
Notdienst) divided out — the same base the business's own rate card learns
(repositories/rates.py). A line without a known uplift is left out, as it is
from learning. Only keys the estimator writes, in the catalogue's unit, are
pooled; the Mindesteinsatz, containers and fixed fees never are.

The card multiplies a cell back by the line's own uplift before showing it,
so "Marktwerte" sits on the same footing as the price beside it.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Optional

from services import estimator

logger = logging.getLogger(__name__)

MIN_N = 5
MIN_BUSINESSES = 3
ALL_REGIONS = "*"
TRADE_WIDE_JOB = "*"
ROLLING = "12m"
ROLLING_DAYS = 365
COUNTRIES = ("AT", "DE")

# The columns of `price_index_cells`. Tested against the table: nothing here
# may name a business, a customer or a document.
CELL_COLUMNS = ("job_key", "rate_key", "unit", "country", "region", "period",
                "n", "businesses", "p25", "median", "p75", "computed_at")

SAMPLE_SQL = """
select q.id as quote_id, q.pro_id, coalesce(q.decided_at, q.updated_at) as accepted_at,
       q.discount_pct as quote_discount,
       l.rate_key, l.unit, l.unit_price, l.discount_pct as line_discount, l.uplift,
       l.job_key,
       p.invoice_country as country,
       coalesce(nullif(btrim(j.site_postal_code), ''), nullif(btrim(c.postal_code), ''),
                p.business_postal_code) as postcode
  from quotes q
  join pro_profiles p on p.id = q.pro_id and p.price_index_opt_in
  join jobs j on j.id = q.job_id and j.deleted_at is null
  left join customers c on c.id = q.customer_id
  join quote_lines l on l.quote_id = q.id
 where q.status = 'accepted'
   and l.rate_key is not null
   and l.unit_price > 0
   and l.uplift > 0
   and quote_line_counts(l.is_optional, l.is_selected, l.alt_group, l.contingent)
"""


def quarter_of(ts: datetime) -> str:
    return f"{ts.year}Q{(ts.month - 1) // 3 + 1}"


def region_of(postcode: Optional[str]) -> Optional[str]:
    """PLZ-2: the first two digits of a 4- (AT) or 5-digit (DE) postcode."""
    digits = re.sub(r"\D", "", str(postcode or ""))
    return digits[:2] if len(digits) in (4, 5) else None


def percentile(values: list[float], p: float) -> float:
    """Linear interpolation between closest ranks — PostgreSQL's
    `percentile_cont`, so a check in SQL gives the same figure."""
    xs = sorted(values)
    if not xs:
        raise ValueError("no values")
    pos = (len(xs) - 1) * p
    lo = int(pos)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def sample_of(row: dict, index: Optional[dict] = None) -> Optional[dict]:
    """One accepted quote line as a pool sample, or None if it may not vote."""
    from repositories.rates import learnable  # pure function; no DB access
    key = row.get("rate_key")
    if not key or estimator.never_learned(key):
        return None
    index = index if index is not None else estimator.rate_key_index()
    entry = index.get(key)
    if not entry or not learnable(key, row.get("unit"), index):
        return None
    country = (row.get("country") or "").upper()
    if country not in COUNTRIES:
        return None
    try:
        price = float(row["unit_price"])
        uplift = float(row["uplift"])
    except (TypeError, ValueError, KeyError):
        return None
    if price <= 0 or uplift <= 0:
        return None
    price *= (1 - float(row.get("line_discount") or 0) / 100)
    price *= (1 - float(row.get("quote_discount") or 0) / 100)
    price /= uplift
    if price <= 0:
        return None
    ts = row.get("accepted_at")
    if not isinstance(ts, datetime):
        return None
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return {
        "job_key": entry["job"] or TRADE_WIDE_JOB,
        "rate_key": key,
        "unit": estimator.norm_unit(entry["unit"]),
        "country": country,
        "region": region_of(row.get("postcode")),
        "accepted_at": ts,
        "pro": str(row["pro_id"]),
        "quote": str(row["quote_id"]),
        "price": price,
    }


def aggregate(samples: Iterable[dict], *, now: Optional[datetime] = None) -> list[dict]:
    """Samples in, exposable cells out (n >= MIN_N, businesses >= MIN_BUSINESSES).

    One vote per quote and rate key: a quote listing an operation twice is
    one acceptance, not two. Every sample counts in its quarter and, if
    accepted in the last twelve months, in the rolling `12m` period; and in
    its PLZ-2 region (when the postcode gave one) and in the whole country.
    """
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(days=ROLLING_DAYS)
    seen: set[tuple[str, str]] = set()
    cells: dict[tuple, dict[str, Any]] = {}
    for s in samples:
        vote = (s["quote"], s["rate_key"])
        if vote in seen:
            continue
        seen.add(vote)
        periods = [quarter_of(s["accepted_at"])]
        if s["accepted_at"] >= since:
            periods.append(ROLLING)
        regions = [ALL_REGIONS] + ([s["region"]] if s.get("region") else [])
        for period in periods:
            for region in regions:
                key = (s["job_key"], s["rate_key"], s["unit"], s["country"], region, period)
                c = cells.setdefault(key, {"values": [], "pros": set()})
                c["values"].append(s["price"])
                c["pros"].add(s["pro"])
    out = []
    for (job_key, rate_key, unit, country, region, period), c in sorted(cells.items()):
        n, b = len(c["values"]), len(c["pros"])
        if n < MIN_N or b < MIN_BUSINESSES:
            continue
        out.append({
            "job_key": job_key, "rate_key": rate_key, "unit": unit,
            "country": country, "region": region, "period": period,
            "n": n, "businesses": b,
            "p25": round(percentile(c["values"], 0.25), 2),
            "median": round(percentile(c["values"], 0.5), 2),
            "p75": round(percentile(c["values"], 0.75), 2),
        })
    return out


async def recompute() -> dict:
    """Rebuild `price_index_cells` from the opted-in businesses' accepted quotes."""
    from db import pg
    index = estimator.rate_key_index()
    rows = await pg.fetch(SAMPLE_SQL)
    samples = [s for s in (sample_of(r, index) for r in rows) if s]
    cells = aggregate(samples)
    async with pg.transaction() as con:
        await con.execute("delete from price_index_cells")
        for c in cells:
            await con.execute(
                """insert into price_index_cells
                     (job_key, rate_key, unit, country, region, period,
                      n, businesses, p25, median, p75)
                   values ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)""",
                c["job_key"], c["rate_key"], c["unit"], c["country"], c["region"],
                c["period"], c["n"], c["businesses"], c["p25"], c["median"], c["p75"])
    return {"price_index_samples": len(samples), "price_index_cells": len(cells)}


def pick(rows: Iterable[dict], region: Optional[str]) -> dict[str, dict]:
    """Per rate key, the regional cell if there is one, else the country's."""
    out: dict[str, dict] = {}
    for r in rows:
        if int(r["n"]) < MIN_N or int(r["businesses"]) < MIN_BUSINESSES:
            continue  # belt and braces: the table cannot hold these
        k = r["rate_key"]
        here = r["region"] == region and region is not None
        if k in out and not here:
            continue
        out[k] = {"p25": float(r["p25"]), "median": float(r["median"]),
                  "p75": float(r["p75"]), "n": int(r["n"]), "unit": r["unit"],
                  "region": None if r["region"] == ALL_REGIONS else r["region"]}
    return out


async def lookup(country: str, postcode: Optional[str], rate_keys: list[str]) -> dict[str, dict]:
    """The rolling-12-month cells for these rate keys, region first."""
    keys = sorted({k for k in rate_keys if k})
    if not keys or country not in COUNTRIES:
        return {}
    from db import pg
    region = region_of(postcode)
    rows = await pg.fetch(
        """select rate_key, unit, region, n, businesses, p25, median, p75
             from price_index_cells
            where country = $1 and period = $2 and rate_key = any($3::text[])
              and region = any($4::text[])""",
        country, ROLLING, keys, [ALL_REGIONS] + ([region] if region else []))
    return pick(rows, region)


async def cells_for_export(country: Optional[str] = None) -> list[dict]:
    """Every exposable cell, for the admin export (and a later VortexUnit feed)."""
    from db import pg
    rows = await pg.fetch(
        "select " + ", ".join(CELL_COLUMNS) + " from price_index_cells "
        "where ($1::text is null or country = $1) and n >= $2 and businesses >= $3 "
        "order by country, job_key, rate_key, region, period",
        country, MIN_N, MIN_BUSINESSES)
    return rows
