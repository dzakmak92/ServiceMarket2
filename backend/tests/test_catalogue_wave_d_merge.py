"""Catalogue Wave D merge: the generator's band check (`tools/catalogue/
engine.py`) and the app's estimator agree on the mechanisms the seven Wave D
branches added on top of the src parity test (test_catalogue_sources.py):

  · region (rates): no region is factor 1, so the engine — which has no
    region — prices what the app prices without one;
  · debris_uplift (newbuild): an answer that moves the tonnage moves it in
    both, by the same factor;
  · per-country labels (words): a label never moves a price;
  · optional lines (recur): priced, listed apart, and outside every total
    the band is checked on.

It also holds the merge's own wiring: every job, the new ones included, has
an entry in sources.py, and no pending alias table is left.
"""
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "tools" / "catalogue"))

from services import estimator as E  # noqa: E402

import alljobs  # noqa: E402
import engine  # noqa: E402
import sources as SRC  # noqa: E402
import words  # noqa: E402

GEN = {j.key: j for j in alljobs.ALL_JOBS}
APP = {j["key"]: j for j in E.jobs(include_hidden=True)}
PAIRS = [(k, c) for k in sorted(APP) for c in ("AT", "DE")]

NEW_JOBS = {
    # newheat
    "klima.split_montage", "klima.wartung", "heizung.notdienst_ausfall",
    "heizung.entlueften_check", "heizung.thermostatventile",
    "heizung.hydraulischer_abgleich", "boiler.entkalken",
    # newbuild
    "dachfenster.einbau", "haustuer.tausch", "garagentor.tausch",
    "trockenbau.decke_abhaengen", "trockenbau.vorsatzschale", "elektrik.zaehlerschrank",
}


def _lnbm(key, country, answers=None, **kw):
    qty = E.app_open_qty(APP[key])
    return E.estimate(key, {"qty": qty, **(answers or {})}, country=country,
                      **kw)["lines_net_before_minimum"]


def _gen(key, country, answers=None):
    job = GEN[key]
    return engine.lines_net(job, engine.app_open_qty(job), country=country,
                            answers=answers or {})


# ── sources.py covers every job ──────────────────────────────────────────
def test_every_job_has_a_sources_entry_including_the_new_ones():
    assert NEW_JOBS <= set(GEN)
    assert set(GEN) <= set(SRC.JOB_SOURCES)
    for key in NEW_JOBS:
        rows = SRC.JOB_SOURCES[key]
        assert rows and all(not SRC.shape_errors(s) for s in rows), key
        # Registered, not invented: every registered figure is one the job's
        # own module quotes.
        own = {(s["url"], s["figure"]) for s in GEN[key].sources}
        assert {(s["url"], s["figure"]) for s in rows} <= own, key


def test_no_pending_aliases_left():
    assert not hasattr(words, "PENDING_ALIASES")
    for key in ("klima.split_montage", "heizung.notdienst_ausfall", "boiler.entkalken"):
        assert key in words.ALIASES
        assert APP[key].get("aliases_de_at") and APP[key].get("aliases_de_de"), key


# ── region: none is factor 1 ─────────────────────────────────────────────
@pytest.mark.parametrize("key,country", PAIRS)
def test_no_region_prices_what_the_engine_prices(key, country):
    app = _lnbm(key, country, region=None)
    assert app == pytest.approx(_gen(key, country), rel=0.005), (key, country)
    # A region with factor 1 (Oberösterreich; every German region) is the
    # national price too.
    same = "AT-4" if country == "AT" else "DE-8"
    assert _lnbm(key, country, region=same) == pytest.approx(app, abs=0.011)


def test_a_region_scales_only_the_hourly_part():
    key = "maler.innenanstrich"
    base = _lnbm(key, "AT")
    wien = _lnbm(key, "AT", region="AT-9")
    assert base < wien < base * 1.12 + 0.02


