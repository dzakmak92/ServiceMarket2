"""Catalogue Wave C, family "Montage, Küche, Tischler, Fenster, Glaser".

Each finding pinned to what the estimator does with the shipped catalogue:
mon-03 (Fenstertausch price), mon-04 (Fenster forms), mon-06 (Vorbau-
rollladen), mon-07 (Glaser), mon-11 (dead Regie questions), mon-12 (kitchen
tear-out, flat-pack, 400 V note), mon-13 (awning hours), mon-15/16 (door and
small-piece hours), mon-17 (sources), mon-19 (dead disposal op), mon-20
(building-part disposal note), and the two answer-switched operations
(garten's `Question.adds`, the operations marked `optional`).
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

import alljobs  # noqa: E402
import engine  # noqa: E402

CAT = json.loads((BACKEND / "data" / "estimation_catalogue.json").read_text())
FAMILY = ("montage.", "kueche.", "tischler.", "fenster.", "glaser.")
FAM_JOBS = [j for j in CAT["jobs"] if j["key"].startswith(FAMILY)]
SRC_JOBS = {j.key: j for j in alljobs.ALL_JOBS}


def net(key, answers=None, country="AT"):
    return E.estimate(key, answers or {}, country=country)["lines_net_before_minimum"]


def labels(r):
    return [ln["description"] for ln in r["lines"]]


def note_keys(r):
    return {n["key"] for n in r["notes"]}


# ── the bands ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("country", ["AT", "DE"])
def test_every_family_job_lands_in_its_band(country):
    misses = []
    for j in FAM_JOBS:
        r = E.band_check(j["key"], country)
        if r is not None and not r["ok"]:
            misses.append(f"{j['key']}: {r['value']} vs {r['band']}")
    assert not misses


@pytest.mark.parametrize("country", ["AT", "DE"])
def test_fenstertausch_is_at_the_market_not_60_percent_above(country):
    # mon-03: 1,287 EUR net per window before; target 800-950 net.
    v = net("fenster.tausch", {"qty": 1}, country)
    assert 800 <= v <= 950


def test_glaser_pane_is_priced_at_the_target():
    # mon-07: 1.2 m² 2-fach, target 330-380 AT; trustlocal's DE example 314.
    assert 330 <= net("glaser.scheibe", {"qty": 1}) <= 380
    assert 290 <= net("glaser.scheibe", {"qty": 1}, "DE") <= 360


def test_glaser_uses_its_own_rate_is_emergency_capable_and_not_messy():
    j = E.get_job("glaser.scheibe")
    assert j["rate_trade"] == "glaser" and j["emergency_capable"] and not j["messy"]
    night = E.estimate("glaser.scheibe", {"qty": 1, "emergency": True})
    assert night["rate_basis"] == "notdienst"


# ── mon-04: the Fenster jobs ask what drives the price ──────────────────

@pytest.mark.parametrize("key", ["fenster.tausch", "fenster.rolladen",
                                 "fenster.markise", "glaser.scheibe"])
def test_each_fenster_job_has_three_to_five_priced_questions(key):
    form = E.survey(key)["form"]
    own = [q for q in form if q["key"] not in ("qty", "condition", "access")
           and q["affects"] != "qty"]
    priced = [q for q in own if U.decorate_question(q)["price_effect"] == "scope"]
    assert 3 <= len(priced) <= 5, [q["key"] for q in own]


def test_fenster_answers_move_the_price_the_right_way():
    base = net("fenster.tausch", {"qty": 1})
    assert net("fenster.tausch", {"qty": 1, "rahmen": "holz"}) > base
    assert (net("fenster.tausch", {"qty": 1, "rahmen": "holz_alu"})
            > net("fenster.tausch", {"qty": 1, "rahmen": "holz"}))
    assert net("fenster.tausch", {"qty": 1, "verglasung": "zweifach"}) < base
    assert net("fenster.tausch", {"qty": 1, "groesse": "klein"}) < base
    assert net("fenster.tausch", {"qty": 1, "groesse": "gross"}) > base
    assert net("fenster.tausch", {"qty": 1, "kastenfenster": True}) > base * 1.6


def test_fensterbank_is_a_line_only_when_asked_for():
    off = E.estimate("fenster.tausch", {"qty": 2})
    on = E.estimate("fenster.tausch", {"qty": 2, "fensterbank": True})
    # Wave D words: an Austrian quote (the default country) says
    # "Fensterbrett" for the inside sill; a German one keeps "Fensterbank".
    assert "Fensterbrett innen und Fensterbank außen" not in labels(off)
    assert "Fensterbrett innen und Fensterbank außen" in labels(on)
    de = E.estimate("fenster.tausch", {"qty": 2, "fensterbank": True}, country="DE")
    assert "Fensterbank innen und außen" in labels(de)
    assert "fensterbank" in on["answers_applied"]


# ── mon-06: a retrofit is a Vorbaurollladen ─────────────────────────────

def test_rollladen_retrofit_is_a_vorbau_and_a_manual_one_has_no_motor_hookup():
    j = E.get_job("fenster.rolladen")
    assert "Vorbau" in j["label_de"] and "Aufsatz" not in j["label_de"]
    manual = E.estimate("fenster.rolladen", {"qty": 1, "antrieb": "gurt"})
    assert not any(d.startswith("Motor anschließen") for d in labels(manual))
    assert "elektro_festanschluss" in note_keys(E.estimate("fenster.rolladen", {"qty": 1,
                                                                                 "antrieb": "motor"}))
    assert "elektro_festanschluss" not in note_keys(manual)


# ── mon-11: no dead question on the Regie hour ──────────────────────────

def test_regie_hour_asks_nothing_dead_and_never_surcharges_the_hour():
    form = {q["key"]: q for q in E.survey("montage.stunde")["form"]}
    assert "taetigkeit" not in form and "werkzeug" not in form
    plain = E.estimate("montage.stunde", {"stunden": 4})
    buehne = E.estimate("montage.stunde", {"stunden": 4, "buehne": True})
    assert buehne["lines_net"] == plain["lines_net"]
    assert "arbeitsbuehne" in note_keys(buehne)
    assert U.decorate_question(form["buehne"])["price_effect"] == "note"


# ── mon-12: the kitchen ─────────────────────────────────────────────────

def test_old_kitchen_brings_in_the_tear_out_and_its_sperrmuell():
    plain = E.estimate("montage.kueche", {"laenge": 5.5})
    old = E.estimate("montage.kueche", {"laenge": 5.5, "altkueche": True})
    assert "Alte Küche abbauen" not in labels(plain)
    assert "Alte Küche abbauen" in labels(old)
    assert plain["disposal"][1] == 0 and old["disposal"][1] > 0
    assert "altkueche" in old["answers_applied"]
    assert "Alte Küche abbauen" not in labels(
        E.estimate("montage.kueche", {"laenge": 5.5, "altkueche": "False"}))


def test_kitchen_flat_pack_is_the_default_and_assembled_skips_it():
    plain = E.estimate("montage.kueche", {"laenge": 5.5})
    built = E.estimate("montage.kueche", {"laenge": 5.5, "lieferzustand": "montiert"})
    assert "Korpusse aus dem Bausatz aufbauen" in labels(plain)
    assert "Korpusse aus dem Bausatz aufbauen" not in labels(built)


def test_kitchen_appliances_attach_the_400v_note_not_the_e_befund():
    r = E.estimate("montage.kueche", {"laenge": 5.5, "geraete": "voll"})
    assert "herd_elektrofachkraft" in note_keys(r) and "e_befund" not in note_keys(r)


def test_the_old_kitchen_answer_shows_on_the_form_as_a_price_lever():
    q = next(q for q in E.survey("montage.kueche")["form"] if q["key"] == "altkueche")
    assert q["adds"] == {"True": ["abbau"]}
    assert U.decorate_question(q)["price_effect"] == "scope"


# ── the answer-switched operations (`adds` + `optional`) ────────────────

@pytest.mark.parametrize("job,question,op", [
    ("montage.kueche", "altkueche", "abbau"),
    ("fenster.tausch", "fensterbank", "fensterbank"),
])
def test_answer_switched_operations_are_optional_and_named_in_adds(job, question, op):
    """Both shapes of `adds` read this: the garten one skips an operation an
    answer could add, the service one prices an `optional` operation only
    when an answer adds it."""
    shipped = next(j for j in CAT["jobs"] if j["key"] == job)
    o = next(o for o in shipped["operations"] if o["key"] == op)
    q = next(q for q in shipped["guided_form"] if q["key"] == question)
    assert o["optional"] is True and "only_if" not in o
    assert q["adds"] == {"True": [op]} and q["default"] is False


def test_generator_harness_prices_an_optional_operation_an_answer_adds():
    j = SRC_JOBS["montage.kueche"]
    plain = engine.estimate(j, 5.5, country="AT")
    old = engine.estimate(j, 5.5, country="AT", answers={"altkueche": True})
    assert "abbau" not in [op.key for op, _, _ in plain["lines"]]
    assert "abbau" in [op.key for op, _, _ in old["lines"]]


# ── mon-13, mon-15, mon-16: hours ───────────────────────────────────────

def test_awning_is_two_fitters_and_motorised_says_who_wires_it():
    r = E.estimate("montage.markise", {})
    assert 250 <= r["lines_net_before_minimum"] <= 700
    assert "elektro_festanschluss" in note_keys(r)


def test_door_fitting_and_small_pieces_are_at_market_hours():
    assert 126 <= net("montage.innentuer", {"anzahl": 1}) <= 235
    klein = net("montage.moebel", {"anzahl": 1, "groesse": "klein"})
    assert klein < 70           # clean-invoice Kommode 30-70 gross
    assert net("montage.rollladen", {"anzahl": 1}) <= 108   # Gurt 68-130 gross
    motor = E.estimate("montage.rollladen", {"anzahl": 1, "fehler": "motor"})
    mat = [ln for ln in motor["lines"] if ln["kind"] == "material"]
    assert 80 <= sum(ln["unit_price"] for ln in mat) <= 210  # Rohrmotor 90-200


# ── mon-17, mon-19, mon-20 ──────────────────────────────────────────────

def test_every_family_job_cites_a_source():
    assert not [j["key"] for j in FAM_JOBS if not j["sources"]]


def test_no_family_job_claims_high_confidence_without_an_at_and_de_source():
    assert not [j["key"] for j in FAM_JOBS if j["confidence"] == "high"]


def test_kitchen_tear_out_has_no_dead_disposal_operation():
    ops = E.get_job("kueche.demontage")["operations"]
    assert not [o for o in ops if o["kind"] == "disposal" and not any(o["material_per_unit"])]


@pytest.mark.parametrize("key", ["fenster.tausch", "glaser.scheibe",
                                 "tischler.innentuer", "montage.innentuer"])
def test_building_parts_are_not_called_an_appliance(key):
    r = E.estimate(key, {})
    assert "altbauteil_entsorgung" in note_keys(r)
    assert "altgeraet_entsorgung" not in note_keys(r)
    assert any(d.startswith("Entsorgung") for d in labels(r))
