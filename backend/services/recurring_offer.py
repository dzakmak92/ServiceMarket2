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

import re
from datetime import date, timedelta
from typing import Optional

from repositories.recurring import _add_months
from services import estimator

DAYS = {"weekly": 7, "fortnightly": 14}
MONTHS = {"monthly": 1, "quarterly": 3, "yearly": 12}


def for_country(rec: dict, country: Optional[str]) -> dict:
    """The recurrence as it reads in `country`: `by_country` holds the fields
    that differ there (Austria's ESV 2012 intervals beside the German DGUV
    ones). Without an entry the record is returned as it is."""
    own = (rec.get("by_country") or {}).get(country or "")
    return {**rec, **own} if own else rec


def cadence_for(rec: dict, answers: Optional[dict]) -> Optional[str]:
    """The cadence the quoted answers imply, or None for a one-off.

    `cadence_from` maps a frequency question's answers to cadences ("Häufigkeit:
    wöchentlich" on a mowing quote); without an answer, the job's default."""
    return schedule_for(rec, answers)[0]


def schedule_for(rec: dict, answers: Optional[dict]) -> tuple[Optional[str], Optional[int]]:
    """(cadence, interval_months) the quoted answers imply (Wave E P04,
    bundles_upsell-12): a `cadence_from` value may be a bare cadence or
    {"cadence": "every_n_months", "interval_months": n}, so a Baustellen-
    Geräteprüfung comes back every 3 months and an office one every 6."""
    for q, table in (rec.get("cadence_from") or {}).items():
        given = (answers or {}).get(q)
        if given is not None and str(given) in table:
            hit = table[str(given)]
            if isinstance(hit, dict):
                return hit.get("cadence"), hit.get("interval_months")
            return hit, rec.get("interval_months") if hit == "every_n_months" else None
    cadence = rec.get("cadence")
    return cadence, rec.get("interval_months") if cadence == "every_n_months" else None


def service_qty(installed: dict, answers: Optional[dict], service: dict) -> float:
    """How many units the visit services: as many as were installed when the
    two jobs count the same unit (two split units, two Klima-Wartungen),
    else what the service job opens on."""
    if installed.get("unit") == service.get("unit"):
        try:
            return max(1.0, float(estimator.resolve_qty(installed, answers or {})))
        except (TypeError, ValueError):
            pass
    return estimator.app_open_qty(service)


def service_price(service_job: str, country: str, qty: Optional[float] = None,
                  answers: Optional[dict] = None) -> Optional[float]:
    """What one visit of `service_job` costs at the catalogue's rates in
    `country`: the net the quote would print (the Mindesteinsatz included, a
    visit is a call-out of its own). At its default answers, or at `answers`
    where the installation says what is serviced (a pellet boiler)."""
    try:
        r = estimator.estimate(service_job, {**(answers or {}), **({"qty": qty} if qty else {})},
                               country=country)
    except LookupError:
        return None
    return round(float(r["lines_net"]), 2) or None


def contract_price(single: Optional[float], rec: dict) -> Optional[float]:
    """The single-visit price less the sourced contract discount, or None."""
    disc = (rec.get("contract_discount") or {}).get("pct")
    if not single or not disc:
        return None
    return round(single * (1 - float(disc) / 100.0), 2)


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


PERIOD_BILLING = ("monthly", "quarterly")
_PERIOD_PHRASE = re.compile(r",?\s*(monatlich|quartalsweise|vierteljährlich) verrechnet", re.IGNORECASE)


def basis_per_visit(basis: str, *recs: dict) -> str:
    """The catalogue's basis text for a contract that is billed per visit.

    Some catalogue entries (Winterdienst, Unterhaltsreinigung, Hausbetreuung)
    describe how the market bills them, by month or quarter. Only per-visit
    billing is drawn up, so the billing phrase is taken out and the text says
    how this contract is billed; the form must not say "monatlich
    verrechnet" while it saves a per-visit contract."""
    if not basis:
        return ""
    period = any((r or {}).get("billing") in PERIOD_BILLING
                 or ((r or {}).get("season") or {}).get("billing") in PERIOD_BILLING
                 for r in recs)
    if not period and not _PERIOD_PHRASE.search(basis):
        return basis
    text = _PERIOD_PHRASE.sub("", basis).strip().rstrip(".;,")
    return f"{text}. Dieser Vertrag wird je Einsatz verrechnet."


