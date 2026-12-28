"""cov-11: the pooled, anonymised price index (migration 086).

Aggregation must match PostgreSQL's percentile_cont, never produce a cell with
fewer than five quotes or three businesses, count one vote per quote and key,
take the uplift and discounts out, read only opted-in businesses, and hold no
column that names a business, a customer or a document.
"""
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import estimator, price_index as PI  # noqa: E402

NOW = datetime(2026, 12, 20, tzinfo=timezone.utc)
MIGRATION = (Path(__file__).resolve().parent.parent / "db" / "migrations"
             / "086_price_index.sql").read_text()


def _job_key():
    """A real job-scoped rate key with a labour unit."""
    for key, e in estimator.rate_key_index().items():
        if e["job"] and not key.endswith(".material") and not estimator.never_learned(key):
            return key, e
    raise AssertionError("no job-scoped key")


KEY, ENTRY = _job_key()


def _row(pro, quote, price, *, uplift=1.0, postcode="1100", country="AT", days=10,
         unit=None, key=KEY, line_discount=0, quote_discount=0):
    return {"pro_id": pro, "quote_id": quote, "rate_key": key,
            "unit": unit or ENTRY["unit"], "unit_price": price, "uplift": uplift,
            "line_discount": line_discount, "quote_discount": quote_discount,
            "country": country, "postcode": postcode, "job_key": None,
            "accepted_at": NOW - timedelta(days=days)}


def _cells(rows):
    return PI.aggregate([s for s in (PI.sample_of(r) for r in rows) if s], now=NOW)


def _cell(cells, region="*", period=PI.ROLLING):
    return next((c for c in cells if c["region"] == region and c["period"] == period), None)


def test_percentile_matches_percentile_cont():
    xs = [10, 20, 30, 40, 50]
    assert PI.percentile(xs, 0.25) == 20 and PI.percentile(xs, 0.5) == 30
    assert PI.percentile([1, 2, 3, 4], 0.25) == 1.75   # percentile_cont: 1.75
    assert PI.percentile([1, 2, 3, 4], 0.75) == 3.25
    assert PI.percentile([7], 0.5) == 7


def test_aggregation_values_regions_and_periods():
    rows = [_row(f"p{i % 3}", f"q{i}", 40 + i * 2) for i in range(6)]
    cells = _cells(rows)
    c = _cell(cells)
    assert c["n"] == 6 and c["businesses"] == 3
    vals = [40 + i * 2 for i in range(6)]
    assert c["median"] == round(PI.percentile(vals, .5), 2) == 45.0
    assert c["p25"] == 42.5 and c["p75"] == 47.5
    assert c["job_key"] == ENTRY["job"] and c["rate_key"] == KEY
    assert c["unit"] == estimator.norm_unit(ENTRY["unit"]) and c["country"] == "AT"
    # PLZ-2 region and the quarter exist next to the country / 12-month cell.
    assert _cell(cells, region="11")["n"] == 6
    assert _cell(cells, period="2026Q4")["n"] == 6


def test_uplift_and_discounts_are_taken_out():
    rows = [_row(f"p{i % 3}", f"q{i}", 60.0, uplift=1.2, line_discount=10,
                 quote_discount=0) for i in range(5)]
    c = _cell(_cells(rows))
    assert c["median"] == 45.0      # 60 x 0.9 / 1.2


def test_cells_below_five_quotes_are_never_produced():
    rows = [_row(f"p{i}", f"q{i}", 50) for i in range(4)]
    assert _cells(rows) == []
    # A fifth vote from the same quote does not count twice.
    assert _cells(rows + [_row("p0", "q0", 50)]) == []
    assert _cell(_cells(rows + [_row("p4", "q4", 50)]))["n"] == 5


def test_cells_from_fewer_than_three_businesses_are_never_produced():
    rows = [_row(f"p{i % 2}", f"q{i}", 50) for i in range(8)]
    assert _cells(rows) == []


def test_region_cell_suppressed_while_country_cell_survives():
    rows = [_row(f"p{i % 3}", f"q{i}", 50, postcode="1100" if i < 3 else "8010")
            for i in range(6)]
    cells = _cells(rows)
    assert _cell(cells)["n"] == 6
    assert _cell(cells, region="11") is None and _cell(cells, region="80") is None


def test_old_quotes_leave_the_rolling_window():
    rows = [_row(f"p{i % 3}", f"q{i}", 50, days=400) for i in range(5)]
    cells = _cells(rows)
    assert _cell(cells) is None
    assert any(c["period"].endswith(tuple("1234")) for c in cells)


def test_lines_that_may_not_vote_are_skipped():
    assert PI.sample_of(_row("p", "q", 50, uplift=None)) is None
    assert PI.sample_of(_row("p", "q", 50, unit="xyz")) is None
    assert PI.sample_of(_row("p", "q", 50, key="maler.mindesteinsatz")) is None
    assert PI.sample_of(_row("p", "q", 50, key="container.7m3")) is None
    assert PI.sample_of(_row("p", "q", 50, key="maler.handgetippt")) is None
    assert PI.sample_of(_row("p", "q", 50, country="CH")) is None
    # The trade-wide Stundensatz pools across the trade's jobs.
    s = PI.sample_of(_row("p", "q", 60, key="maler.stundensatz", unit="h"))
    assert s and s["job_key"] == PI.TRADE_WIDE_JOB


def test_region_of():
    assert PI.region_of("1100") == "11" and PI.region_of("D-80331") == "80"
    assert PI.region_of("") is None and PI.region_of("12") is None
    assert PI.region_of(None) is None


def test_pick_prefers_region_and_drops_small_cells():
    rows = [{"rate_key": "a", "unit": "m2", "region": "*", "n": 9, "businesses": 4,
             "p25": 1, "median": 2, "p75": 3},
            {"rate_key": "a", "unit": "m2", "region": "11", "n": 5, "businesses": 3,
             "p25": 4, "median": 5, "p75": 6},
            {"rate_key": "b", "unit": "m2", "region": "*", "n": 4, "businesses": 3,
             "p25": 1, "median": 2, "p75": 3}]
    got = PI.pick(rows, "11")
    assert got["a"]["median"] == 5 and got["a"]["region"] == "11"
    assert "b" not in got
    assert PI.pick(rows, "80")["a"]["region"] is None


def test_only_opted_in_accepted_quotes_are_read():
    sql = " ".join(PI.SAMPLE_SQL.split())
    assert "p.price_index_opt_in" in sql
    assert "q.status = 'accepted'" in sql


def test_no_pii_columns():
    body = MIGRATION.split("create table if not exists price_index_cells", 1)[1].split(");", 1)[0]
    cols = [m.group(1) for m in re.finditer(r"^\s+([a-z_0-9]+)\s+(?:text|int|numeric|timestamptz)",
                                            body, re.M)]
    assert tuple(cols) == PI.CELL_COLUMNS
    for bad in ("pro", "business_id", "customer", "quote", "job_id", "email", "name",
                "address", "postal", "postcode", "city", "phone", "user"):
        assert not any(c == bad or c.startswith(bad + "_") or c.endswith("_" + bad)
                       for c in cols), bad
    assert "check (n >= 5)" in MIGRATION and "check (businesses >= 3)" in MIGRATION
    for c in PI.aggregate([s for s in (PI.sample_of(_row(f"p{i % 3}", f"q{i}", 50))
                                       for i in range(5)) if s], now=NOW):
        assert set(c) == set(PI.CELL_COLUMNS) - {"computed_at"}
    assert "default false" in MIGRATION
