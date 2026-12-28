"""When the VAT return for a period is due — Austria and Germany.

One place for both countries, so the screen renders dates from data instead of
hard-coded strings. The Reports tab told Austrian pros "Q1 → 15. April": a
month early, the German rhythm with the Austrian day.

Austria — § 21 Abs. 1 UStG 1994 (RIS, Gesetzesnummer 10004873, § 21, read
2026-12-23): the Voranmeldung is due "spätestens am 15. Tag (Fälligkeitstag)
des auf einen Kalendermonat (Voranmeldungszeitraum) zweitfolgenden
Kalendermonates"; § 21 Abs. 2: the quarter is the period when the previous
year's turnover did not exceed 100.000 €. The Unternehmensserviceportal
(usp.gv.at, "Umsatzsteuervoranmeldung") gives the quarterly dates as 15. Mai,
15. August, 15. November and 15. Februar. Neither source moves the date off a
weekend or holiday, so nothing is shifted here; the screen says so.

Germany — § 18 Abs. 1 UStG: the 10th day after the end of the period; on a
Saturday, Sunday or public holiday the deadline ends on the next working day
(§ 108 Abs. 3 AO); with Dauerfristverlängerung (§ 46 UStDV) one month later.
Source read: Finanzämter Baden-Württemberg, "Welche Abgabefristen gelten für
Umsatzsteuer-Voranmeldung …" (2026-12-23). Public holidays differ by Land and
are not known here; weekends are.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional


def _end_month(month: Optional[int], quarter: Optional[int]) -> Optional[int]:
    if month:
        return month
    if quarter:
        return quarter * 3
    return None


def _add_months(year: int, month: int, n: int) -> tuple[int, int]:
    idx = year * 12 + (month - 1) + n
    return idx // 12, idx % 12 + 1


def _next_workday(d: date) -> date:
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def at_deadline(year: int, *, month: Optional[int] = None,
                quarter: Optional[int] = None) -> Optional[date]:
    """§ 21 Abs. 1 UStG 1994: the 15th of the second month after the period.

    January → 15 March, Q1 → 15 May, November → 15 January and Q4 →
    15 February of the following year.
    """
    end = _end_month(month, quarter)
    if not end:
        return None
    y, m = _add_months(year, end, 2)
    return date(y, m, 15)


def de_deadline(year: int, *, month: Optional[int] = None,
                quarter: Optional[int] = None,
                extended: bool = False) -> Optional[date]:
    """§ 18 Abs. 1 UStG: the 10th after the period, moved off a weekend.

    `extended`: with Dauerfristverlängerung (§ 46 UStDV), one month later.
    """
    end = _end_month(month, quarter)
    if not end:
        return None
    y, m = _add_months(year, end, 2 if extended else 1)
    return _next_workday(date(y, m, 10))


def deadline(country: str, year: int, *, month: Optional[int] = None,
             quarter: Optional[int] = None) -> Optional[date]:
    if (country or "AT").upper() == "DE":
        return de_deadline(year, month=month, quarter=quarter)
    return at_deadline(year, month=month, quarter=quarter)


def schedule(country: str, year: int) -> dict:
    """Every due date of a year, for quarterly and for monthly filers."""
    c = (country or "AT").upper()

    def row(**period) -> dict:
        out = {**period, "due": deadline(c, year, **period).isoformat()}
        if c == "DE":
            out["due_extended"] = de_deadline(year, extended=True, **period).isoformat()
        return out

    return {
        "country": c,
        "year": year,
        "quarterly": [row(quarter=q) for q in (1, 2, 3, 4)],
        "monthly": [row(month=m) for m in range(1, 13)],
        # Whether a weekend moves the date. Germany: yes (§ 108 Abs. 3 AO).
        # Austria: the sources read do not say so, so nothing is moved.
        "weekend_shift": c == "DE",
        "legal_basis": ("§ 18 Abs. 1 UStG, § 46 UStDV" if c == "DE"
                        else "§ 21 Abs. 1 und 2 UStG 1994"),
    }
