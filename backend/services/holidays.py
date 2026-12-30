"""Public holidays for Austria and Germany, computed in code.

Pure: no database, no network, no clock. Everything movable hangs off
Easter Sunday (the Gregorian computus below); the rest are fixed dates.

What is listed, and what is left out on purpose:

* AT, national: the days of the Feiertagsruhegesetz / Arbeitsruhegesetz
  list (13 days). Karfreitag is not one of them since 2019.
* AT, by Bundesland: the Landespatron day (and the Kärntner 10. Oktober).
  These are marked `statutory: False`: in Austria they are observed days
  (schools, many offices), not general days off; the calendar shows them
  as such and says so.
* DE, national: the nine days that are holidays in every Land.
* DE, by Land: the days a Land's own Feiertagsgesetz adds for the whole
  Land. Days that hold only in some municipalities (Fronleichnam in parts
  of Sachsen and Thüringen, Mariä Himmelfahrt in Bavarian communities with
  a Catholic majority, München included, the Augsburger Friedensfest) are
  left out, because a business's Land alone cannot say whether they apply;
  the settings screen says so. Easter Sunday and Whit Sunday are left out
  everywhere: they are Sundays anyway.
* DE-BE one-off days: 8 May 2025 (80 years since the end of the war in
  Europe) and 17 June 2028 (75 years since the uprising of 17 June 1953),
  both named in Berlin's Feiertagsgesetz as single holidays.

Region keys are ISO 3166-2: AT-1 … AT-9, DE-BW … DE-TH.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable, Optional

AT_REGIONS = {
    "AT-1": "Burgenland", "AT-2": "Kärnten", "AT-3": "Niederösterreich",
    "AT-4": "Oberösterreich", "AT-5": "Salzburg", "AT-6": "Steiermark",
    "AT-7": "Tirol", "AT-8": "Vorarlberg", "AT-9": "Wien",
}
DE_REGIONS = {
    "DE-BW": "Baden-Württemberg", "DE-BY": "Bayern", "DE-BE": "Berlin",
    "DE-BB": "Brandenburg", "DE-HB": "Bremen", "DE-HH": "Hamburg",
    "DE-HE": "Hessen", "DE-MV": "Mecklenburg-Vorpommern", "DE-NI": "Niedersachsen",
    "DE-NW": "Nordrhein-Westfalen", "DE-RP": "Rheinland-Pfalz", "DE-SL": "Saarland",
    "DE-SN": "Sachsen", "DE-ST": "Sachsen-Anhalt", "DE-SH": "Schleswig-Holstein",
    "DE-TH": "Thüringen",
}
REGIONS = {**AT_REGIONS, **DE_REGIONS}
COUNTRIES = ("AT", "DE")

# Years the calendar will compute. Far enough for a feed and a year view.
MIN_YEAR, MAX_YEAR = 1990, 2100


@dataclass(frozen=True)
class Holiday:
    day: date
    name: str
    region: Optional[str] = None      # None: national
    statutory: bool = True

    def as_dict(self) -> dict:
        return {"date": self.day.isoformat(), "name": self.name, "region": self.region,
                "statutory": self.statutory}


def easter_sunday(year: int) -> date:
    """Gregorian Easter Sunday (the anonymous Gregorian algorithm,
    Meeus/Jones/Butcher)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7  # noqa: E741 — the algorithm's own name
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def _buss_und_bettag(year: int) -> date:
    """The Wednesday before 23 November (16 to 22 November)."""
    d = date(year, 11, 22)
    return d - timedelta(days=(d.weekday() - 2) % 7)


def region_country(region: Optional[str]) -> Optional[str]:
    if not region:
        return None
    return region[:2] if region in REGIONS else None


def _at(year: int, region: Optional[str]) -> list[Holiday]:
    e = easter_sunday(year)
    out = [
        Holiday(date(year, 1, 1), "Neujahr"),
        Holiday(date(year, 1, 6), "Heilige Drei Könige"),
        Holiday(e + timedelta(days=1), "Ostermontag"),
        Holiday(date(year, 5, 1), "Staatsfeiertag"),
        Holiday(e + timedelta(days=39), "Christi Himmelfahrt"),
        Holiday(e + timedelta(days=50), "Pfingstmontag"),
        Holiday(e + timedelta(days=60), "Fronleichnam"),
        Holiday(date(year, 8, 15), "Mariä Himmelfahrt"),
        Holiday(date(year, 10, 26), "Nationalfeiertag"),
        Holiday(date(year, 11, 1), "Allerheiligen"),
        Holiday(date(year, 12, 8), "Mariä Empfängnis"),
        Holiday(date(year, 12, 25), "Christtag"),
        Holiday(date(year, 12, 26), "Stefanitag"),
    ]
    patron = {
        "AT-1": [(11, 11, "Landespatron Hl. Martin")],
        "AT-2": [(3, 19, "Landespatron Hl. Josef"), (10, 10, "Tag der Volksabstimmung")],
        "AT-3": [(11, 15, "Landespatron Hl. Leopold")],
        "AT-4": [(5, 4, "Landespatron Hl. Florian")],
        "AT-5": [(9, 24, "Landespatron Hl. Rupert")],
        "AT-6": [(3, 19, "Landespatron Hl. Josef")],
        "AT-7": [(3, 19, "Landespatron Hl. Josef")],
        "AT-8": [(3, 19, "Landespatron Hl. Josef")],
        "AT-9": [(11, 15, "Landespatron Hl. Leopold")],
    }
    for m, d, name in patron.get(region or "", []):
        out.append(Holiday(date(year, m, d), name, region=region, statutory=False))
    return out