def _months_spanned(a: date, b: date) -> int:
    return (b.year - a.year) * 12 + (b.month - a.month) + 1


def suggest(quote: dict, positions: list[dict], *, today: date,
            country: str = "AT") -> list[dict]:
    """One pre-filled contract per recurring job on the quote.

    `positions` are `{"job_key", "answers", "net"}` — the estimate snapshots
    stored with the quote, `net` what that position came to. `quote` is the
    quote row (customer, net total, decided_at, status).

    Wave E P04: an installation that names a `service_job` (Gastherme ->
    Thermenwartung) is offered that job's contract, its visit priced with
    `estimate(service_job)` in `country` and first due `first_after_months`
    after acceptance. Where the service job carries a sourced
    `contract_discount`, `price_single` is one visit on its own and
    `price_contract` the same visit in the contract; the form opens on the
    contract price (`price_per_visit`)."""
    out = []
    single = len(positions) == 1
    decided = quote.get("decided_at")
    base = decided.date() if hasattr(decided, "date") else (decided or today)
    base = base if isinstance(base, date) else today
    for p in positions:
        job = estimator.get_job(p["job_key"])
        rec = for_country((job or {}).get("recurrence") or {}, country)
        if not rec:
            continue
        svc_key = rec.get("service_job")
        svc = estimator.get_job(svc_key) if svc_key else None
        if svc_key and not svc:
            continue
        # The contract is the service job's: its cadence, discount and basis.
        own = for_country((svc or {}).get("recurrence") or {}, country) or rec
        cadence, n = schedule_for(own if svc else rec, None if svc else p.get("answers"))
        if not cadence:
            continue
        price = None
        if svc:
            price = service_price(svc_key, country, service_qty(job, p.get("answers"), svc),
                                  rec.get("answers"))
        elif rec.get("price_from_quote"):
            price = float(quote.get("net_total") if single and quote.get("net_total") is not None
                          else p.get("net") or 0) or None
        price_single = price
        price_contract = contract_price(price_single, own)
        if price_contract is not None:
            price = price_contract
        ends_on = None
        if svc:
            # The first Wartung of a new appliance, not one period after
            # an installation visit; offered late, the next date to come.
            starts_on = _add_months(base, int(rec.get("first_after_months") or 12))
            while starts_on < today:
                starts_on = next_visit(cadence, n, starts_on) or today
        elif rec.get("season_months"):
            starts_on, ends_on = _season_window(rec["season_months"], max(base, today))
        else:
            # One period after the visit just quoted; a contract offered
            # long after acceptance starts on the next date still to come.
            starts_on = next_visit(cadence, n, base) or max(base, today)
            while starts_on < today:
                starts_on = next_visit(cadence, n, starts_on) or today
        shown = svc or job
        item = {
            "job_key": shown["key"], "label_de": shown["label_de"],
            "title": f"Wartungsvertrag: {shown['label_de']}",
            # Wave E P04: the installation this contract follows, if any.
            "installed_job_key": job["key"] if svc else None,
            "price_single": round(price_single, 2) if price_single else None,
            "price_contract": price_contract,
            "contract_discount": own.get("contract_discount") if price_contract else None,
            "customer_id": str(quote["customer_id"]) if quote.get("customer_id") else None,
            "cadence": cadence, "interval_months": n,
            "weekday": starts_on.weekday() if cadence in DAYS else None,
            "price_per_visit": round(price, 2) if price else None,
            # The catalogue's monthly season billing stays catalogue data:
            # only per-visit billing is drawn up, so that is what is offered.
            "billing": "per_visit",
            "starts_on": starts_on.isoformat(),
            "ends_on": ends_on.isoformat() if ends_on else None,
            "basis_de": basis_per_visit((rec.get("basis_de") if svc else own.get("basis_de")) or "",
                                        rec, own),
            "follow_ups": [{"job_key": k, "label_de": (estimator.get_job(k) or {}).get("label_de", k)}
                           for k in own.get("follow_ups") or []],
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
