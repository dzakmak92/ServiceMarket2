"""Catalogue Wave E P09b: PV-Speicher, PV service, Solarthermie, Klima.

Findings elektrik-01, elektrik-20, heizung-11, heizung-12, heizung-13 and
heizung-14 (tools/catalogue/solar_gold.py, heizung_klima.py klima.*). Each
check below is a figure from the page the line is fitted to (sources.py,
block "Wave E P09b"), at the catalogue's own mid rates.
"""
import json
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "tools" / "catalogue"))

from services import catalogue_ui as U  # noqa: E402
from services import estimator as E  # noqa: E402

CAT = json.loads((BACKEND / "data" / "estimation_catalogue.json").read_text())
JOBS = {j["key"]: j for j in CAT["jobs"]}
NEW = ("solar.speicher_nachruesten", "solar.pv_reinigung", "elektrik.pv_check",
       "heizung.solarthermie", "lueftung.dezentral")
DE_ONLY = ("solar.speicher_nachruesten", "solar.pv_reinigung", "elektrik.pv_check")


def est(key, country="DE", **answers):
    return E.estimate(key, answers, country=country)


def net(key, country="DE", **answers):
    return est(key, country, **answers)["lines_net_before_minimum"]


def notes(r):
    return [n["key"] for n in r["notes"]]


# ── every new job ────────────────────────────────────────────────────────

def test_the_new_jobs_exist():
    assert set(NEW) <= set(JOBS)


@pytest.mark.parametrize("key", [k for k in NEW if k != "lueftung.dezentral"])
@pytest.mark.parametrize("country", ["AT", "DE"])
def test_default_lands_in_the_band_or_is_not_offered(key, country):
    b = E.band_check(key, country)
    if b is None:
        assert key in DE_ONLY and country == "AT"
        # Catalogue audit: two of them are offered in Austria without a range.
        open_at = {"solar.speicher_nachruesten", "solar.pv_reinigung"}
        assert (key in {j["key"] for j in E.jobs(country="AT")}) == (key in open_at)
        return
    assert b["ok"], b


def test_dezentrale_lueftung_ships_hidden_without_a_band():
    j = JOBS["lueftung.dezentral"]
    assert j.get("hidden") and j["confidence"] == "low"
    assert j["market_band_at"] is None and j["market_band_de"] is None
    assert "lueftung.dezentral" not in {x["key"] for x in E.jobs(country="DE")}
    assert len(j["sources"]) >= 2


@pytest.mark.parametrize("key", NEW)
def test_sources_are_structured_and_opened(key):
    for s in JOBS[key]["sources"]:
        assert set(s) == {"url", "figure", "unit", "as_of", "vat", "country"}, s
        assert s["url"].startswith("https://") and s["figure"]


@pytest.mark.parametrize("key", [k for k in NEW if k != "lueftung.dezentral"])
def test_offered_jobs_have_words_and_a_lead_form(key):
    j = JOBS[key]
    assert j["aliases_de_de"] and j["aliases_de_at"]
    assert 2 <= len(j["buyer_questions"]) <= 4
    assert j["photo_requests"]
    form = U.lead_form(j, "de", "DE")
    assert form


# ── PV-Batteriespeicher (elektrik-01) ────────────────────────────────────

def test_battery_retrofit_10_kwh_is_inside_the_adac_figures():
    # ADAC: 5-10 kWh incl. Montage 2,500-6,500; Komplettpaket 400-650 €/kWh.
    total = net("solar.speicher_nachruesten", qty=10)
    assert 4000 <= total <= 6500
    # A hybrid inverter already there saves ADAC's ≈ 900-1,000 inverter.
    saved = total - net("solar.speicher_nachruesten", qty=10, sp_wr="vorhanden")
    assert 900 <= saved <= 1000


def test_battery_is_zero_rated_in_germany_only():
    assert est("solar.speicher_nachruesten", qty=10)["vat_treatment"] == "zero"
    assert est("solar.speicher_nachruesten", "AT", qty=10)["vat_treatment"] is None
    # The battery's kWh say nothing about the PV system's kWp: the form asks.
    assert est("solar.speicher_nachruesten", qty=40)["vat_treatment"] == "zero"
    big = est("solar.speicher_nachruesten", qty=10, sp_ueber_30kwp=True)
    assert big["vat_treatment"] is None and "pv_ust_pruefen" in notes(big)


def test_volleinspeiser_and_notstrom():
    base = net("solar.speicher_nachruesten", qty=10)
    umbau = net("solar.speicher_nachruesten", qty=10, sp_volleinspeiser=True) - base
    assert 180 <= umbau <= 220          # Verbraucherzentrale "ab 200 Euro"
    r = est("solar.speicher_nachruesten", qty=10, sp_notstrom="ersatzstrom")
    assert "speicher_notstrom_gesondert" in notes(r)
    assert r["lines_net_before_minimum"] == base


@pytest.mark.parametrize("country", ["AT", "DE"])
def test_pv_dach_default_is_unchanged_and_the_battery_adds(country):
    base = net("solar.pv_dach", country, qty=10)
    assert base == {"AT": 13964.0, "DE": 14050.2}[country]
    added = net("solar.pv_dach", country, qty=10, pv_speicher_kwh=10) - base
    assert 3100 <= added <= 4200        # ADAC 10 kWh device 3,100-4,200
    # The Zählerschrank is a line of its own (Heizung audit): 42watt 1,500-
    # 5,000 EUR, about the same price as before, battery untouched.
    z = net("solar.pv_dach", country, qty=10, pv_zaehler=True)
    zb = net("solar.pv_dach", country, qty=10, pv_zaehler=True, pv_speicher_kwh=10)
    assert z == pytest.approx({"AT": 17184.0, "DE": 17270.2}[country], rel=0.01)
    assert zb - z == pytest.approx(added, abs=0.01)


