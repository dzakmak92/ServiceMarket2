"""Wave E P05-data-de-fit: the German (and Austrian residual) price fits,
the building price index and the stale-source warning.

`tools/catalogue/de_fit.py` is an override layer over the finished build;
these tests hold every row of it to its sources, at the app's opening
quantity, through the estimator the app prices with."""
import json
import os
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools", "catalogue"))

from services import estimator as E  # noqa: E402
from services import region as region_mod  # noqa: E402
import de_fit  # noqa: E402
import price_index as PI  # noqa: E402
from schema import JobType, Operation  # noqa: E402

CAT = json.load(open(os.path.join(ROOT, "data", "estimation_catalogue.json")))


def _countries(row):
    return sorted(set(row.get("hours_factor") or {}) | set(row.get("bands") or {})
                  | set(row.get("source_mid") or {}))


CASES = [(r["job"], c) for r in de_fit.FITS for c in _countries(r)]


def _row(key):
    return next(r for r in de_fit.FITS if r["job"] == key)


def _default(key, country, answers=None):
    job = E.get_job(key)
    qty = E.app_open_qty(job)
    r = E.estimate(key, {"qty": qty, **(answers or {})}, country=country)
    return r, r["lines_net_before_minimum"] / qty


# ── the fits ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("key,country", CASES)
def test_default_lies_within_20_percent_of_the_source_mid(key, country):
    _, value = _default(key, country)
    mid = de_fit.source_mid(_row(key), country, _GenJob(key))
    assert abs(value - mid) <= 0.20 * mid, (key, country, round(value, 2), mid)


@pytest.mark.parametrize("key,country", CASES)
def test_default_in_band_and_range_top_within_band_top_plus_15_percent(key, country):
    r, value = _default(key, country)
    band = E.net_band(E.get_job(key), country)
    assert band and band[0] <= value <= band[1], (key, country, value, band)
    assert r["per_unit"][1] <= band[1] * 1.15, (key, country, r["per_unit"], band)


@pytest.mark.parametrize("key,country", [(r["job"], c) for r in de_fit.FITS
                                         for c in (r.get("bands") or {})])
def test_exported_band_is_the_rule_band_of_the_indexed_figures(key, country):
    entry = _row(key)["bands"][country]
    want = tuple(entry["band"]) if "band" in entry else de_fit.rule_band(
        entry["figures"], country, entry.get("nd", 0))
    have = E.get_job(key)["market_band_at" if country == "AT" else "market_band_de"]
    assert tuple(have) == want


@pytest.mark.parametrize("key,country", [(r["job"], c) for r in de_fit.FITS
                                         for c in (r.get("hours_factor") or {})])
def test_hours_factor_only_for_the_country_it_names(key, country):
    job = E.get_job(key)
    assert job["hours_factor"] == _row(key)["hours_factor"]
    other = "DE" if country == "AT" else "AT"
    if other not in _row(key)["hours_factor"]:
        assert E.hours_factor(job, other) == 1.0


def test_answer_bands_hold():
    for r in de_fit.FITS:
        for qk, rows in (r.get("band_by_answer") or {}).items():
            for answer, per in rows.items():
                for c in per:
                    bc = E.band_check(r["job"], c, {qk: answer})
                    assert bc and bc["ok"], (r["job"], c, qk, answer, bc)


def test_floors_the_scope_asks_for():
    for key, country, floor, why in de_fit.FLOORS:
        _, value = _default(key, country)
        assert value >= floor, (why, value)


# ── named numbers from the pages ─────────────────────────────────────────

def test_tueroeffnung_on_the_ak_wien_cells():
    # AK Wien Handwerkerkosten 2026, Aufsperrdienst eigener Bezirk, Ø gross / 1.2.
    cells = [({}, 133.22), ({"zeit": "abend"}, 173.66), ({"zeit": "nacht_sonntag"}, 192.06),
             ({"schloss": "abgesperrt"}, 209.35),
             ({"schloss": "abgesperrt", "zeit": "nacht_sonntag"}, 255.18)]
    for answers, gross in cells:
        net = gross / 1.2
        _, value = _default("schluessel.tueroeffnung", "AT", answers)
        tol = 0.05 if len(answers) > 1 else 0.01
        assert abs(value - net) <= tol * net, (answers, round(value, 2), round(net, 2))


def test_tueroeffnung_germany_keeps_its_default():
    assert _default("schluessel.tueroeffnung", "DE")[1] == pytest.approx(119.8, abs=0.01)


def test_elektro_notdienst_germany_on_adac():
    # ADAC (30.06.2026): werktags 150-250, abends/nachts 200-350, Wochenende/
    # Feiertag 250-450 per call incl. Anfahrt; VAT not stated -> low /1.19.
    reg = E.estimate("elektrik.stoerungssuche", {"zeit": "regulaer"}, country="DE")
    abend = E.estimate("elektrik.stoerungssuche", {"zeit": "abend"}, country="DE")
    nacht = E.estimate("elektrik.stoerungssuche", {"zeit": "nacht_sonntag"}, country="DE")
    assert 150 / 1.19 <= reg["lines_net_before_minimum"] <= 250
    assert 200 / 1.19 <= abend["lines_net_before_minimum"] <= 350
    assert 200 / 1.19 <= nacht["lines_net_before_minimum"] <= 450
    fee = next(o for o in E.get_job("elektrik.stoerungssuche")["operations"]
               if o["key"] == "notdienst_anfahrt")["fee_net"]
    assert fee["DE"] == [30, 80] and fee["AT"] == [70, 100]
    urls = {s["url"] for s in E.get_job("elektrik.stoerungssuche")["sources"]}
    assert de_fit.ALBOUSH not in urls and de_fit.ADAC_ELEKTRO in urls


