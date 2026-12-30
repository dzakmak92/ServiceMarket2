"""Public holidays (services/holidays.py) for 2026 to 2028 against known dates."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import holidays as hol  # noqa: E402


def days(year, country, region=None):
    return {h.day: h for h in hol.for_year(year, country, region)}


@pytest.mark.parametrize("year,easter", [
    (2024, date(2024, 3, 31)), (2025, date(2025, 4, 20)), (2026, date(2026, 4, 5)),
    (2027, date(2027, 3, 28)), (2028, date(2028, 4, 16)), (2038, date(2038, 4, 25)),
    (2285, date(2285, 3, 22)),
])
def test_easter(year, easter):
    assert hol.easter_sunday(year) == easter


# Movable days, AT and DE, from published calendars.
MOVABLE = {
    2026: {"Ostermontag": date(2026, 4, 6), "Christi Himmelfahrt": date(2026, 5, 14),
           "Pfingstmontag": date(2026, 5, 25), "Fronleichnam": date(2026, 6, 4),
           "Karfreitag": date(2026, 4, 3), "Buß- und Bettag": date(2026, 11, 18)},
    2027: {"Ostermontag": date(2027, 3, 29), "Christi Himmelfahrt": date(2027, 5, 6),
           "Pfingstmontag": date(2027, 5, 17), "Fronleichnam": date(2027, 5, 27),
           "Karfreitag": date(2027, 3, 26), "Buß- und Bettag": date(2027, 11, 17)},
    2028: {"Ostermontag": date(2028, 4, 17), "Christi Himmelfahrt": date(2028, 5, 25),
           "Pfingstmontag": date(2028, 6, 5), "Fronleichnam": date(2028, 6, 15),
           "Karfreitag": date(2028, 4, 14), "Buß- und Bettag": date(2028, 11, 22)},
}


@pytest.mark.parametrize("year", [2026, 2027, 2028])
def test_austria_national(year):
    got = days(year, "AT")
    assert len(got) == 13
    m = MOVABLE[year]
    for name in ("Ostermontag", "Christi Himmelfahrt", "Pfingstmontag", "Fronleichnam"):
        assert got[m[name]].name == name
    fixed = {(1, 1): "Neujahr", (1, 6): "Heilige Drei Könige", (5, 1): "Staatsfeiertag",
             (8, 15): "Mariä Himmelfahrt", (10, 26): "Nationalfeiertag", (11, 1): "Allerheiligen",
             (12, 8): "Mariä Empfängnis", (12, 25): "Christtag", (12, 26): "Stefanitag"}
    for (mo, d), name in fixed.items():
        assert got[date(year, mo, d)].name == name
    assert m["Karfreitag"] not in got           # not a holiday in Austria since 2019
    assert all(h.statutory and h.region is None for h in got.values())


@pytest.mark.parametrize("year", [2026, 2027, 2028])
def test_germany_national(year):
    got = days(year, "DE")
    m = MOVABLE[year]
    assert len(got) == 9
    assert {h.name for h in got.values()} == {
        "Neujahr", "Karfreitag", "Ostermontag", "Tag der Arbeit", "Christi Himmelfahrt",
        "Pfingstmontag", "Tag der Deutschen Einheit", "1. Weihnachtstag", "2. Weihnachtstag"}
    assert got[m["Karfreitag"]].name == "Karfreitag"
    assert got[date(year, 10, 3)].name == "Tag der Deutschen Einheit"
    assert m["Fronleichnam"] not in got


@pytest.mark.parametrize("region,extra", [
    ("DE-BY", {"Heilige Drei Könige", "Fronleichnam", "Allerheiligen"}),
    ("DE-BW", {"Heilige Drei Könige", "Fronleichnam", "Allerheiligen"}),
    ("DE-ST", {"Heilige Drei Könige", "Reformationstag"}),
    ("DE-BE", {"Internationaler Frauentag"}),
    ("DE-MV", {"Internationaler Frauentag", "Reformationstag"}),
    ("DE-HE", {"Fronleichnam"}),
    ("DE-NW", {"Fronleichnam", "Allerheiligen"}),
    ("DE-RP", {"Fronleichnam", "Allerheiligen"}),
    ("DE-SL", {"Fronleichnam", "Mariä Himmelfahrt", "Allerheiligen"}),
    ("DE-SN", {"Reformationstag", "Buß- und Bettag"}),
    ("DE-TH", {"Weltkindertag", "Reformationstag"}),
    ("DE-BB", {"Reformationstag"}), ("DE-HB", {"Reformationstag"}),
    ("DE-HH", {"Reformationstag"}), ("DE-NI", {"Reformationstag"}),
    ("DE-SH", {"Reformationstag"}),
])
def test_german_laender(region, extra):
    for year in (2026, 2027, 2028):
        once = {"75. Jahrestag des Volksaufstandes in der DDR"} if (region, year) == ("DE-BE", 2028) else set()
        got = hol.for_year(year, "DE", region)
        names = {h.name for h in got if h.region == region}
        assert names == extra | once, (region, year, names)
        assert len(got) == 9 + len(extra | once)


def test_berlin_one_off_days():
    assert days(2025, "DE", "DE-BE")[date(2025, 5, 8)].name.startswith("Tag der Befreiung")
    assert days(2028, "DE", "DE-BE")[date(2028, 6, 17)].region == "DE-BE"
    assert date(2028, 6, 17) not in days(2028, "DE", "DE-BB")
    assert date(2028, 6, 17) not in days(2028, "DE")
    assert date(2026, 6, 17) not in days(2026, "DE", "DE-BE")
    assert date(2029, 5, 8) not in days(2029, "DE", "DE-BE")


def test_german_land_dates_2026_2028():
    assert days(2026, "DE", "DE-SN")[date(2026, 11, 18)].name == "Buß- und Bettag"
    assert days(2027, "DE", "DE-SN")[date(2027, 11, 17)].name == "Buß- und Bettag"
    assert days(2028, "DE", "DE-SN")[date(2028, 11, 22)].name == "Buß- und Bettag"
    for y in (2026, 2027, 2028):
        assert days(y, "DE", "DE-BY")[MOVABLE[y]["Fronleichnam"]].name == "Fronleichnam"
        assert days(y, "DE", "DE-TH")[date(y, 9, 20)].name == "Weltkindertag"
        assert days(y, "DE", "DE-BE")[date(y, 3, 8)].name == "Internationaler Frauentag"


def test_buss_und_bettag_is_a_wednesday_between_16_and_22_november():
    for y in range(2000, 2060):
        d = hol._buss_und_bettag(y)
        assert d.weekday() == 2 and 16 <= d.day <= 22 and d.month == 11


def test_austrian_bundesland_adds_observed_days_not_statutory():
    got = hol.for_year(2026, "AT", "AT-9")
    extra = [h for h in got if h.region == "AT-9"]
    assert [(h.day, h.name, h.statutory) for h in extra] == [
        (date(2026, 11, 15), "Landespatron Hl. Leopold", False)]
    assert len([h for h in got if h.statutory]) == 13
    k = [h.name for h in hol.for_year(2027, "AT", "AT-2") if h.region]
    assert k == ["Landespatron Hl. Josef", "Tag der Volksabstimmung"]


def test_region_of_other_country_is_ignored():
    assert hol.for_year(2026, "AT", "DE-BY") == hol.for_year(2026, "AT")
    assert hol.for_year(2026, "DE", "AT-9") == hol.for_year(2026, "DE")
    assert hol.for_year(2026, "DE", "XX") == hol.for_year(2026, "DE")


def test_between_spans_years_and_is_inclusive():
    got = hol.between(date(2026, 12, 25), date(2027, 1, 6), "AT")
    assert [h.day for h in got] == [date(2026, 12, 25), date(2026, 12, 26),
                                    date(2027, 1, 1), date(2027, 1, 6)]
    assert hol.between(date(2027, 1, 2), date(2027, 1, 1), "AT") == []


def test_sorted_and_serialisable():
    got = hol.for_year(2028, "DE", "DE-BY")
    assert [h.day for h in got] == sorted(h.day for h in got)
    d = got[0].as_dict()
    assert d == {"date": "2028-01-01", "name": "Neujahr", "region": None, "statutory": True}


def test_year_range():
    with pytest.raises(ValueError):
        hol.for_year(1800, "AT")
