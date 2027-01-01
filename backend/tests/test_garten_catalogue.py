"""Garten, catalogue Wave C: sourced bands, the `adds` answers, the minimum.

Run with pytest. Pure catalogue and estimator arithmetic, no database.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "catalogue"))

from services import estimator as E  # noqa: E402

GARTEN = [j["key"] for j in E.catalogue()["jobs"] if j["key"].startswith("garten.")]


@pytest.mark.parametrize("country", ["AT", "DE"])
@pytest.mark.parametrize("job", GARTEN)
def test_default_lands_in_its_band(job, country):
    # Wave E P13: a garden job priced for one country only (daibau for the
    # Austrian ones, the German pages for the others) has no band to land in
    # in the other country, and is not offered there.
    if not E.get_job(job).get(f"market_band_{country.lower()}"):
        # Garten audit: or it is offered without a range (`offer_without_band`).
        j = E.get_job(job)
        offered = job in {x["key"] for x in E.jobs(country=country)}
        assert offered == (country in (j.get("offer_without_band") or [])), job
        return
    r = E.band_check(job, country)
    assert r["ok"], r


def test_every_garden_job_has_a_rate_class_and_tree_care_is_galabau():
    cat = E.catalogue()
    for j in cat["jobs"]:
        if j["key"].startswith("garten."):
            assert j.get("rate_trade") in ("garten_pflege", "galabau"), j["key"]
    assert E.get_job("garten.baumschnitt")["rate_trade"] == "galabau"
    assert E.get_job("garten.rasenmaehen")["rate_trade"] == "garten_pflege"


def _lines(r):
    return [ln["description"] for ln in r["lines"]]


def test_gate_is_out_by_default_and_in_once_when_answered():
    plain = E.estimate("garten.zaun", {"laenge": 60})
    assert not any("Tor" in d or "Gartentür" in d for d in _lines(plain))
    gate = E.estimate("garten.zaun", {"laenge": 60, "tor": "einfluegelig"})
    fee = [ln for ln in gate["lines"] if ln["description"].startswith("Gartentür")]
    assert len(fee) == 1 and fee[0]["qty"] == 1 and fee[0]["unit_price"] == 550
    assert round(gate["lines_net"] - plain["lines_net"], 2) == 550
    assert "tor" in gate["answers_applied"]
    assert gate["dropped_operations"] == []


def test_old_paving_is_priced_only_when_there_is_some():
    base = E.estimate("garten.pflaster", {"flaeche": 60})
    assert "Altpflaster aufnehmen und entsorgen" not in _lines(base)
    old = E.estimate("garten.pflaster", {"flaeche": 60, "altbelag": "pflaster"})
    assert "Altpflaster aufnehmen und entsorgen" in _lines(old)
    # daibau pflasterung 29.06.2026: 30-70 EUR/m2, priced at the middle.
    assert round(old["lines_net"] - base["lines_net"], 2) == 60 * 50
    rand = E.estimate("garten.pflaster", {"flaeche": 60, "rand": "vorhanden"})
    assert not any(d.startswith("Randeinfassung") for d in _lines(rand))


def test_controller_is_once_per_system_and_manual_drops_it():
    small = E.estimate("garten.bewaesserung", {"flaeche": 100})
    large = E.estimate("garten.bewaesserung", {"flaeche": 500})
    # daibau bewasserungssysteme 2026: 100 m2 about 13.5-22.5, 500 m2 4.5-7.5;
    # the review's target 10-20 and 6-11 EUR/m2.
    assert 10 <= small["lines_net"] / 100 <= 20
    assert 6 <= large["lines_net"] / 500 <= 11
    manual = E.estimate("garten.bewaesserung", {"flaeche": 300, "steuerung": "manuell"})
    assert "Steuergerät und Ventilbox, montiert" not in _lines(manual)


def test_standby_is_a_season_fee_not_more_clearing():
    base = E.estimate("garten.winterdienst", {"flaeche": 225})
    sb = E.estimate("garten.winterdienst", {"flaeche": 225, "bereitschaft": "bereitschaft_24"})
    assert round(sb["lines_net"] - base["lines_net"], 2) == 250  # AT 200-300
    assert sb["hours"] == base["hours"]


def test_winter_season_is_its_visits():
    # Garten audit: 15 visits, each with its own stop. daibau's projects
    # contradict each other for small areas (50 m2: 225-375 and 1,350-2,250),
    # so these two anchor it: meister-job, 30 m2 with 15 visits 890 EUR, as a
    # flat season 600; daibau Dröschitz, 400 m2 2,700-4,500 EUR.
    assert 600 <= E.estimate("garten.winterdienst", {"flaeche": 30})["lines_net"] <= 890
    assert 2700 <= E.estimate("garten.winterdienst", {"flaeche": 400})["lines_net"] <= 4500


def test_tree_sizes_follow_daibau():
    fruit = E.estimate("garten.baumschnitt", {"anzahl": 1, "groesse": "obstbaum"})
    big = E.estimate("garten.baumschnitt", {"anzahl": 1, "groesse": "gross"})
    assert 80 <= fruit["lines_net"] <= 250
    assert 700 <= big["lines_net"] <= 2000
    assert "Hubarbeitsbühne, Miete je Tag" in _lines(big)


def test_firewood_staying_drops_only_the_tip_fee():
    away = E.estimate("garten.baumfaellung", {"anzahl": 1})
    stays = E.estimate("garten.baumfaellung", {"anzahl": 1, "holz": "verbleibt"})
    assert stays["disposal"] == [0.0, 0.0] and away["disposal"][1] > 0
    assert stays["hours"] == away["hours"]
    assert "holz_verbleibt" in [n["key"] for n in stays["notes"]]


def test_permit_warning_only_while_the_permit_is_open():
    def keys(a):
        return [n["key"] for n in E.estimate("garten.baumfaellung", a)["notes"]]
    assert "baumschutz_satzung" in keys({"anzahl": 1})
    assert "baumschutz_satzung" not in keys({"anzahl": 1, "genehmigung": "liegt_vor"})
    assert "faellgenehmigung_auflagen" in keys({"anzahl": 1, "genehmigung": "liegt_vor"})


def test_hedge_species_follow_daibau():
    bands = {"hainbuche": (25, 75), "zypresse": (40, 100),
             "kirschlorbeer": (45, 125), "eibe": (50, 140)}
    for art, (lo, hi) in bands.items():
        r = E.estimate("garten.hecke_pflanzen", {"laenge": 35, "art": art})
        assert lo <= r["lines_net"] / 35 <= hi, art


def test_mowing_minimum_in_at_only():
    at = E.estimate("garten.rasenmaehen", {"flaeche": 100}, country="AT")
    de = E.estimate("garten.rasenmaehen", {"flaeche": 100}, country="DE")
    assert at["lines_net"] == 50.0 and at["lines"][-1]["description"] == E.MIN_CALLOUT_LABEL
    assert de["min_callout_net"] is None
    assert "Mindestpauschale" not in next(
        n["text_de"] for n in de["notes"] if n["key"] == "mindestpauschale")


def test_mulch_answer_drops_the_mulch_line_only():
    on = E.estimate("garten.beet_anlegen", {"flaeche": 20})
    off = E.estimate("garten.beet_anlegen", {"flaeche": 20, "vlies": False})
    assert "Vlies und Mulchschicht" not in _lines(off)
    plants = lambda r: next(ln for ln in r["lines"] if ln["description"] == "Pflanzen setzen")
    assert plants(on)["unit_price"] == plants(off)["unit_price"]


def test_a_default_answer_may_not_add():
    from schema import JobType, Operation, Question, validate_questions
    job = JobType(key="x.y", trade="garten", label_de="x", unit="m2",
                  setup_hours=(0, 0), typical_size=(1, 2),
                  operations=[Operation("a", "a", "m2", (0.1, 0.2))],
                  guided_form=[Question("q", "q", "choice", options=[("n", "n"), ("j", "j")],
                                        default="j", adds={"j": ["a"]})])
    with pytest.raises(AssertionError, match="default answer adds"):
        validate_questions([job])
    job.guided_form[0].adds = {"n": ["zzz"]}
    job.guided_form[0].default = "j"
    with pytest.raises(AssertionError, match="has not got"):
        validate_questions([job])


def test_generator_harness_mirrors_adds():
    import engine
    from schema import JobType, Operation, Question
    job = JobType(key="x.y", trade="garten", label_de="x", unit="m2",
                  setup_hours=(0, 0), typical_size=(1, 2),
                  operations=[Operation("a", "a", "m2", (0.0, 0.0), material_per_unit=(10, 10))],
                  guided_form=[Question("q", "q", "choice", options=[("n", "n"), ("j", "j")],
                                        default="n", adds={"j": ["a"]})])
    assert engine.estimate(job, 1)["material"] == (0.0, 0.0)
    assert engine.estimate(job, 1, answers={"q": "j"})["material"] == (10.0, 10.0)
