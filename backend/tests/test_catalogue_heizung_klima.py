"""Catalogue Wave D, Heizung und Klima (cov-01, cov-02, int-16).

Seven new templates (tools/catalogue/heizung_klima.py): each lands in its
sourced AT and DE band at default answers; each answer that adds a position
adds what the page it is fitted to says; the Heizungsausfall is a Notdienst
job priced with the Wave B factors and the AT Notdienst-Anfahrt; every source
has the structured Wave D shape; and every new job is placed in its trade's
sections.
"""
import json
import re
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "tools" / "catalogue"))

from services import catalogue_ui as U  # noqa: E402
from services import estimator as E  # noqa: E402

CAT = json.loads((BACKEND / "data" / "estimation_catalogue.json").read_text())
NEW = ("klima.split_montage", "klima.wartung", "heizung.notdienst_ausfall",
       "heizung.entlueften_check", "heizung.thermostatventile",
       "heizung.hydraulischer_abgleich", "boiler.entkalken")

# The value band_check measures at default answers (net, per the job's band
# unit), pinned to the cent so a later change to a shared constant shows up.
DEFAULT = {
    ("klima.split_montage", "AT"): 1345.80, ("klima.split_montage", "DE"): 1227.00,
    ("klima.wartung", "AT"): 192.76, ("klima.wartung", "DE"): 173.40,
    ("heizung.notdienst_ausfall", "AT"): 191.80, ("heizung.notdienst_ausfall", "DE"): 172.00,
    ("heizung.entlueften_check", "AT"): 182.29, ("heizung.entlueften_check", "DE"): 163.00,
    ("heizung.thermostatventile", "AT"): 122.33, ("heizung.thermostatventile", "DE"): 113.25,
    ("heizung.hydraulischer_abgleich", "AT"): 106.05,
    ("heizung.hydraulischer_abgleich", "DE"): 94.50,
    ("boiler.entkalken", "AT"): 242.15, ("boiler.entkalken", "DE"): 221.72,
}


def net(key, country="AT", **answers):
    return E.estimate(key, answers, country=country)["lines_net_before_minimum"]


def labels(r):
    return [ln["description"] for ln in r["lines"]]


def test_all_seven_jobs_exist_and_are_offered():
    keys = {j["key"] for j in E.jobs()}
    assert set(NEW) <= keys
    assert {E.get_job(k)["trade"] for k in NEW} == {"heizung", "sanitaer"}


@pytest.mark.parametrize("country", ["AT", "DE"])
@pytest.mark.parametrize("key", NEW)
def test_default_lands_in_the_band(key, country):
    b = E.band_check(key, country)
    assert b["ok"], b
    assert b["value"] == pytest.approx(DEFAULT[(key, country)], abs=0.01)


# ── Klima ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("country, lo, hi", [
    # With the unit: daibau Split mit Montage 1,550-4,500 (AT, VAT not
    # stated); Viessmann single-split 2,960 gross = 2,467 net. DE:
    # aroundhome 2,100-3,500, clean-invoice example 2,420.
    ("AT", 1550, 2960), ("DE", 2100, 3500)])
def test_split_unit_is_added_only_when_supplied(country, lo, hi):
    base = E.estimate("klima.split_montage", {}, country=country)
    assert "Split-Klimagerät (Innen- und Außengerät)" not in labels(base)
    assert "klima_geraet_bauseits" in [n["key"] for n in base["notes"]]
    with_unit = E.estimate("klima.split_montage", {"kl_geraet": True}, country=country)
    assert "Split-Klimagerät (Innen- und Außengerät)" in labels(with_unit)
    assert "klima_geraet_bauseits" not in [n["key"] for n in with_unit["notes"]]
    assert lo <= with_unit["lines_net_before_minimum"] <= hi


@pytest.mark.parametrize("country, lo, hi", [("AT", 80, 120), ("DE", 50, 100)])
def test_extra_line_metres_scale_with_the_answer(country, lo, hi):
    # daibau 80-120 EUR/m; Viessmann 110 gross = 91.67 net.
    base = net("klima.split_montage", country)
    one = net("klima.split_montage", country, kl_mehrmeter=1) - base
    seven = net("klima.split_montage", country, kl_mehrmeter=7) - base
    assert lo <= one <= hi
    assert seven == pytest.approx(7 * one, abs=0.05)
    r = E.estimate("klima.split_montage", {"kl_mehrmeter": 7}, country=country)
    line = next(ln for ln in r["lines"] if ln["description"] == "Leitungen über 5 m hinaus")
    assert line["qty"] == 7


@pytest.mark.parametrize("answers, viessmann_net", [
    ({"kl_aussen": "wand"}, 200.00),        # Wandkonsole 240 gross
    ({"kl_wand2": True}, 123.33),           # zusätzliche Wandbohrung 148 gross
    ({"kl_pumpe": True}, 240.83),           # Kondensatpumpe 289 gross
])
def test_split_adds_match_the_viessmann_list(answers, viessmann_net):
    extra = net("klima.split_montage", "AT", **answers) - net("klima.split_montage", "AT")
    assert abs(extra - viessmann_net) <= viessmann_net * 0.10, extra