# Land-wide additions of the German Länder: (key, Länder).
_DE_EXTRA = {
    "drei_koenige": ("DE-BW", "DE-BY", "DE-ST"),
    "frauentag": ("DE-BE", "DE-MV"),
    "fronleichnam": ("DE-BW", "DE-BY", "DE-HE", "DE-NW", "DE-RP", "DE-SL"),
    "mariae_himmelfahrt": ("DE-SL",),
    "weltkindertag": ("DE-TH",),
    "reformationstag": ("DE-BB", "DE-HB", "DE-HH", "DE-MV", "DE-NI", "DE-SN",
                        "DE-ST", "DE-SH", "DE-TH"),
    "allerheiligen": ("DE-BW", "DE-BY", "DE-NW", "DE-RP", "DE-SL"),
    "buss_und_bettag": ("DE-SN",),
}

# Single holidays a Land's law names for one year only: (day, name, Länder).
_DE_ONCE = (
    (date(2025, 5, 8), "Tag der Befreiung (80. Jahrestag)", ("DE-BE",)),
    (date(2028, 6, 17), "75. Jahrestag des Volksaufstandes in der DDR", ("DE-BE",)),
)


def _de(year: int, region: Optional[str]) -> list[Holiday]:
    e = easter_sunday(year)
    out = [
        Holiday(date(year, 1, 1), "Neujahr"),
        Holiday(e - timedelta(days=2), "Karfreitag"),
        Holiday(e + timedelta(days=1), "Ostermontag"),
        Holiday(date(year, 5, 1), "Tag der Arbeit"),
        Holiday(e + timedelta(days=39), "Christi Himmelfahrt"),
        Holiday(e + timedelta(days=50), "Pfingstmontag"),
        Holiday(date(year, 10, 3), "Tag der Deutschen Einheit"),
        Holiday(date(year, 12, 25), "1. Weihnachtstag"),
        Holiday(date(year, 12, 26), "2. Weihnachtstag"),
    ]
    if not region:
        return out
    days = {
        "drei_koenige": (date(year, 1, 6), "Heilige Drei Könige"),
        "frauentag": (date(year, 3, 8), "Internationaler Frauentag"),
        "fronleichnam": (e + timedelta(days=60), "Fronleichnam"),
        "mariae_himmelfahrt": (date(year, 8, 15), "Mariä Himmelfahrt"),
        "weltkindertag": (date(year, 9, 20), "Weltkindertag"),
        "reformationstag": (date(year, 10, 31), "Reformationstag"),
        "allerheiligen": (date(year, 11, 1), "Allerheiligen"),
        "buss_und_bettag": (_buss_und_bettag(year), "Buß- und Bettag"),
    }
    for key, lands in _DE_EXTRA.items():
        if region in lands:
            d, name = days[key]
            out.append(Holiday(d, name, region=region))
    for d, name, lands in _DE_ONCE:
        if d.year == year and region in lands:
            out.append(Holiday(d, name, region=region))
    return out


def for_year(year: int, country: str, region: Optional[str] = None) -> list[Holiday]:
    """The holidays of one year, sorted by date. A region of another
    country is ignored (an AT business with a DE region set by mistake gets
    the Austrian national days only)."""
    if not (MIN_YEAR <= year <= MAX_YEAR):
        raise ValueError(f"year out of range: {year}")
    country = (country or "AT").upper()
    if country not in COUNTRIES:
        country = "AT"
    if region_country(region) != country:
        region = None
    days = _de(year, region) if country == "DE" else _at(year, region)
    return sorted(days, key=lambda h: (h.day, not h.statutory, h.name))


def between(start: date, end: date, country: str,
            region: Optional[str] = None) -> list[Holiday]:
    """Holidays with start <= day <= end."""
    if end < start:
        return []
    out: list[Holiday] = []
    for y in range(start.year, end.year + 1):
        out.extend(h for h in for_year(y, country, region) if start <= h.day <= end)
    return out


def names_by_day(items: Iterable[Holiday]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for h in items:
        out.setdefault(h.day.isoformat(), []).append(h.name)
    return out
