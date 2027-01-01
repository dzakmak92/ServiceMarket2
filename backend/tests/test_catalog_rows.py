"""Article rows of a catalogue: what is refused, and what an article costs."""
import sys
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from repositories import catalogs, privacy  # noqa: E402
from services import catalog_rows as R  # noqa: E402
from services import plans, storage  # noqa: E402


@pytest.mark.parametrize("raw", [
    None, "x", {}, {"op": "u", "no": "", "n": "a"}, {"op": "z", "no": "1", "n": "a"},
    {"op": "u", "no": "1"}, {"op": "u", "no": "1" * 41, "n": "a"}, {"op": "u", "no": "1\x00", "n": "a"},
    {"op": "u", "no": "1", "n": "a", "lp": "12"}, {"op": "u", "no": "1", "n": "a", "lp": -1},
    {"op": "u", "no": "1", "n": "a", "lp": float("nan")}, {"op": "u", "no": "1", "n": "a", "lp": 1e12},
    {"op": "u", "no": "1", "n": "a", "f": 0}, {"op": "u", "no": "1", "n": "a", "f": 8.5}, {"op": "u", "no": "1", "n": "a", "pu": 0},
    {"op": "u", "no": "1", "n": "a", "pu": 1.5}, {"op": "u", "no": "1", "n": "a", "pm": 7},
    {"op": "u", "no": "1", "n": "a", "lp": True},
])
def test_unusable_rows_are_refused(raw):
    assert R.clean_row(raw) is None


def test_half_a_character_does_not_reach_the_database():
    r = R.clean_row({"op": "u", "no": "1", "n": "Lampe \ud83d", "lt": "\udca1 hell"})
    r["n"].encode(), r["lt"].encode()
    assert r["n"].strip() == "Lampe" and r["lt"].strip() == "hell"


def test_a_row_is_cut_and_cleaned():
    r = R.clean_row({"op": "u", "no": " 1 ", "n": "a\x01b" + "x" * 400, "lt": "z" * 9000, "lp": 1, "pm": 1})
    assert r["no"] == "1" and r["n"].startswith("a b") and len(r["n"]) == 300
    assert len(r["lt"]) == R.MAX_LONG_TEXT
    rows, refused = R.clean_rows([{"op": "u", "no": "1", "n": "a"}, {"op": "d", "no": "1"}, 5])
    assert [x["op"] for x in rows] == ["d"] and refused == 1


@pytest.mark.parametrize("a, ek, basis, pct", [
    ({"list_price": Decimal("3.40"), "price_unit": 100}, 0.034, "list", None),
    ({"list_price": 100, "net_price": 50, "own_pct": 40}, 50.0, "net", None),
    ({"list_price": 100, "factor": Decimal("0.6"), "own_pct": 10}, 60.0, "article", 40.0),
    ({"list_price": 100, "own_pct": 10, "file_factor": Decimal("0.5")}, 90.0, "own", 10.0),
    ({"list_price": 100, "own_pct": 0, "file_factor": Decimal("0.5")}, 100.0, "own", 0.0),
    ({"list_price": 100, "file_factor": Decimal("0.5")}, 50.0, "group", 50.0),
    ({"list_price": 100, "file_factor": Decimal("1.1")}, 110.0, "group", -10.0),
    ({}, None, "none", None),
    ({"on_request": True, "list_price": 5}, None, "request", None),
])
def test_purchase_price(a, ek, basis, pct):
    assert R.purchase_price(a) == {"ek": ek, "basis": basis, "discount_pct": pct}


def test_wildcards_in_a_search_are_characters():
    assert catalogs.like(r"50%_\x") == r"50\%\_\\x"


def test_a_batch_fits_the_request_limit():
    # The browser cuts a batch at 1.5 MB (frontend/src/datanorm/batches.js).
    assert storage.UPLOAD_BODY_LIMIT > 2 * 1_500_000


def test_export_names_the_catalogue_tables():
    sql = dict(privacy.EXPORT_BY_PRO)
    assert {"article_catalogs", "catalog_discounts", "catalog_imports"} <= set(sql)


def test_without_a_plan_only_deleting_works():
    assert plans.route_allowed_when_read_only("DELETE", "/api/catalogs/{catalog_id}")
    for m, p in (("POST", "/api/catalogs"), ("PATCH", "/api/catalogs/{catalog_id}"),
                 ("PUT", "/api/catalogs/{catalog_id}/discounts"), ("POST", "/api/catalogs/{catalog_id}/imports")):
        assert not plans.route_allowed_when_read_only(m, p)