def test_service_per_unit_and_deep_clean():
    # ADAC 100-200 per visit; aroundhome 200-400 for the deeper service.
    deep = net("klima.wartung", "DE", qty=2.5, kw_tief=True) / 2.5
    assert 200 <= deep <= 400
    leak = E.estimate("klima.wartung", {"qty": 2, "kw_dichtheit": True}, country="DE")
    line = next(ln for ln in leak["lines"]
                if ln["description"] == "Dichtheitsprüfung des Kältekreises mit Protokoll")
    assert line["qty"] == 2
    # The text hint was folded into the structured recurrence (Wave D merge).
    rec = E.get_job("klima.wartung")["recurrence"]
    assert rec["cadence"] == "yearly" and "ADAC" in rec["basis_de"]


# ── Heizungsausfall: Notdienst ───────────────────────────────────────────

def test_breakdown_is_an_emergency_job_with_the_time_question():
    job = E.get_job("heizung.notdienst_ausfall")
    assert job["emergency_capable"]
    form = E.survey("heizung.notdienst_ausfall")["form"]
    zeit = next(q for q in form if q["key"] == "zeit")
    assert zeit["notdienst"] and not any(q["key"] == "emergency" for q in form)
    assert any(o["key"] == "notdienst_anfahrt" for o in job["operations"])


def test_breakdown_weekday_has_no_night_fee():
    r = E.estimate("heizung.notdienst_ausfall", {}, country="AT")
    assert not r["emergency"]
    assert E.NOTDIENST_FEE_LABEL not in labels(r)


@pytest.mark.parametrize("slot", ["abend", "nacht_sonntag"])
def test_breakdown_at_night_at(slot):
    r = E.estimate("heizung.notdienst_ausfall", {"zeit": slot}, country="AT")
    assert r["emergency"] and r["notdienst_slot"] == slot
    fee = [ln for ln in r["lines"] if ln["description"] == E.NOTDIENST_FEE_LABEL]
    assert len(fee) == 1 and 70 <= fee[0]["unit_price"] <= 100
    # The setup line stays at the weekday rate where the fee carries the
    # night premium on the journey; the fault finding takes the factor.
    lo, hi = E.catalogue()["notdienst_factors"]["AT"][slot]
    work = next(ln for ln in r["lines"]
                if ln["description"] == "Störungssuche an Heizung oder Therme")
    assert lo <= work["uplift"] <= hi
    assert next(ln for ln in r["lines"] if ln["description"] == "Anfahrt")["uplift"] == 1.0
    # AK Wien 2026, Installateur at 20:00, one hour plus Anfahrt
    # (243.89 + 101.60) / 1.2 = 288 net, up to a Thermen-Werkskundendienst
    # at 20:00 ((387.95 + 309.25) / 1.2 = 581 net).
    assert 288 <= r["lines_net_before_minimum"] <= 581


def test_breakdown_at_night_de_has_no_fee_but_the_factor():
    r = E.estimate("heizung.notdienst_ausfall", {"zeit": "nacht_sonntag"}, country="DE")
    assert r["emergency"]
    assert E.NOTDIENST_FEE_LABEL not in labels(r)
    weekday = net("heizung.notdienst_ausfall", "DE")
    lo, hi = E.catalogue()["notdienst_factors"]["DE"]["nacht_sonntag"]
    assert weekday * lo <= r["lines_net_before_minimum"] <= weekday * hi + 0.01
    assert "nacht_zuschlag" in [n["key"] for n in r["notes"]]


@pytest.mark.parametrize("part, lo, hi", [
    # reduco.ai 07.09.2026, repair incl. Anfahrt and labour (DE).
    ("elektrode", 150, 300), ("pumpe", 300, 500), ("ausdehnung", 200, 400)])
def test_breakdown_repairs_match_the_repair_survey(part, lo, hi):
    assert lo <= net("heizung.notdienst_ausfall", "DE", hn_reparatur=part) <= hi


# ── Entlüften, Thermostatventile, Abgleich ───────────────────────────────

def test_bleeding_scales_with_the_radiators():
    base = E.estimate("heizung.entlueften_check", {}, country="DE")
    line = next(ln for ln in base["lines"] if ln["description"] == "Heizkörper entlüften")
    assert line["qty"] == 8
    more = net("heizung.entlueften_check", "DE", he_heizkoerper=12)
    assert more > base["lines_net_before_minimum"]
    assert "Heizungswasser nachfüllen und Druck einstellen" in labels(
        E.estimate("heizung.entlueften_check", {"he_nachfuellen": True}, country="DE"))


