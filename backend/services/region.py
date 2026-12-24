"""Which region a job is priced in (rates-06, catalogue Wave D).

The key is deliberately simple so a pro can check it by hand:

- AT: the Bundesland as ISO 3166-2 (AT-1 Burgenland … AT-9 Wien), read off
  the four-digit postcode by its leading digits. Austrian Leitzonen follow
  the Länder closely but not exactly: a few places at a border (e.g. 838x
  Jennersdorf, Burgenland, under the Steiermark 8; parts of the Innviertel
  under 5) get the neighbour's key. The two factors of such a pair differ by
  at most five points, and a request may name the region outright.
- DE: the first postcode digit ("DE-0" … "DE-9"). No German factor is set
  (see tools/catalogue/rate_meta.py), so the key changes no price today.

The factors themselves live in the catalogue (`region_factors`), with their
source, so this module only maps a postcode to a key.
"""
from __future__ import annotations

import re
from typing import Optional

REGION_PATTERN = r"^(AT-[1-9]|DE-[0-9])$"
_REGION = re.compile(REGION_PATTERN)


def _at_region(plz: str) -> str:
    """Bundesland of an Austrian postcode, by its leading digits."""
    d1, d2, d3 = plz[0], plz[:2], plz[:3]
    if d1 == "1":
        # 1300 is Schwechat airport, in Niederösterreich.
        return "AT-3" if d2 == "13" else "AT-9"
    if d1 in ("2", "3"):
        return "AT-3"
    if d1 == "4":
        return "AT-4"
    if d1 == "5":
        # 5201-5205 (Seekirchen … Schleedorf) are Salzburg; the rest of 52xx
        # (Mattighofen, Braunau) is the Innviertel.
        return "AT-4" if d2 == "52" and d3 != "520" else "AT-5"
    if d1 == "6":
        return "AT-8" if d2 in ("67", "68", "69") else "AT-7"
    if d1 == "7":
        return "AT-1"
    if d1 == "8":
        return "AT-6"
    # 9: Kärnten; 99xx is Osttirol (Lienz), Tirol.
    return "AT-7" if d2 == "99" else "AT-2"


def region_for(country: str, postcode: Optional[str]) -> Optional[str]:
    """The region key for a postcode in `country`, or None when the postcode
    is missing or not a postcode of that country (four digits AT, five DE)."""
    plz = re.sub(r"\s", "", str(postcode or ""))
    plz = re.sub(r"^(A|AT|D|DE)-?", "", plz, flags=re.I)
    if country == "AT" and re.fullmatch(r"[1-9]\d{3}", plz):
        return _at_region(plz)
    if country == "DE" and re.fullmatch(r"\d{5}", plz):
        return f"DE-{plz[0]}"
    return None


def valid(region: Optional[str], country: str) -> Optional[str]:
    """`region` if it is a key of `country`, else None."""
    if region and _REGION.match(region) and region.startswith(country + "-"):
        return region
    return None


def factor(cat: dict, country: str, region: Optional[str],
           rate_class: Optional[str] = None) -> float:
    """The factor on the catalogue hourly rate of `rate_class` in `region`.

    1.0 without a region, for a region the catalogue has no factor for, and
    for a regulated tariff (`exempt_rates`)."""
    block = cat.get("region_factors") or {}
    if not region or (rate_class and rate_class in (block.get("exempt_rates") or [])):
        return 1.0
    row = ((block.get("factors") or {}).get(country) or {}).get(region)
    return float(row["factor"]) if row else 1.0


def label(cat: dict, country: str, region: Optional[str]) -> Optional[str]:
    row = (((cat.get("region_factors") or {}).get("factors") or {})
           .get(country) or {}).get(region or "")
    return row.get("label_de") if row else None


def note(cat: dict, country: str) -> Optional[str]:
    """Wave E P05 (buyer_vu-16): the catalogue's sentence for a country whose
    prices are not regional (`region_factors.note_de`, DE today), else None."""
    block = cat.get("region_factors") or {}
    if ((block.get("factors") or {}).get(country)):
        return None
    return (block.get("note_de") or {}).get(country)
