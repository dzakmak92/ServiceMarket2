"""'Wartungsvertrag anlegen' after an accepted quote (Wave D, E25, cov-09).

A Thermenwartung, a Kaminkehrung or a mowing round that was quoted and won
comes back. The catalogue says how often (`recurrence`, written by
tools/catalogue/recur.py); this turns an accepted quote into a pre-filled
recurring contract the pro checks and saves on the Wartungsverträge screen.
Nothing is created here: the pro decides, and every field stays editable.

Pure functions: the route reads the quote and its estimate snapshots and
hands them in, so the arithmetic is tested without a database.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from repositories.recurring import _add_months
from services import estimator

DAYS = {"weekly": 7, "fortnightly": 14}
MONTHS = {"monthly": 1, "quarterly": 3, "yearly": 12}


def cadence_for(rec: dict, answers: Optional[dict]) -> Optional[str]:
    """The cadence the quoted answers imply, or None for a one-off.

    `cadence_from` maps a frequency question's answers to cadences ("Häufigkeit:
    wöchentlich" on a mowing quote); without an answer, the job's default."""
    for q, table in (rec.get("cadence_from") or {}).items():
        given = (answers or {}).get(q)
        if given is not None and str(given) in table:
            return table[str(given)]
    return rec.get("cadence")


def next_visit(cadence: str, interval_months: Optional[int], after: date) -> Optional[date]:
    """The first visit after the one just quoted, one period on."""
    if cadence in DAYS:
        return after + timedelta(days=DAYS[cadence])
    if cadence == "every_n_months" and interval_months:
        return _add_months(after, int(interval_months))
    if cadence in MONTHS:
        return _add_months(after, MONTHS[cadence])
    return None


def _season_window(months: list, after: date) -> tuple[date, date]:
    """The next season from `months` = [first month, last month], e.g.
    November to March: from the 1st of the first month to the end of the last."""
    first, last = int(months[0]), int(months[1])
    wraps = last < first
    inside = ((after.month >= first or after.month <= last) if wraps
              else first <= after.month <= last)
    if inside:
        # Already in season: from now to the end of this season.
        start = after
        end_year = after.year + 1 if wraps and after.month >= first else after.year
    else:
        year = after.year if after.month < first else after.year + 1
        start = date(year, first, 1)
        end_year = year + 1 if wraps else year
    end = _add_months(date(end_year, last, 1), 1) - timedelta(days=1)
    return start, end


def _months_spanned(a: date, b: date) -> int:
    return (b.year - a.year) * 12 + (b.month - a.month) + 1


def suggest(quote: dict, positions: list[dict], *, today: date) -> list[dict]:
    """One pre-filled contract per recurring job on the quote.

    `positions` are `{"job_key", "answers", "net"}` — the estimate snapshots
    stored with the quote, `net` what that position came to. `quote` is the
    quote row (customer, net total, decided_at, status)."""
    out = []
    single = len(positions) == 1
    decided = quote.get("decided_at")
    base = decided.date() if hasattr(decided, "date") else (decided or today)
    base = base if isinstance(base, date) else today
    for p in positions:
        job = estimator.get_job(p["job_key"])
        rec = (job or {}).get("recurrence") or {}
        if not rec:
            continue
        cadence = cadence_for(rec, p.get("answers"))
        if not cadence:
            continue
        n = rec.get("interval_months") if cadence == "every_n_months" else None
        price = None
        if rec.get("price_from_quote"):
            price = float(quote.get("net_total") if single and quote.get("net_total") is not None
                          else p.get("net") or 0) or None
        ends_on = None
        if rec.get("season_months"):
            starts_on, ends_on = _season_window(rec["season_months"], max(base, today))
        else:
            # One period after the visit just quoted; a contract offered
            # long after acceptance starts on the next date still to come.
            starts_on = next_visit(cadence, n, base) or max(base, today)
            while starts_on < today:
                starts_on = next_visit(cadence, n, starts_on) or today
        item = {
            "job_key": job["key"], "label_de": job["label_de"],
            "title": f"Wartungsvertrag: {job['label_de']}",
            "customer_id": str(quote["customer_id"]) if quote.get("customer_id") else None,
            "cadence": cadence, "interval_months": n,
            "weekday": starts_on.weekday() if cadence in DAYS else None,
            "price_per_visit": round(price, 2) if price else None,
            "billing": rec.get("billing") or (rec.get("season") or {}).get("billing") or "per_visit",
            "starts_on": starts_on.isoformat(),
            "ends_on": ends_on.isoformat() if ends_on else None,
            "basis_de": rec.get("basis_de") or "",
            "follow_ups": [{"job_key": k, "label_de": (estimator.get_job(k) or {}).get("label_de", k)}
                           for k in rec.get("follow_ups") or []],
        }
        season = rec.get("season")
        # The sourced season is a fortnightly one (14 visits); another
        # frequency is not that season, so it gets no season figures.
        if season and cadence in DAYS and cadence == rec.get("cadence"):
            visits = int(season["visits"])
            last = starts_on + timedelta(days=DAYS[cadence] * (visits - 1))
            if ends_on and last > ends_on:
                # Offered inside the season: only the visits still left in it.
                visits = (ends_on - starts_on).days // DAYS[cadence] + 1
                last = starts_on + timedelta(days=DAYS[cadence] * (visits - 1))
            months = _months_spanned(starts_on, last)
            item["ends_on"] = last.isoformat()
            item["season"] = {
                "visits": visits, "months": months,
                "total": round(price * visits, 2) if price else None,
                "monthly": round(price * visits / months, 2) if price else None,
                "example_de": season.get("example_de"), "source": season.get("source"),
            }
        out.append(item)
    return out
