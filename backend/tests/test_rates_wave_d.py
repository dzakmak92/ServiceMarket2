"""Catalogue Wave D, rates: dated constants (E27/rates-15), the region factor
(rates-06), DE bands from DE sources (int-08) and the gross export (E18)."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services import catalogue_export as X  # noqa: E402
from services import estimator as E  # noqa: E402
from services import region as R  # noqa: E402

CAT = E.catalogue()
TABLES = ("hourly_rates", "hourly_notdienst", "notdienst_factors", "min_callout_net",
          "container_fee", "disposal_per_tonne")


# ── E27: every rate constant dated, sourced or marked unsourced ──────────

def _leaves(table, meta):
    for c, row in table.items():
        if isinstance(row, dict):
            for k, v in row.items():
                yield f"{c}.{k}", v, meta[c][k]
        else:
            yield c, row, meta[c]


@pytest.mark.parametrize("name", TABLES)
def test_every_constant_has_a_dated_entry_with_the_same_value(name):
    meta = CAT["rate_meta"][name]
    for key, value, m in _leaves(CAT[name], meta):
        assert m["value"] == value, f"{name}.{key}: meta value drifted"
        assert m["vat"] == "net", f"{name}.{key}"
        assert set(m) >= {"value", "as_of", "source_url", "vat", "region", "sourced"}
        if m["sourced"]:
            assert m["source_url"].startswith("https://") and m["as_of"], f"{name}.{key}"
            assert re.match(r"^\d{4}(-\d{2})?(-\d{2})?$", m["as_of"]), m["as_of"]
        else:
            assert m["source_url"] is None and m["as_of"] is None, f"{name}.{key}"


def test_the_sourced_rows_are_the_ones_the_schema_comments_cite():
    h = CAT["rate_meta"]["hourly_rates"]
    assert h["AT"]["maler"]["source"].startswith("AK Wien") and h["AT"]["maler"]["region"] == "AT-9"
    assert "werkflow" in h["AT"]["elektrik"]["source_url"]
    assert "jveg" in h["DE"]["gutachter"]["source_url"]
    # Model values say so rather than borrow a source.
    assert not h["AT"]["fliesen"]["sourced"] and not h["DE"]["elektrik"]["sourced"]
    # An Austrian page is not a German source.
    assert not h["DE"]["garten_pflege"]["sourced"]
    assert CAT["rate_meta"]["notdienst_anfahrt_net"]["AT"]["sourced"]


def test_reexport_reproduces_the_committed_catalogue(tmp_path, monkeypatch):
    """export.py writes the shipped file; running it must not change a byte."""
    import subprocess
    dest = ROOT / "data" / "estimation_catalogue.json"
    before = dest.read_bytes()
    subprocess.run([sys.executable, "export.py"], cwd=ROOT / "tools" / "catalogue",
                   env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin"},
                   check=True, capture_output=True)
    after = dest.read_bytes()
    if after != before:
        dest.write_bytes(before)
    assert after == before


# ── rates-06: region factor ──────────────────────────────────────────────

@pytest.mark.parametrize("plz,key", [
    ("1010", "AT-9"), ("1100", "AT-9"), ("1300", "AT-3"), ("2700", "AT-3"), ("3100", "AT-3"),
    ("4020", "AT-4"), ("5020", "AT-5"), ("5202", "AT-5"), ("5280", "AT-4"), ("6020", "AT-7"),
    ("6850", "AT-8"), ("6900", "AT-8"), ("7000", "AT-1"), ("8010", "AT-6"), ("9020", "AT-2"),
    ("9900", "AT-7"), ("A-1100", "AT-9"), (" 1100 ", "AT-9"),
])
def test_austrian_postcodes_map_to_their_bundesland(plz, key):
    assert R.region_for("AT", plz) == key


def test_postcodes_of_the_other_country_or_garbage_give_no_region():
    assert R.region_for("AT", "80331") is None
    assert R.region_for("DE", "1100") is None
    assert R.region_for("AT", None) is None and R.region_for("AT", "abc") is None
    assert R.region_for("DE", "80331") == "DE-8"


def test_factors_are_werkflows_and_germany_has_none():
    f = CAT["region_factors"]["factors"]
    assert {k: v["factor"] for k, v in f["AT"].items()} == {
        "AT-9": 1.12, "AT-8": 1.09, "AT-5": 1.04, "AT-4": 1.0, "AT-6": 1.0,
        "AT-2": 0.98, "AT-7": 0.98, "AT-3": 0.95, "AT-1": 0.95}
    assert f["DE"] == {}
    assert CAT["region_factors"]["source"]["AT"]["url"] == "https://werkflow.at/elektriker-kosten"
    assert all(R.factor(CAT, "DE", f"DE-{d}", "maler") == 1.0 for d in range(10))


def test_no_region_prices_exactly_as_before():
    for j in E.catalogue()["jobs"][:40]:
        q = E.app_open_qty(j)
        for c in ("AT", "DE"):
            a = E.estimate(j["key"], {"qty": q}, country=c)
            b = E.estimate(j["key"], {"qty": q}, country=c, region=None)
            assert a["lines"] == b["lines"] and a["region_factor"] == 1.0


def test_wien_scales_the_catalogue_rate_and_nothing_else():
    base = E.estimate("elektrik.steckdose", {"qty": 3}, country="AT")
    wien = E.estimate("elektrik.steckdose", {"qty": 3}, country="AT", region="AT-9")
    assert wien["region"] == "AT-9" and wien["region_factor"] == 1.12
    assert wien["hourly_mid"] == pytest.approx(base["hourly_mid"] * 1.12, abs=0.01)
    assert wien["material"] == base["material"] and wien["disposal"] == base["disposal"]
    for a, b in zip(base["lines"], wien["lines"]):
        if a["unit"] == "h" or a["kind"] == "labor":
            assert b["unit_price"] >= a["unit_price"]
        else:
            assert b["unit_price"] == a["unit_price"], a["description"]


def test_the_pros_own_rate_is_never_scaled():
    own = E.estimate("elektrik.steckdose", {"qty": 3}, country="AT", hourly=(90, 90))
    own_w = E.estimate("elektrik.steckdose", {"qty": 3}, country="AT", hourly=(90, 90),
                       region="AT-9")
    assert own_w["region_factor"] == 1.0 and own_w["lines_net"] == own["lines_net"]


def test_a_region_of_another_country_or_a_regulated_tariff_is_not_scaled():
    de = E.estimate("maler.innenanstrich", {"qty": 50}, country="DE", region="AT-9")
    assert de["region"] is None and de["region_factor"] == 1.0
    kehr = [j for j in E.catalogue()["jobs"] if E.rate_trade(j) == "rauchfangkehrer"]
    for j in kehr:
        q = E.app_open_qty(j)
        a = E.estimate(j["key"], {"qty": q}, country="AT")
        b = E.estimate(j["key"], {"qty": q}, country="AT", region="AT-9")
        assert b["region_factor"] == 1.0 and a["lines_net"] == b["lines_net"]


def test_market_rates_for_the_card():
    m = E.market_rates("AT", "AT-9")
    assert m["region_label"] == "Wien"
    el = m["rates"]["elektrik"]
    assert el["band"] == [76.16, 128.8] and el["national"] == [68, 115]
    assert el["sourced"] and el["as_of"] == "2026" and el["vat"] == "net"
    assert m["rates"]["rauchfangkehrer"]["factor"] == 1.0
    n = E.market_rates("AT")
    assert n["region"] is None and n["rates"]["maler"]["band"] == [52, 72]


# ── int-08: DE bands from DE sources ─────────────────────────────────────

import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "wave_d_de_bands", ROOT / "tools" / "catalogue" / "de_bands.py")
de_bands = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(de_bands)

SRC_KEYS = {"url", "figure", "unit", "as_of", "vat", "country"}

_spec_fit = importlib.util.spec_from_file_location(
    "wave_e_de_fit", ROOT / "tools" / "catalogue" / "de_fit.py")
sys.path.insert(0, str(ROOT / "tools" / "catalogue"))
_de_fit = importlib.util.module_from_spec(_spec_fit)
_spec_fit.loader.exec_module(_de_fit)
_P05_REFIT = {r["job"]: r["bands"]["DE"]["old"] for r in _de_fit.FITS
              if "DE" in (r.get("bands") or {}) and r["job"] in de_bands.DE_BANDS}


@pytest.mark.parametrize("key", sorted(de_bands.DE_BANDS))
def test_de_band_is_the_derived_one_and_the_default_lands_in_it(key):
    row = de_bands.DE_BANDS[key]
    job = E.get_job(key)
    band = job["market_band_de"]
    if key == "maler.fassade":
        # Wave E P06 (maler-01): the scaffold is in the default price now;
        # the derived band is the one of the answer without it.
        band = job["band_by_answer"]["geruest"]["bauseits"]["DE"]
    if key in _P05_REFIT:
        # Wave E P05 (de_fit.py) re-fitted this band from the indexed page;
        # the de_bands band is the one it replaced (its `old`).
        band = _P05_REFIT[key]
    assert list(band) == list(row["band"])
    for s in row["sources"]:
        assert s in job["sources"] and set(s) == SRC_KEYS and s["country"] == "DE"
    assert E.band_check(key, "DE")["ok"]


def test_de_band_derivation_rule():
    """VAT unknown: low end read as gross, high end as net; gross /1.19."""
    tuer = de_bands.DE_BANDS["maler.tuer_lackieren"]["band"]
    assert tuer == (round(170 / 1.19), 250)
    markise = de_bands.DE_BANDS["montage.markise"]["band"]
    assert markise == (round(300 / 1.19), round(800 / 1.19))


# ── E18: gross export ────────────────────────────────────────────────────

def test_gross_export_covers_every_job_with_the_countrys_vat():
    d = X.gross_bands()
    assert d["vat_included"] and len(d["jobs"]) == len(E.catalogue()["jobs"])
    by = {j["key"]: j for j in d["jobs"]}
    at = by["maler.innenanstrich"]["countries"]["AT"]
    assert at["vat"]["rate"] == 20.0 and at["band_gross"] == [round(7 * 1.2, 2), round(15 * 1.2, 2)]
    de = by["maler.innenanstrich"]["countries"]["DE"]
    assert de["vat"]["rate"] == 19.0 and de["band_gross"] == [8.33, 17.85]
    # The newest German page for this band (sources.py: aroundhome
    # Innenanstrich, 09/2026), as the catalogue's band_as_of says.
    assert de["as_of"] == "2026-09" and de["country_sourced"]
    assert de["as_of"] == next(j for j in E.jobs() if j["key"] == "maler.innenanstrich")["band_as_of"]["DE"]


def test_german_pv_is_exported_at_zero_vat_up_to_30_kwp():
    pv = next(j for j in X.gross_bands()["jobs"] if j["key"] == "solar.pv_dach")
    de, at = pv["countries"]["DE"], pv["countries"]["AT"]
    assert de["vat"]["rate"] == 0.0 and de["vat"]["up_to_qty"] == 30.0
    assert de["band_gross"] == de["band_net"]
    assert at["vat"]["rate"] == 20.0


def test_a_country_without_a_source_is_never_better_than_low():
    for j in X.gross_bands()["jobs"]:
        for c, v in j["countries"].items():
            if not v["country_sourced"]:
                assert v["confidence"] == "low", (j["key"], c)
            assert v["band_gross"][0] <= v["band_gross"][1]
            json.dumps(v)


def test_source_country_reading():
    assert X._source_country("meister-job Markise anbringen (09/2026, brutto)") == "DE"
    assert X._source_country("daibau.at/baukostenrechner/maler") == "AT"
    assert X._source_country({"country": "AT+DE"}) == "AT+DE"
    assert X._source_as_of("aroundhome.de/x (04.12.2026, DE)") == "2026-12-04"
    assert X._source_as_of("fixbuddy (Preise 06/2026, USt)") == "2026-06"
