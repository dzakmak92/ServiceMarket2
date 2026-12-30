"""The monthly minutes of a customer website: what is included, what is billed.

The website plan includes a number of minutes of changes per month; work
beyond that is billed by the hour, in 15-minute steps, and only after the
customer approved it. None of those numbers is written here. They come from
the owner catalogue (backend/data/owner_catalog.json merged with the
"Mein Katalog" edits, read through routes/owner_catalog_routes):

- the allowance from the includes entry "<N> Minuten Änderungen pro Monat"
  (the website item, else any item that lists it);
- price, unit and term from the item "Website-Änderungen über <N> Minuten"
  (key `aenderung_stunde`), with the owner's override of price and term.

A catalogue that does not say these things is reported as a problem, and
a month is then not billed (no amount, no "abgerechnet"), rather than
billed from a guess.

How a month is worked out (`month_summary`, pure):

1. Entries in date order (then the order they were written). The first
   `allowance` minutes of the month are included, an entry that crosses the
   line is split.
2. Minutes beyond the allowance are billable when the customer approved
   paid work on that entry. Without approval they are flagged and not billed
   until the approval is recorded.
3. The billable minutes of the month are rounded up to the next 15-minute
   step and priced at the catalogue's hourly price (net).
"""
from __future__ import annotations

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Iterable, Optional

STEP = 15
HOURLY_KEY = "aenderung_stunde"
WEBSITE_KEY = "website"

_ALLOWANCE = re.compile(r"(\d+)\s*Minuten\s+Änderungen\s+pro\s+Monat", re.IGNORECASE)
_HOURLY_NAME = re.compile(r"Website-Änderungen\s+über\s+(\d+)\s*Minuten", re.IGNORECASE)
_MONTH = re.compile(r"^(\d{4})-(\d{2})$")

PROBLEMS = {
    "no_allowance": "Im Katalog steht keine Zahl „… Minuten Änderungen pro Monat“.",
    "allowance_mismatch": "Die Inklusivminuten im Katalog stimmen nicht überein (Website und Stundensatz).",
    "no_hourly_item": "Im Katalog fehlt der Eintrag „Website-Änderungen über … Minuten“.",
    "no_price": "Im Katalog hat „Website-Änderungen über … Minuten“ keinen Preis.",
    "unit_not_hourly": "Die Einheit von „Website-Änderungen über … Minuten“ ist kein Stundensatz.",
}


def _items(merged: dict) -> list[dict]:
    return [i for g in merged.get("groups") or [] for i in g.get("items") or []]


def _texts(values: Any) -> list[str]:
    out = []
    for v in values or []:
        if isinstance(v, dict):
            v = v.get("text") or v.get("name")
        if isinstance(v, str):
            out.append(v)
    return out


def terms_from_catalog(merged: dict) -> dict:
    """Allowance, hourly price, unit and term from a merged catalogue. Pure."""
    items = _items(merged)
    problems: list[str] = []

    allowance: Optional[int] = None
    allowance_text: Optional[str] = None
    ordered = sorted(items, key=lambda i: 0 if i.get("key") == WEBSITE_KEY else 1)
    for it in ordered:
        for t in _texts(it.get("includes")):
            m = _ALLOWANCE.search(t)
            if m:
                allowance, allowance_text = int(m.group(1)), t.strip()
                break
        if allowance is not None:
            break

    hourly = next((i for i in items if i.get("key") == HOURLY_KEY), None) \
        or next((i for i in items if _HOURLY_NAME.search(str(i.get("name") or ""))), None)
    price = unit = term = name = None
    if hourly is None:
        problems.append("no_hourly_item")
    else:
        name = hourly.get("name")
        unit = hourly.get("unit")
        term = hourly.get("term")
        raw = hourly.get("price")
        price = Decimal(str(raw)).quantize(Decimal("0.01")) if isinstance(raw, (int, float, Decimal)) \
            and not isinstance(raw, bool) else None
        if price is None:
            problems.append("no_price")
        if not (isinstance(unit, str) and "stunde" in unit.lower()):
            problems.append("unit_not_hourly")
        m = _HOURLY_NAME.search(str(name or ""))
        if allowance is None and m:
            allowance = int(m.group(1))
            allowance_text = str(name)
        elif allowance is not None and m and int(m.group(1)) != allowance:
            problems.append("allowance_mismatch")
    if allowance is None:
        problems.insert(0, "no_allowance")

    return {
        "allowance_minutes": allowance,
        "allowance_text": allowance_text,
        "hourly_name": name,
        "hourly_price": price,
        "unit": unit,
        "term": term,
        "step_minutes": STEP,
        "problems": problems,
    }


def round_up(minutes: int, step: int = STEP) -> int:
    if minutes <= 0:
        return 0
    return -(-minutes // step) * step


def amount(minutes: int, price: Optional[Decimal]) -> Optional[Decimal]:
    if price is None:
        return None
    return (Decimal(price) * Decimal(minutes) / Decimal(60)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP)


def month_key(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def parse_month(s: str) -> Optional[date]:
    m = _MONTH.match(s or "")
    if not m:
        return None
    y, mo = int(m.group(1)), int(m.group(2))
    if not (2000 <= y <= 2999 and 1 <= mo <= 12):
        return None
    return date(y, mo, 1)


def month_summary(entries: Iterable[dict], terms: dict) -> dict:
    """One month of one site. `entries` carry work_date, minutes, approved
    (and anything else, passed through); returns the entries with their
    split (included, billable, unapproved minutes and a state) and the
    month's totals. Pure."""
    rows = sorted((dict(e) for e in entries),
                  key=lambda e: (e["work_date"], e.get("created_at") or "", str(e.get("id") or "")))
    problems = list(terms.get("problems") or [])
    allowance = terms.get("allowance_minutes")
    left = allowance if allowance is not None else 0
    total = included = billable_raw = unapproved = 0
    for e in rows:
        m = int(e["minutes"])
        total += m
        inc = min(m, left)
        left -= inc
        over = m - inc
        e["included_minutes"] = inc
        e["billable_minutes"] = over if (over and e.get("approved")) else 0
        e["unapproved_minutes"] = over if (over and not e.get("approved")) else 0
        e["state"] = ("included" if not over else
                      "billable" if e.get("approved") else "needs_approval")
        included += inc
        billable_raw += e["billable_minutes"]
        unapproved += e["unapproved_minutes"]
    billable = round_up(billable_raw)
    price = terms.get("hourly_price")
    priced = not problems
    return {
        "entries": rows,
        "allowance_minutes": allowance,
        "total_minutes": total,
        "included_minutes": included,
        "billable_minutes_raw": billable_raw,
        "billable_minutes": billable,
        "unapproved_minutes": unapproved,
        "needs_approval": sum(1 for e in rows if e["state"] == "needs_approval"),
        "hourly_price": price,
        "unit": terms.get("unit"),
        "term": terms.get("term"),
        "amount_net": amount(billable, price) if priced else None,
        "problems": problems,
    }
