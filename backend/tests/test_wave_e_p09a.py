"""Wave E P09a: the heat jobs (tools/catalogue/heizung_gold.py) and the heat
pump's Zählerplatz, electrical line and heat sources."""
import json
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "tools" / "catalogue"))

from services import estimator as E  # noqa: E402

CAT = json.loads((BACKEND / "data" / "estimation_catalogue.json").read_text())
JOBS = {j["key"]: j for j in CAT["jobs"]}
NEW = ("heizung.wartung", "heizung.oeltank_entsorgen", "heizung.pelletheizung",
       "heizung.kamin_sanieren", "heizung.fbh_fraesen", "heizung.heizungspruefung")


def net(key, country, **answers):
    return E.estimate(key, answers, country=country)["lines_net"]


# ── the heat pump ───────────────────────────────────────────────────────

@pytest.mark.parametrize("country,before", [("AT", 26489.18), ("DE", 25439.38)])
def test_heat_pump_default_price_is_kept(country, before):
    # The unit, Speicher and electrical lines were split at the same total.
    assert abs(net("heizung.waermepumpe", country) / before - 1) < 0.03


@pytest.mark.parametrize("country", ["AT", "DE"])
def test_zaehlerschrank_is_a_line_of_its_own(country):
    # enpal: Zählerschrank/Zählerplatz 500-2.500 €. It used to be a 9-30 %
    # uplift on all material (up to +11,880 EUR).
    delta = net("heizung.waermepumpe", country, wp_zaehler=True) - net("heizung.waermepumpe", country)
    assert 500 <= delta <= 2500, delta
    form = {q["key"]: q for q in JOBS["heizung.waermepumpe"]["guided_form"]}
    assert not form["wp_zaehler"].get("material_uplift")
    lines = E.estimate("heizung.waermepumpe", {"wp_zaehler": True}, country=country)["lines"]
    assert any("Zählerplatz" in ln["description"] for ln in lines)


def test_own_electrician_drops_the_electrical_line():
    base = net("heizung.waermepumpe", "DE")
    assert 300 <= base - net("heizung.waermepumpe", "DE", wp_elektro="kunde") <= 1200


@pytest.mark.parametrize("source", ["sole_bohrung", "sole_kollektor", "wasser"])
@pytest.mark.parametrize("country", ["AT", "DE"])
def test_ground_and_water_sources_land_in_their_band(source, country):
    b = E.band_check("heizung.waermepumpe", country)
    assert b["ok"]
    row = JOBS["heizung.waermepumpe"]["band_by_answer"]["wp_quelle"][source][country]
    v = net("heizung.waermepumpe", country, wp_quelle=source)
    assert row[0] <= v <= row[1], (source, country, v, row)


def test_heat_pump_starts_its_service():
    rec = JOBS["heizung.waermepumpe"]["recurrence"]
    assert rec["service_job"] == "heizung.wartung" and rec["first_after_months"] == 12
    assert "heizung.oeltank_entsorgen" in {c["job_key"] for c in JOBS["heizung.waermepumpe"]["cross_sell"]}


# ── the new jobs ────────────────────────────────────────────────────────

@pytest.mark.parametrize("key", NEW)
def test_new_jobs_are_offered_with_words_and_a_lead_form(key):
    j = JOBS[key]
    assert not j.get("hidden")
    assert j["aliases_de_de"] and j["aliases_de_at"]
    assert len(j["buyer_questions"]) >= 2 and j["photo_requests"]
    assert j["sources"]


@pytest.mark.parametrize("key", NEW)
@pytest.mark.parametrize("country", ["AT", "DE"])
def test_new_jobs_land_in_their_band(key, country):
    b = E.band_check(key, country)
    if JOBS[key][f"market_band_{country.lower()}"] is None:
        assert b is None
        assert key not in {j["key"] for j in E.jobs(country=country)}
    else:
        assert b["ok"], b


@pytest.mark.parametrize("typ,band", [("oel", (101, 260)), ("pellet", (92, 370))])
def test_service_of_oil_and_pellet_boilers(typ, band):
    assert band[0] <= net("heizung.wartung", "DE", hw_typ=typ) <= band[1]
    assert net("heizung.wartung", "DE", hw_typ=typ) > net("heizung.wartung", "DE")


def test_heizung_wartung_recurs_yearly_with_a_contract_discount():
    rec = JOBS["heizung.wartung"]["recurrence"]
    assert rec["cadence"] == "yearly"
    assert rec["contract_discount"]["pct"] == 10


def test_gas_service_is_unchanged():
    # sanitaer.therme_wartung keeps its key, its band and its Abgasmessung line.
    j = JOBS["sanitaer.therme_wartung"]
    assert not j.get("hidden")
    assert any("Abgasmessung" in o["label_de"] for o in j["operations"])
    assert abs(net("sanitaer.therme_wartung", "DE") - 224.25) < 0.01
    assert JOBS["sanitaer.therme_tausch"]["recurrence"]["service_job"] == "sanitaer.therme_wartung"


def test_pellet_heating_inside_bki():
    # BKI Q3/2026 (Schwäbisch Hall): Pellet bis 15 kW Altbau 29.000 € netto.
    assert abs(net("heizung.pelletheizung", "DE") / 29000 - 1) <= 0.15


@pytest.mark.parametrize("typ", ["stahl", "erdtank"])
@pytest.mark.parametrize("country", ["AT", "DE"])
def test_oil_tank_types(typ, country):
    row = JOBS["heizung.oeltank_entsorgen"]["band_by_answer"]["ot_typ"][typ][country]
    assert row[0] <= net("heizung.oeltank_entsorgen", country, ot_typ=typ) <= row[1]


def test_rest_oil_is_priced_by_the_litres_left():
    # Heizung audit: a choice of litres, no number "in angefangenen 1.000 l".
    base = net("heizung.oeltank_entsorgen", "DE")
    for litres, n in (("bis_1000", 1), ("bis_2000", 2), ("bis_3000", 3)):
        more = net("heizung.oeltank_entsorgen", "DE", ot_rest=litres) - base
        assert n * 130 <= more <= n * 500, litres


def test_the_oil_tank_note_points_at_the_job():
    assert CAT["notes"]["oeltank_nicht_enthalten"]["target_job_key"] == "heizung.oeltank_entsorgen"


def test_heizungspruefung_states_the_rule_only_in_germany():
    note = CAT["notes"]["heizungspruefung_60b"]
    assert "60b" not in note["de"]
    de = note["de_country"]["DE"]
    assert "30. September 2027" in de and "sechs Wohnungen" in de and "bitte prüfen" in de


def test_stove_has_a_lead_form_now():
    assert len(JOBS["heizung.kaminofen"]["buyer_questions"]) >= 2
