"""How close a Kleinunternehmer is to the turnover limit. Arithmetic only.

Information, never a decision: nothing here or in its callers changes
pro_profiles.is_kleinunternehmer, and the screen sends the business to its
Steuerberater. What the app cannot know (turnover outside it, exempt or
auxiliary turnover, sold equipment, when the business started) is said on
the screen, not guessed.

Austria, § 6 Abs. 1 Z 27 UStG 1994 (RIS, Fassung of 1.1.2027, read
2026-12-31): 55.000 € must not have been exceeded in the preceding calendar
year and not yet in the current one. Past it the exemption ends "ab diesem
Zeitpunkt"; exceeded by no more than 10 %, it may be used until the end of
the calendar year. No VAT is taken out of the figure first. The rule has
applied since 1 January 2025 (USP, "Kleinunternehmen (Regelung seit
1. Jänner 2025)").
  https://www.ris.bka.gv.at/NormDokument.wxe?Abfrage=Bundesnormen&Gesetzesnummer=10004873&Paragraf=6&FassungVom=2027-01-01
  https://www.usp.gv.at/themen/steuern-finanzen/umsatzsteuer-ueberblick/weitere-informationen-zur-umsatzsteuer/weitere-steuertatbestaende-und-befreiungen/kleinunternehmen.html

Germany, § 19 Abs. 1 UStG since 1 January 2025, as set out in the BMF letter
of 18.3.2025 (III C 3 - S 7360/00027/044/105; Abschn. 19.1 and 19.2 UStAE):
25.000 € in the preceding calendar year and 100.000 € in the current one, no
tolerance, the turnover that crosses 100.000 € is already taxable. In the
year the business started, 25.000 € is the limit of that year itself.
Counted by payments received.
  https://www.bundesfinanzministerium.de/Content/DE/Downloads/BMF_Schreiben/Steuerarten/Umsatzsteuer/Umsatzsteuer-Anwendungserlass/2025-03-18-sonderregelung-kleinunternehmer.html
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

LIMITS: dict[str, dict[str, Any]] = {
    "AT": {"previous": Decimal(55000), "current": Decimal(55000),
           "tolerance": Decimal(60500), "basis": "invoiced"},
    "DE": {"previous": Decimal(25000), "current": Decimal(100000),
           "tolerance": None, "basis": "received"},
}
VALID_FROM = 2025       # earlier years had other limits; none are kept here

# When to start warning. Ours, not a figure from the law.
NEAR = Decimal("0.80")


def _level(turnover: Decimal, limit: Decimal) -> str:
    if turnover > limit:
        return "over"
    return "near" if turnover >= limit * NEAR else "ok"


def assess(country: str, year: int, turnover: Decimal, previous: Decimal) -> dict:
    """Which side of which limit. Exactly on a limit is not over it.

    state          this year's limit: ok, near, over; "tolerance" for an
                   Austrian business over 55.000 € and within the 10 %
    next_year      the limit this year's turnover sets for next year
    previous_over  last year's turnover, as far as the app has it, was
                   already over the preceding-year limit
    """
    lim = LIMITS[country]
    known = year >= VALID_FROM
    out = {
        "applies": True, "country": country, "year": year, "basis": lim["basis"],
        "turnover": float(turnover), "previous_turnover": float(previous),
        "limits_known": known, "near_pct": int(NEAR * 100),
    }
    if not known:
        return out
    state = _level(turnover, lim["current"])
    if state == "over" and lim["tolerance"] and turnover <= lim["tolerance"]:
        state = "tolerance"
    return {
        **out,
        "limit_current": float(lim["current"]),
        "limit_previous": float(lim["previous"]),
        "limit_tolerance": float(lim["tolerance"]) if lim["tolerance"] else None,
        "state": state,
        "next_year": _level(turnover, lim["previous"]),
        "previous_over": previous > lim["previous"],
    }
