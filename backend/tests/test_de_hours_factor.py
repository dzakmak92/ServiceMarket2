"""German prices fitted to German sources with a per-country hours factor
(JobType.hours_factor), user decision of 24.12.2026."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "catalogue"))

from services import estimator  # noqa: E402

CAT = json.load(open(os.path.join(os.path.dirname(__file__), "..", "data",
                                  "estimation_catalogue.json")))
FITTED = {
    # job: (DE factor, DE default inside this sourced range)
    "elektrik.e_befund": (0.65, (100, 250)),
    "fliesen.grossformat": (0.82, (55, 80)),
    "fliesen.mosaik": (0.78, (60, 120)),
    # Wave E P06 (maler-01, geb-14): meister-job.de 5-9 EUR/m² incl. four weeks.
    "geruest.standard": (0.85, (5, 9)),
    # Dach audit: the same scaffold with a catching layer (meister-job.de
    # 7-14), and the gutter with its downpipes (clean-invoice.com).
    "geruest.dachfang": (0.85, (7, 14)),
    "dach.rinne": (1.2, (75, 199)),
    # Fliesen/Boden audit (test_catalogue_audit_fliesenboden.py).
    "fliesen.treppe": (0.72, (37.8, 75)),
    "fliesen.naturstein": (0.75, (40, 120)),
    "fliesen.fugen_sanieren": (1.30, (30, 70)),
    "estrich.sanieren": (0.80, (8.4, 25)),
    "boden.kork": (0.80, (8.4, 35)),
    # Service audit (test_catalogue_audit_service.py).
    "gutachter.energieausweis": (0.65, (252, 500)),
}
# Wave E P05-data-de-fit: the override layer's factors (tools/catalogue/
# de_fit.py; tests/test_de_fit.py checks each against its sources).
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools", "catalogue"))
import de_fit  # noqa: E402

# Garten audit: daibau's Austrian fence and felling prices sit far below the
# German ones, so Austria works with fewer hours (bands checked in
# tests/test_garten_catalogue.py).
# Montage audit: herold.at's Austrian piano prices (120-180 EUR) sit below the
# German ones as well.
# Service audit: an Austrian rug wash (test_catalogue_audit_service.py).
AT_FITTED = {"garten.zaun": 0.55, "garten.baumfaellung": 0.75, "umzug.klavier": 0.42,
             "reinigung.teppichwaesche": 0.65, "schaedlinge.wespennest": 1.5}

P05_FACTORS = {r["job"]: r["hours_factor"] for r in de_fit.FITS if r.get("hours_factor")}


def _job(key):
    return next(j for j in CAT["jobs"] if j["key"] == key)


def test_factor_exported_only_where_set():
    with_factor = {j["key"] for j in CAT["jobs"] if j.get("hours_factor")}
    assert with_factor == set(FITTED) | set(P05_FACTORS) | set(AT_FITTED)
    for key, f in AT_FITTED.items():
        assert _job(key)["hours_factor"] == {"AT": f}
    for key, (f, _) in FITTED.items():
        assert _job(key)["hours_factor"] == {"DE": f}
    for key, f in P05_FACTORS.items():
        assert _job(key)["hours_factor"] == f


def test_de_default_inside_german_sources_and_band():
    for key, (_, (lo, hi)) in FITTED.items():
        b = estimator.band_check(key, "DE")
        assert b["ok"], b
        assert lo <= b["value"] <= hi, (key, b["value"])


def test_at_untouched():
    # AT has no factor: the AT price is the unscaled one.
    assert estimator.hours_factor(_job("elektrik.e_befund"), "AT") == 1.0
    assert estimator.band_check("elektrik.e_befund", "AT")["value"] == 266.68


def test_factor_scales_job_hours_only():
    # The factor scales the job's own setup and operation hours; the
    # condition's setup add-on (Zustand) is a property of the site and stays.
    job = _job("fliesen.mosaik")
    at = estimator.estimate("fliesen.mosaik", country="AT", answers={})["setup_hours"]
    de = estimator.estimate("fliesen.mosaik", country="DE", answers={})["setup_hours"]
    for i in (0, 1):
        assert abs((at[i] - de[i]) - job["setup_hours"][i] * (1 - 0.78)) < 0.011


def test_engine_matches_estimator():
    import alljobs
    import engine
    jobs = {j.key: j for j in alljobs.ALL_JOBS}
    for key in FITTED:
        for c in ("AT", "DE"):
            if estimator.band_check(key, c) is None:  # no page there (Dach audit)
                assert engine.band_check(jobs[key], c) is None
                continue
            e = engine.band_check(jobs[key], c)["value"]
            s = estimator.band_check(key, c)["value"]
            assert abs(e - s) <= max(0.005 * s, 0.02), (key, c, e, s)