def test_elektro_notdienst_austria_did_not_move():
    _, value = _default("elektrik.stoerungssuche", "AT")
    assert value == pytest.approx(266.9, abs=0.01)


def test_waermepumpe_de_band_is_net_and_holds_the_bki_mean():
    job = E.get_job("heizung.waermepumpe")
    assert job["market_band_de"] == [17000, 32000]
    lo, hi = job["market_band_de"]
    assert lo <= 23300 <= hi and lo <= 25300 <= hi
    vz = next(s for s in job["sources"] if s["url"] == de_fit.TEST_DE_WP)
    assert vz["vat"] == "unknown"
    assert any(s["url"] == de_fit.SH_HEIZUNG and s["vat"] == "net" and "23.300" in s["figure"]
               for s in job["sources"])


def test_verteiler_nur_fi_austria_on_elektroklar_default_unchanged():
    nur_fi = E.estimate("elektrik.verteiler_klein", {"vk_arbeit": "nur_fi"}, country="AT")
    assert 215 <= nur_fi["lines_net_before_minimum"] <= 325
    assert _default("elektrik.verteiler_klein", "AT")[1] == pytest.approx(461.03, abs=0.01)
    assert _default("elektrik.verteiler_klein", "DE")[1] == pytest.approx(443.8, abs=0.01)


def test_vertikutieren_de_band_spans_both_conflicting_pages():
    lo, hi = E.get_job("garten.vertikutieren")["market_band_de"]
    assert lo <= 0.30 and hi >= 2.00 / 1.19 - 0.01
    assert "DE" in _row("garten.vertikutieren")["conflicting"]


# ── loud failure when a target disappears ────────────────────────────────

def _fake(key, ops):
    return JobType(key=key, trade="x", label_de="x", unit="m2",
                   operations=[Operation(k, k, "m2", (0.1, 0.2)) for k in ops],
                   setup_hours=(0.5, 1.0), typical_size=(1, 2))


def test_a_missing_operation_fails_the_build():
    row = _row("fliesen.abdichtung")
    with pytest.raises(AssertionError, match="no operation"):
        de_fit._require(_fake("fliesen.abdichtung", ["vorbereiten", "abdichten", "mat"]), row)
    de_fit._require(_fake("fliesen.abdichtung", list(row["ops"])), row)


def test_a_missing_job_fails_the_build():
    with pytest.raises(AssertionError, match="no such job"):
        de_fit.apply([_fake("fliesen.abdichtung", ["vorbereiten"])])


# ── the building price index ─────────────────────────────────────────────

def test_index_matches_the_published_rates():
    de = PI.SERIES["DE"]
    assert de["2026-08"] / de["2025-08"] == pytest.approx(1.055, abs=0.0006)   # PM 9.10.2026
    assert de["2026-08"] / de["2026-05"] == pytest.approx(1.010, abs=0.0006)
    assert de["2026-02"] / de["2025-02"] == pytest.approx(1.033, abs=0.0006)   # PM 2026/04
    at = PI.SERIES["AT"]
    assert at["2026-08"] / at["2025-08"] == pytest.approx(1.046, abs=0.0006)   # BPI 2025 sheet


def test_index_factor_reads_the_quarter_in_force():
    assert PI.factor("DE", "2026-11-23") == 1.0
    assert PI.factor("DE", "2023-03-16") == pytest.approx(141.7 / 125.0)
    assert PI.factor("DE", "2026") == pytest.approx(141.7 / 140.3)     # June -> May
    assert PI.factor("AT+DE", "2026-02") == PI.factor("DE", "2026-02")
    assert PI.factor("DE", "2020-11") is None                          # before the series
    assert PI.factor("DE", "") is None
    assert PI.factor("AT", "2017") == pytest.approx(165.0 / 104.3)


def test_stale_sources_warn_but_do_not_fail():
    import harness
    j = _fake("x.y", ["a"])
    j.sources = [
        {"url": "https://a.example/", "figure": "1", "unit": "m2", "as_of": "2022-02",
         "vat": "net", "country": "DE"},
        {"url": "https://b.example/", "figure": "", "unit": "", "as_of": "",
         "vat": "unknown", "country": "AT"},
        {"url": "https://c.example/", "figure": "1", "unit": "m2", "as_of": "2026-06",
         "vat": "net", "country": "AT"}]
    out = harness.stale_sources([j], today="2026-12-24")
    assert len(out) == 2
    assert "a.example" in out[0] and "58 months" in out[0] and "x1.302" in out[0]
    assert "b.example" in out[1] and "no as_of" in out[1]
    assert harness.stale_sources not in harness.RULES.values()   # never a failure


# ── buyer_vu-16 option B ─────────────────────────────────────────────────

def test_region_note_for_germany_only():
    assert "nicht berücksichtigt" in E.estimate("maler.innenanstrich", {"qty": 20},
                                                 country="DE")["region_note"]
    assert E.estimate("maler.innenanstrich", {"qty": 20}, country="AT")["region_note"] is None
    assert region_mod.note(CAT, "AT") is None
    assert E.market_rates("DE")["region_note"]


# A generator-side stand-in carrying the exported bands, for `source_mid`
# (which reads `market_band_*` only when a row states neither).
class _GenJob:
    def __init__(self, key):
        j = E.get_job(key)
        self.market_band_at = j["market_band_at"]
        self.market_band_de = j["market_band_de"]