def test_valves_drain_once_and_head_only_does_not_drain():
    r2 = E.estimate("heizung.thermostatventile", {"qty": 2}, country="DE")
    r8 = E.estimate("heizung.thermostatventile", {"qty": 8}, country="DE")
    drain = "Anlage entleeren, wieder befüllen und entlüften"
    assert [ln["qty"] for ln in r8["lines"] if ln["description"] == drain] == [1]
    assert r8["lines_net_before_minimum"] / 8 < r2["lines_net_before_minimum"] / 2
    head = E.estimate("heizung.thermostatventile", {"qty": 6, "tv_umfang": "kopf"}, country="DE")
    assert drain not in labels(head)
    # enpal 02.02.2026: Thermostatkopf 10-20 plus 30-50 Arbeit per piece.
    assert 25 <= head["lines_net_before_minimum"] / 6 <= 70
    smart = net("heizung.thermostatventile", "DE", qty=6, tv_kopf="smart")
    assert smart > net("heizung.thermostatventile", "DE", qty=6)


def test_balancing_options_match_the_vz_figures():
    base = net("heizung.hydraulischer_abgleich", "DE", qty=10)
    # VZ (10.11.2025): Verfahren B zzgl. 400-600; Ventiltausch zzgl.
    # 50-100 per radiator; Hocheffizienzpumpe zzgl. 350-550.
    b = net("heizung.hydraulischer_abgleich", "DE", qty=10, ha_verfahren="b") - base
    assert 400 <= b <= 600
    valves = (net("heizung.hydraulischer_abgleich", "DE", qty=10, ha_ventile="tauschen")
              - base) / 10
    assert 50 <= valves <= 100
    pump = net("heizung.hydraulischer_abgleich", "DE", qty=10, ha_pumpe="neu") - base
    assert 350 <= pump <= 550


def test_balancing_carries_the_dated_german_funding_rule():
    de = E.estimate("heizung.hydraulischer_abgleich", {}, country="DE")
    text = next(n["text_de"] for n in de["notes"] if n["key"] == "foerderung_abgleich")
    assert "17.07.2026" in text and "15 %" in text and "Verfahren B" in text
    at = E.estimate("heizung.hydraulischer_abgleich", {}, country="AT")
    text_at = next(n["text_de"] for n in at["notes"] if n["key"] == "foerderung_abgleich")
    assert "BEG" not in text_at


# ── Boiler ───────────────────────────────────────────────────────────────

def test_boiler_size_anode_and_safety_group():
    base = net("boiler.entkalken", "DE")
    big = net("boiler.entkalken", "DE", be_groesse="ueber_100")
    # hausjournal: über 100 l 150-400.
    assert big > base and 150 <= big <= 400
    anode = net("boiler.entkalken", "DE", be_anode=True) - base
    assert 70 <= anode <= 150          # hausjournal Opferanode 70-150
    group = E.estimate("boiler.entkalken", {"be_sicherheit": True}, country="DE")
    assert "Sicherheitsgruppe erneuern" in labels(group)
    rec = E.get_job("boiler.entkalken")["recurrence"]
    assert rec["cadence"] == "every_n_months" and rec["interval_months"] == 24
    assert "2 bis 4 Jahre" in rec["basis_de"]


# ── every new job: questions, sources, sections ──────────────────────────

@pytest.mark.parametrize("key", NEW)
def test_every_new_job_asks_three_to_five_price_drivers(key):
    job = E.get_job(key)
    # Wave E P09b: a question that only prints a note (`affects="note"`,
    # klima.split_montage's "auch heizen?") is not a price driver; the
    # Multisplit question takes the split montage to seven drivers.
    own = [q for q in job["guided_form"]
           if q["affects"] not in ("qty", "condition", "access", "note")]
    qty_asked = job["unit"] != "psch"
    assert 3 <= len(own) + qty_asked <= (7 if key == "klima.split_montage" else 6)
    for q in own:
        alts = ([o[0] for o in q["options"]] if q["type"] == "choice"
                else [q["default"] + 2] if q["type"] == "number" else [True, False])
        base = net(key, "DE")
        moved = [a for a in alts if a != q["default"]
                 and abs(net(key, "DE", **{q["key"]: a}) - base) > 0.01]
        assert moved, (key, q["key"])


DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")


@pytest.mark.parametrize("key", NEW)
def test_sources_have_the_structured_shape(key):
    sources = E.get_job(key)["sources"]
    assert sources
    for s in sources:
        assert set(s) == {"url", "figure", "unit", "as_of", "vat", "country"}, s
        assert s["url"].startswith("https://")
        assert s["figure"] and s["unit"]
        assert DATE.match(s["as_of"]), s["as_of"]
        assert s["vat"] in ("net", "gross", "unknown")
        assert s["country"] in ("AT", "DE", "AT+DE")


@pytest.mark.parametrize("key", NEW)
def test_confidence_and_axes(key):
    job = E.get_job(key)
    assert job["confidence"] in ("medium", "low")
    assert job["condition_axis"] == "none" and job["access_axis"] == "gebaeude"


@pytest.mark.parametrize("key", NEW)
def test_every_new_job_is_placed_in_a_section(key):
    trade = E.get_job(key)["trade"]
    placed = {k for _s, _h, keys in U.SECTIONS[trade] for k in keys}
    assert key in placed
