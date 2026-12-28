"""Wave E P07 (data, Boden & Fliesen): the covering priced, the laying
pattern split, Parkett versions, doors, profiles and cut-outs, Epoxidharzfuge,
and the new floor jobs (`tools/catalogue/boden_gold.py`).

Run with pytest. Pure catalogue and estimator arithmetic, no database.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "catalogue"))

from services import estimator as E  # noqa: E402

NEW = ["estrich.verlegen", "boden.treppe_renovieren", "fliesen.balkon_sanierung",
       "fliesen.naturstein", "boden.linoleum", "boden.parkett_auffrischen",
       "boden.sockelleisten"]
DE_ONLY = {"boden.treppe_renovieren", "fliesen.balkon_sanierung", "boden.linoleum",
           "boden.parkett_auffrischen"}
COVERED = ["boden.laminat", "boden.vinyl", "boden.parkett", "fliesen.verlegen_boden",
           "fliesen.verlegen_wand", "fliesen.grossformat", "fliesen.mosaik"]
P07_LINES = {"belag", "tuerblatt", "profil", "rohr", "epoxid", "klick"}


def _per_unit(key, answers, country="DE", qty=None):
    job = E.get_job(key)
    q = qty or E.app_open_qty(job)
    r = E.estimate(key, {**answers, "qty": q}, country=country)
    return r["lines_net_before_minimum"] / q


def _lines(r):
    return {ln["description"]: ln for ln in r["lines"]}


def _notes(r):
    return {n["key"] for n in r["notes"]}


def _ops(r):
    return {ln.get("op_key") or ln.get("key") for ln in r["lines"]}


# ── Defaults do not move ────────────────────────────────────────────────

@pytest.mark.parametrize("key", COVERED + ["boden.teppich", "fliesen.fugen_sanieren"])
def test_the_default_quote_has_none_of_the_new_lines(key):
    r = E.estimate(key, {})
    descr = set(_lines(r))
    for d in ("Laminat liefern", "Fliesen liefern", "Türblatt kürzen",
              "Übergangsprofil setzen", "Ausschnitt für Heizungsrohr",
              "Mehraufwand Epoxidharzfuge"):
        assert d not in descr, (key, d)
    assert "belag_enthalten" not in _notes(r)


# ── calc_tool-04: the covering ──────────────────────────────────────────

def test_laminate_with_the_covering_lands_in_aroundhome_30_to_70():
    # Acceptance: 60 m², DE, "Belag wird beigestellt = Nein".
    r = E.estimate("boden.laminat", {"qty": 60, "belag_bauseits": False}, country="DE")
    assert 30 <= r["lines_net_before_minimum"] / 60 <= 70
    assert "Laminat liefern" in _lines(r)
    assert "belag_enthalten" in _notes(r) and "belag_nicht_enthalten" not in _notes(r)


@pytest.mark.parametrize("key", COVERED)
def test_every_band_per_answer_holds(key):
    for country in ("AT", "DE"):
        for r in E.band_checks(key, country):
            assert r["ok"], r


def test_laminate_tiers_rise_with_the_class():
    tiers = ["nk21_22", "nk23", "nk31", "nk32", "nk33"]
    prices = [_per_unit("boden.laminat", {"belag_bauseits": False, "belag_qualitaet": t})
              for t in tiers]
    assert prices == sorted(prices) and prices[-1] - prices[0] > 15


def test_a_tier_moves_the_covering_line_only():
    base = _lines(E.estimate("boden.laminat", {"qty": 40, "belag_bauseits": False}))
    nk33 = _lines(E.estimate("boden.laminat", {"qty": 40, "belag_bauseits": False,
                                               "belag_qualitaet": "nk33"}))
    changed = {d for d in base if base[d]["unit_price"] != nk33[d]["unit_price"]}
    assert changed == {"Laminat liefern"}, changed


def test_supplied_covering_prices_no_covering_whatever_the_tier():
    a = _per_unit("boden.laminat", {})
    b = _per_unit("boden.laminat", {"belag_qualitaet": "nk33"})
    assert a == pytest.approx(b)


def test_epoxy_grout_does_not_scale_the_mosaic_itself():
    with_mat = _per_unit("fliesen.mosaik", {"belag_bauseits": False})
    with_mat_epox = _per_unit("fliesen.mosaik", {"belag_bauseits": False, "fuge": "epoxid"})
    without = _per_unit("fliesen.mosaik", {})
    without_epox = _per_unit("fliesen.mosaik", {"fuge": "epoxid"})
    assert with_mat_epox - with_mat == pytest.approx(without_epox - without, abs=0.05)


# ── fliesen_boden-05: laying pattern ────────────────────────────────────

@pytest.mark.parametrize("key", ["fliesen.verlegen_boden", "fliesen.verlegen_wand"])
def test_tile_pattern_surcharges_are_clean_invoice_midpoints(key):
    base = _per_unit(key, {}, "AT")
    # clean-invoice: Halbverband +5-10, Diagonal +10-20, Fischgrät +15-30,
    # Römischer Verband +20-40 €/m².
    for answer, mid in (("halbverband", 7.5), ("diagonal", 15), ("fischgraet", 22.5),
                        ("roemisch", 30)):
        assert _per_unit(key, {"verlegeart": answer}, "AT") - base == pytest.approx(mid, abs=0.6)


def test_pattern_stays_under_the_uplift_cap():
    import engine
    from alljobs import ALL_JOBS
    by = {j.key: j for j in ALL_JOBS}
    for key, ans in (("fliesen.verlegen_boden", "roemisch"), ("fliesen.verlegen_wand", "roemisch"),
                     ("boden.parkett", "fischgraet")):
        q = next(x for x in by[key].guided_form if x.key == "verlegeart")
        worst = 1 + engine.COND_UPLIFT["renovierung_leer"][1] + q.uplift[ans][1]
        assert worst <= engine.MAX_UPLIFT, (key, worst)


def test_the_old_pattern_answer_still_prices():
    assert _per_unit("fliesen.verlegen_boden", {"verlegeart": "muster"}) > \
        _per_unit("fliesen.verlegen_boden", {})


def test_herringbone_parquet_lands_at_50_to_80():
    r = E.band_check("boden.parkett", "DE", {"verlegeart": "fischgraet"})
    assert r["ok"] and r["band"] == [50, 80], r


# ── fliesen_boden-04: parquet versions ──────────────────────────────────

def test_parquet_versions():
    glued = _per_unit("boden.parkett", {})
    click = _per_unit("boden.parkett", {"pk_verlegung": "klick"})
    nailed = E.estimate("boden.parkett", {"qty": 30, "pk_verlegung": "genagelt"})
    assert click < glued - 10
    assert "parkett_genagelt" in _notes(nailed)
    assert E.get_job("boden.parkett")["label_de"] == "Parkett verlegen"
    dielen = _lines(E.estimate("boden.parkett", {"qty": 30, "parkettart": "dielen"}))
    assert "Schleifen und versiegeln" in dielen


# ── fliesen_boden-03: doors, profiles, pipe cut-outs ────────────────────

def test_doors_profiles_and_cut_outs_are_lines():
    r = E.estimate("boden.laminat", {"qty": 30, "tueren_kuerzen": True, "tueren_anzahl": 3,
                                     "uebergangsprofile": 2, "rohrausschnitte": 4},
                   country="DE")
    lines = _lines(r)
    assert lines["Türblatt kürzen"]["qty"] == 3
    assert lines["Übergangsprofil setzen"]["qty"] == 2
    assert lines["Ausschnitt für Heizungsrohr"]["qty"] == 4
    assert "tuerblatt_kuerzen_enthalten" in _notes(r) and "tuerblatt_kuerzen" not in _notes(r)
    # aroundhome: Tür kürzen 30-80 € pro Tür.
    one = E.estimate("boden.laminat", {"qty": 30, "tueren_kuerzen": True}, country="DE")
    none = E.estimate("boden.laminat", {"qty": 30}, country="DE")
    door = one["lines_net_before_minimum"] - none["lines_net_before_minimum"]
    assert 30 <= door <= 80


# ── fliesen_boden-14: Epoxidharzfuge ────────────────────────────────────

@pytest.mark.parametrize("key", ["fliesen.verlegen_boden", "fliesen.verlegen_wand",
                                 "fliesen.grossformat", "fliesen.fugen_sanieren"])
def test_epoxy_grout_is_the_skylinebau_surcharge(key):
    extra = _per_unit(key, {"fuge": "epoxid"}, "AT") - _per_unit(key, {}, "AT")
    assert 22 <= extra <= 45, extra


# ── New jobs ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("key", NEW)
def test_new_job_holds_its_bands(key):
    checks = [r for c in ("AT", "DE") for r in E.band_checks(key, c)]
    assert checks and all(r["ok"] for r in checks), checks


@pytest.mark.parametrize("key", NEW)
def test_new_job_has_words_sources_and_a_lead_form(key):
    job = E.get_job(key)
    assert job["aliases_de_de"] and len(job["buyer_questions"]) >= 2
    assert job["photo_requests"]
    assert any(s.get("figure") for s in job["sources"])


def test_german_only_jobs_are_not_offered_in_austria():
    at = {j["key"] for j in E.jobs(country="AT")}
    de = {j["key"] for j in E.jobs(country="DE")}
    assert set(NEW) <= de
    assert set(NEW) - at == DE_ONLY


def test_screed_is_the_follow_up_the_notes_point_to():
    cat = E.catalogue()
    assert cat["notes"]["estrich_folgt"].get("target_job_key") == "estrich.verlegen"
    abriss = E.get_job("abriss.estrich")
    assert any(x["job_key"] == "estrich.verlegen" for x in abriss.get("cross_sell") or [])


def test_stair_shape_and_methods():
    base = _per_unit("boden.treppe_renovieren", {})
    wound = _per_unit("boden.treppe_renovieren", {"tr_form": "gewendelt"})
    assert 1.15 < wound / base < 1.40        # clean-invoice: gewendelt +20-40 %
    overlay = _per_unit("boden.treppe_renovieren", {"tr_methode": "renovierungsstufen"})
    solid = _per_unit("boden.treppe_renovieren", {"tr_methode": "massivholz"})
    assert base < overlay < solid


def test_balcony_band_is_clean_invoice_gross_over_1_19():
    job = E.get_job("fliesen.balkon_sanierung")
    assert job["market_band_de"] == [126, 294] and job["market_band_at"] is None
    assert round(150 / 1.19) == 126 and round(350 / 1.19) == 294


# ── fliesen_boden-15/-12: recurrence the pro sets ───────────────────────

@pytest.mark.parametrize("key", ["fliesen.silikonfugen", "boden.parkett_auffrischen"])
def test_care_jobs_recur_on_demand_without_a_fixed_interval(key):
    rec = E.get_job(key)["recurrence"]
    assert rec["cadence"] == "on_demand" and "interval_months" not in rec