# ── debris_uplift ────────────────────────────────────────────────────────
DEBRIS = [(j.key, q.key, ans) for j in alljobs.ALL_JOBS for q in j.guided_form
          if q.debris_uplift for ans in q.debris_uplift]


def test_there_are_debris_answers_to_check():
    assert len(DEBRIS) >= 4


@pytest.mark.parametrize("key,qkey,ans", DEBRIS)
@pytest.mark.parametrize("country", ("AT", "DE"))
def test_debris_uplift_parity(key, qkey, ans, country):
    if not (APP[key]["market_band_at"] if country == "AT" else APP[key]["market_band_de"]):
        pytest.skip("no band in this country")
    # A question that another answer switches off is asked with one that does not.
    form = {q.key: q for q in GEN[key].guided_form}
    on = {k: next(v for v, _ in form[k].options if v not in off)
          for k, off in (form[qkey].ignored_if or {}).items()}
    answers = {**on, qkey: ans}
    app = _lnbm(key, country, answers)
    gen = _gen(key, country, answers)
    assert app == pytest.approx(gen, rel=0.005), (key, qkey, ans, country)
    # And it moves the price the way the tonnage moves.
    lo, hi = form[qkey].debris_uplift[ans]
    base = _lnbm(key, country, on)
    if lo > 0:
        assert app > base
    elif hi < 0:
        assert app < base


# ── per-country labels never move a price ────────────────────────────────
LABELLED = sorted(k for k, j in APP.items()
                  if j.get("label_de_country")
                  or any(o.get("label_de_country") for o in j["operations"])
                  or any(q.get("label_de_country") for q in j["guided_form"]))


def _money(est):
    return ([(ln["kind"], ln["qty"], ln["unit_price"], ln.get("rate_key"))
             for ln in est["lines"]],
            est["lines_net_before_minimum"], est["lines_net"], est["total_net"])


def test_there_are_labelled_jobs():
    assert len(LABELLED) >= 10


@pytest.mark.parametrize("key", LABELLED)
def test_labels_do_not_move_prices(key, monkeypatch):
    qty = E.app_open_qty(APP[key])
    for country in ("AT", "DE"):
        with_labels = E.estimate(key, {"qty": qty}, country=country)
        monkeypatch.setattr(E, "label_for", lambda item, country=None: item["label_de"])
        without = E.estimate(key, {"qty": qty}, country=country)
        monkeypatch.undo()
        assert _money(with_labels) == _money(without), (key, country)
        assert with_labels["lines_net_before_minimum"] == pytest.approx(
            _gen(key, country), rel=0.005)


# ── optional lines: priced, apart, outside every total ───────────────────
OPTIONAL = sorted({k for k, j in APP.items()
                   for o in j["operations"] if o.get("optional")})


def test_there_are_optional_upsells():
    assert {"garten.baumfaellung", "sanitaer.therme_tausch", "heizung.heizkoerper"} <= set(OPTIONAL)


@pytest.mark.parametrize("key", OPTIONAL)
@pytest.mark.parametrize("country", ("AT", "DE"))
def test_optional_lines_stay_outside_the_totals(key, country):
    if not (APP[key]["market_band_at"] if country == "AT" else APP[key]["market_band_de"]):
        pytest.skip("no band in this country")
    qty = E.app_open_qty(APP[key])
    est = E.estimate(key, {"qty": qty}, country=country)
    priced = {ln["rate_key"] for ln in est["lines"]}
    for ln in est.get("optional_lines") or []:
        assert ln["rate_key"] not in priced
        assert ln["qty"] * ln["unit_price"] > 0
    # The engine skips an optional operation no answer adds; the app keeps it
    # out of lines_net_before_minimum. Same figure.
    assert est["lines_net_before_minimum"] == pytest.approx(_gen(key, country), rel=0.005)
    assert est["lines_net"] >= est["lines_net_before_minimum"]
    assert not any(ln.get("rate_key") in {o["rate_key"] for o in est.get("optional_lines") or []}
                   for ln in est["lines"])