# ── PV reinigen und prüfen (elektrik-20) ─────────────────────────────────

def test_pv_cleaning_10_kwp_is_inside_the_42watt_table():
    total = net("solar.pv_reinigung", qty=10)
    assert 100 <= total <= 300         # 10-kWp-Anlage komplett 100-300
    r = est("solar.pv_reinigung", qty=10)
    opt = {o["optional_op"]: 0 for o in r["optional_lines"]}
    for o in r["optional_lines"]:
        opt[o["optional_op"]] += o["unit_price"] * o["qty"]
    assert 700 <= opt["taubenschutz"] <= 1100   # priwatt 700-1,100
    assert 50 <= opt["thermografie"] <= 150     # 42watt 50-150 extra


@pytest.mark.parametrize("lage,months", [("schraeg", 36), ("flach", 12), ("belastet", 12)])
def test_pv_cleaning_interval_follows_the_roof(lage, months):
    rec = E.get_job("solar.pv_reinigung")["recurrence"]
    assert rec["cadence"] == "every_n_months" and rec["interval_months"] == 36
    assert rec["cadence_from"]["pr_lage"][lage]["interval_months"] == months
    assert f"pv_reinigung_intervall_{lage}" in notes(est("solar.pv_reinigung", qty=10, pr_lage=lage))


def test_pv_check_is_the_verbraucherzentrale_figure_and_recurs():
    total = net("elektrik.pv_check")
    assert 210 <= total <= 300          # "rund 250 bis 300 Euro"
    assert net("elektrik.pv_check", pc_speicher=True) > total
    rec = E.get_job("elektrik.pv_check")["recurrence"]
    assert rec["cadence"] == "every_n_months" and rec["interval_months"] == 24
    assert "DIN EN 62446-1" in rec["basis_de"]


# ── Solarthermie (heizung-13) ────────────────────────────────────────────

@pytest.mark.parametrize("country,lo,hi", [("DE", 3000, 6000), ("AT", 5000, 7000)])
def test_solarthermie_hot_water_is_inside_the_sourced_range(country, lo, hi):
    assert lo <= net("heizung.solarthermie", country) <= hi


@pytest.mark.parametrize("country,lo,hi", [("DE", 7000, 12000), ("AT", 9000, 12000)])
def test_solarthermie_with_heating_support(country, lo, hi):
    b = E.band_check("heizung.solarthermie", country, {"st_zweck": "heizung"})
    assert b["ok"], b
    assert lo <= net("heizung.solarthermie", country, st_zweck="heizung") <= hi


def test_tubes_cost_30_to_50_percent_more_on_the_collectors():
    flat = net("heizung.solarthermie", st_m2=10)
    tube = net("heizung.solarthermie", st_m2=10, st_kollektor="roehre")
    # Collector material at 10 m²: 2,500-3,500, mid 3,000 (Heizung audit: the
    # tank and the pipework are lines of their own); +40 % mid.
    assert 3000 * 0.30 <= tube - flat <= 3000 * 0.50


# ── Klima (heizung-11, heizung-12, buyer_vu-17) ──────────────────────────

@pytest.mark.parametrize("country", ["AT", "DE"])
def test_single_split_is_unchanged(country):
    assert net("klima.split_montage", country, qty=1) == {"AT": 1345.80, "DE": 1227.00}[country]


@pytest.mark.parametrize("country", ["AT", "DE"])
def test_multisplit_three_rooms_is_inside_daibau_and_adac(country):
    one = net("klima.split_montage", country, qty=1)
    more = net("klima.split_montage", country, qty=1, kl_weitere=1) - one
    assert 300 <= more <= 500           # daibau "300-500 €" per further unit
    total = net("klima.split_montage", country, qty=1, kl_geraet=True, kl_weitere=2)
    assert 4000 <= total <= 8000        # ADAC 4,000-8,000; daibau 2,700-8,000


def test_heating_wish_prints_a_note_without_an_amount():
    r = est("klima.split_montage", qty=1, kl_heizen=True)
    assert "klima_heizen" in notes(r)
    text = CAT["notes"]["klima_heizen"]["de"]
    assert "%" not in text and "€" not in text
    assert r["lines_net_before_minimum"] == net("klima.split_montage", qty=1)


@pytest.mark.parametrize("country", ["AT", "DE"])
def test_refrigerant_top_up_is_the_daibau_figure(country):
    base = net("klima.wartung", country, qty=1)
    add = net("klima.wartung", country, qty=1, kw_nachfuellen=1) - base
    assert 100 <= add <= 200
    r = est("klima.wartung", country, qty=1, kw_nachfuellen=1)
    assert "klima_kaeltemittel_undicht" in notes(r)


@pytest.mark.parametrize("key", ["klima.split_montage", "klima.wartung"])
def test_klima_jobs_now_have_a_lead_form(key):
    assert len(JOBS[key]["buyer_questions"]) >= 2 and JOBS[key]["photo_requests"]


# ── links ────────────────────────────────────────────────────────────────

def test_pv_installs_lead_to_the_check():
    import recur
    for k in ("solar.pv_dach", "solar.speicher_nachruesten"):
        # Heizung audit: a solar firm sees only its own catalogue.
        assert recur.INSTALL_SERVICE[k]["service_job"] == "solar.anlagencheck"
    targets = {c["job_key"] for c in JOBS["solar.pv_dach"]["cross_sell"]}
    assert {"elektrik.pv_check", "solar.pv_reinigung"} <= targets
