"""The website minutes month maths (services/site_minutes), without a database."""
from __future__ import annotations

import copy
import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services import site_minutes as sm  # noqa: E402

CATALOG = json.loads((ROOT / "data" / "owner_catalog.json").read_text(encoding="utf-8"))


def _item(cat: dict, key: str) -> dict:
    return next(i for g in cat["groups"] for i in g.get("items", []) if i["key"] == key)


def test_terms_come_from_the_catalogue_file():
    t = sm.terms_from_catalog(CATALOG)
    hourly = _item(CATALOG, "aenderung_stunde")
    assert t["problems"] == []
    assert t["allowance_minutes"] == 60
    assert "Minuten Änderungen pro Monat" in t["allowance_text"]
    assert t["hourly_price"] == Decimal(str(hourly["price"])).quantize(Decimal("0.01"))
    assert t["unit"] == hourly["unit"] and t["term"] == hourly["term"]


def test_problems_instead_of_a_guess():
    cat = copy.deepcopy(CATALOG)
    _item(cat, "aenderung_stunde")["price"] = None
    t = sm.terms_from_catalog(cat)
    assert "no_price" in t["problems"] and t["hourly_price"] is None
    s = sm.month_summary([{"work_date": date(2027, 1, 5), "minutes": 90, "approved": True}], t)
    assert s["amount_net"] is None and s["billable_minutes"] == 30

    cat = copy.deepcopy(CATALOG)
    for g in cat["groups"]:
        g["items"] = [i for i in g.get("items", []) if i["key"] != "aenderung_stunde"]
    assert "no_hourly_item" in sm.terms_from_catalog(cat)["problems"]

    cat = copy.deepcopy(CATALOG)
    w = _item(cat, "website")
    w["includes"] = [x for x in w["includes"] if "Minuten" not in str(x)]
    t = sm.terms_from_catalog(cat)
    # The hourly item's own name still says how many minutes are included.
    assert t["allowance_minutes"] == 60 and "no_allowance" not in t["problems"]
    _item(cat, "aenderung_stunde")["name"] = "Website-Änderungen"
    assert "no_allowance" in sm.terms_from_catalog(cat)["problems"]

    cat = copy.deepcopy(CATALOG)
    _item(cat, "aenderung_stunde")["unit"] = "pauschal"
    assert "unit_not_hourly" in sm.terms_from_catalog(cat)["problems"]


def _terms(allowance=30, price="70"):
    return {"allowance_minutes": allowance, "hourly_price": Decimal(price), "unit": "pro Stunde netto",
            "term": "t", "problems": []}


def e(day, minutes, approved=False, n=0):
    return {"id": f"e{day}-{n}", "work_date": date(2027, 1, day), "minutes": minutes,
            "approved": approved, "created_at": f"2027-01-{day:02d}T0{n}:00"}


def test_allowance_first_in_date_order_and_split():
    s = sm.month_summary([e(9, 30, True), e(2, 15), e(5, 30, True)], _terms())
    assert [x["id"] for x in s["entries"]] == ["e2-0", "e5-0", "e9-0"]
    assert [x["included_minutes"] for x in s["entries"]] == [15, 15, 0]
    assert [x["billable_minutes"] for x in s["entries"]] == [0, 15, 30]
    assert s["included_minutes"] == 30 and s["total_minutes"] == 75
    assert s["billable_minutes"] == 45
    assert s["amount_net"] == Decimal("52.50")


def test_unapproved_work_is_flagged_not_billed():
    s = sm.month_summary([e(1, 30), e(2, 45), e(3, 15, True)], _terms())
    states = [x["state"] for x in s["entries"]]
    assert states == ["included", "needs_approval", "billable"]
    assert s["unapproved_minutes"] == 45 and s["needs_approval"] == 1
    assert s["billable_minutes"] == 15 and s["amount_net"] == Decimal("17.50")


def test_within_the_allowance_nothing_is_billed():
    s = sm.month_summary([e(1, 15), e(2, 15)], _terms())
    assert s["billable_minutes"] == 0 and s["amount_net"] == Decimal("0.00")
    assert all(x["state"] == "included" for x in s["entries"])
    empty = sm.month_summary([], _terms())
    assert empty["total_minutes"] == 0 and empty["included_minutes"] == 0


def test_rounding_up_to_15_minute_steps():
    # An allowance that is not a multiple of 15 leaves a remainder: rounded up.
    s = sm.month_summary([e(1, 60, True)], _terms(allowance=20, price="80"))
    assert s["billable_minutes_raw"] == 40 and s["billable_minutes"] == 45
    assert s["amount_net"] == Decimal("60.00")
    assert sm.round_up(1) == 15 and sm.round_up(15) == 15 and sm.round_up(16) == 30 and sm.round_up(0) == 0


def test_months():
    assert sm.parse_month("2027-01") == date(2027, 1, 1)
    for bad in ("2027-13", "2027-1", "27-01", "", "2027-01-01", "x"):
        assert sm.parse_month(bad) is None
    assert sm.month_key(date(2027, 3, 31)) == "2027-03"

