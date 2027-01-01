"""Fliesen und Boden, catalogue Wave C: priced answers, positions with their
own quantity (`qty_from`), sourced bands.

Run with pytest. Pure catalogue and estimator arithmetic, no database.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "catalogue"))

from services import estimator as E  # noqa: E402

FAMILY = ("fliesen.", "boden.", "abriss.", "maurer.", "steinmetz.", "trockenbau.")
FAMILY = FAMILY + ("estrich.",)
JOBS = [j["key"] for j in E.catalogue()["jobs"] if j["key"].startswith(FAMILY)]
# Wave E P07: priced from German pages only, so not offered in Austria.
DE_ONLY = {"boden.treppe_renovieren", "fliesen.balkon_sanierung", "boden.linoleum",
           "boden.parkett_auffrischen"}

# Wave E P12-data-dach-bau: a job priced for one country only has no band in
# the other and is not offered there (`estimator.jobs(country=...)`, as the
# Wave D Zählerschrank); the two asbestos jobs have no band at all.
import bau_gold as _p12_bau  # noqa: E402
import dach_gold as _p12_dach  # noqa: E402
P12_JOBS = {j.key for j in _p12_dach.NEW_JOBS + _p12_bau.NEW_JOBS}


def _p12_unpriced(key, country):
    job = E.get_job(key)
    return not job["market_band_" + country.lower()] and (
        key in P12_JOBS or country in (job.get("offer_without_band") or ()))


def _lines(r):
    return {ln["description"]: ln for ln in r["lines"]}


def _notes(r):
    return {n["key"] for n in r["notes"]}


@pytest.mark.parametrize("country", ["AT", "DE"])
@pytest.mark.parametrize("job", JOBS)
def test_default_lands_in_its_band(job, country):
    r = E.band_check(job, country)
    if r is None and country == "AT" and job in DE_ONLY:
        return
    if r is None and _p12_unpriced(job, country):
        return
    assert r["ok"], r


def test_fugen_band_is_the_sourced_one_and_no_longer_a_known_miss():
    job = E.get_job("fliesen.fugen_sanieren")
    assert job["market_band_at"] == [25, 60] and job["market_band_de"] == [30, 70]
    umfang = next(q for q in job["guided_form"] if q["key"] == "umfang")
    assert "nur_silikon" not in [v for v, _ in umfang["options"]]
    klein, mittel, gross = (
        E.estimate("fliesen.fugen_sanieren", {"qty": 12, "fliesenformat": f})["lines_net"]
        for f in ("klein", "mittel", "gross"))
    assert klein > mittel > gross


def test_bathroom_floor_adds_the_waterproofing_and_floorboards_the_mat():
    plain = _lines(E.estimate("fliesen.verlegen_boden", {"qty": 20}))
    assert "Verbundabdichtung Nassbereich" not in plain
    assert "Entkopplungsmatte verlegen" not in plain
    bad = E.estimate("fliesen.verlegen_boden", {"qty": 20, "raum": "bad"})
    assert "Verbundabdichtung Nassbereich" in _lines(bad)
    assert "abdichtung_nassbereich" in _notes(bad) and "raum" in bad["answers_applied"]
    dielen = E.estimate("fliesen.verlegen_boden", {"qty": 20, "untergrund": "holzdielen"})
    assert "Entkopplungsmatte verlegen" in _lines(dielen)
    assert "entkopplung_enthalten" in _notes(dielen)


def test_wall_waterproofing_is_the_area_given():
    plain = E.estimate("fliesen.verlegen_wand", {"qty": 20})
    assert "Verbundabdichtung Nassbereich" not in _lines(plain)
    assert "abdichtung_nassbereich" not in _notes(plain)
    sealed = E.estimate("fliesen.verlegen_wand", {"qty": 20, "abdichtung_m2": 6,
                                                  "kantenprofil_lfm": 4, "bohrungen": 3})
    lines = _lines(sealed)
    assert lines["Verbundabdichtung Nassbereich"]["qty"] == 6
    assert lines["Kantenprofil setzen"]["qty"] == 4
    assert lines["Bohrung oder Ausschnitt"]["qty"] == 3
    assert {"abdichtung_m2", "kantenprofil_lfm", "bohrungen"} <= set(sealed["answers_applied"])


def test_silicone_and_skirting_are_priced_per_lfm_of_the_room_edge():
    r = _lines(E.estimate("fliesen.verlegen_boden", {"qty": 25}))
    sil = r["Silikonfugen an Wand und Einbauten"]
    assert sil["unit"] == "lfm" and sil["qty"] == 20.0      # 4 x sqrt(25)
    # German quote: an Austrian one says "Sesselleisten" (Wave D words).
    lam = _lines(E.estimate("boden.laminat", {"qty": 36}, country="DE"))
    assert lam["Sockelleisten montieren"]["qty"] == 24.0     # 4 x sqrt(36)


def test_waterproofing_note_names_each_countrys_standard():
    at = E.estimate("fliesen.abdichtung", {"qty": 10}, country="AT")
    de = E.estimate("fliesen.abdichtung", {"qty": 10}, country="DE")
    t_at = next(n["text_de"] for n in at["notes"] if n["key"] == "abdichtung_nassbereich")
    t_de = next(n["text_de"] for n in de["notes"] if n["key"] == "abdichtung_nassbereich")
    assert "ÖNORM B 3407" in t_at and "DIN" not in t_at
    assert "DIN 18534" in t_de and "ÖNORM" not in t_de


def test_terrace_build_up_and_fall_are_priced():
    base = E.estimate("fliesen.terrasse", {"qty": 20})
    assert "Drainmörtel, Bettung 4-5 cm" in _lines(base)
    for aufbau in ("stelzlager", "splitt"):
        r = _lines(E.estimate("fliesen.terrasse", {"qty": 20, "aufbau": aufbau}))
        assert "Abdichtung und Drainage" not in r and "Drainmörtel, Bettung 4-5 cm" not in r
    flat = E.estimate("fliesen.terrasse", {"qty": 20, "gefaelle_vorhanden": False})
    assert "Gefälleestrich herstellen" in _lines(flat)
    assert "gefaelle" not in _notes(flat) and "gefaelle" in _notes(base)
    assert flat["lines_net"] > base["lines_net"]


def test_thin_bed_answer_removes_the_mortar_bed_and_its_debris():
    unknown = E.estimate("fliesen.entfernen_dickbett", {"qty": 15})
    thin = E.estimate("fliesen.entfernen_dickbett", {"qty": 15, "bett": "duennbett"})
    assert "Mörtelbett abstemmen" in _lines(unknown)
    assert "Mörtelbett abstemmen" not in _lines(thin)
    assert thin["debris_kg"][1] < unknown["debris_kg"][1]
    assert "dickbett_mehraufwand" in _notes(unknown)
    assert "dickbett_mehraufwand" not in _notes(thin)


def test_removal_asbestos_note_follows_the_year_and_the_covering():
    for job in ("fliesen.entfernen_duennbett", "fliesen.entfernen_dickbett"):
        assert "asbest_vor_1990" in _notes(E.estimate(job, {"qty": 10}))
        assert "asbest_vor_1990" in _notes(E.estimate(job, {"qty": 10, "baujahr": 1975}))
        assert "asbest_vor_1990" not in _notes(E.estimate(job, {"qty": 10, "baujahr": 1995}))
    assert "asbest_vor_1990" not in _notes(E.estimate("boden.belag_entfernen", {"qty": 30}))
    pvc = E.estimate("boden.belag_entfernen", {"qty": 30, "belagsart": "pvc_geklebt"})
    assert "asbest_vor_1990" in _notes(pvc)
    assert "Kleberreste entfernen" in _lines(pvc)
    assert "Kleberreste entfernen" not in _lines(E.estimate("boden.belag_entfernen", {"qty": 30}))
    at = next(n["text_de"] for n in pvc["notes"] if n["key"] == "asbest_vor_1990")
    assert "TRGS" not in at          # AT quote: no German rule cited


def test_heated_floor_removal_is_priced_and_noted():
    plain = E.estimate("fliesen.entfernen_duennbett", {"qty": 18})
    fbh = E.estimate("fliesen.entfernen_duennbett", {"qty": 18, "fbh_rohre": True})
    assert fbh["lines_net"] > plain["lines_net"]
    assert "fbh_rohre_schonend" in _notes(fbh) and "fbh_aufheizprotokoll" not in _notes(fbh)


def test_single_tile_replacement_prices_the_tile_and_the_second_visit_once():
    one = E.estimate("fliesen.einzelne_ersetzen", {"qty": 1})
    four = E.estimate("fliesen.einzelne_ersetzen", {"qty": 4})
    assert _lines(one)["Zweiter Termin zum Verfugen"]["qty"] == 1
    assert _lines(four)["Zweiter Termin zum Verfugen"]["qty"] == 1
    own = E.estimate("fliesen.einzelne_ersetzen", {"qty": 1, "ersatz_vorhanden": True})
    assert "Ersatzfliese" in _lines(one) and "Ersatzfliese" not in _lines(own)
    quick = E.estimate("fliesen.einzelne_ersetzen", {"qty": 1, "termine": "schnellkleber"})
    assert "Zweiter Termin zum Verfugen" not in _lines(quick)


def test_parquet_type_decides_the_sanding():
    fertig = _lines(E.estimate("boden.parkett", {"qty": 30}))
    massiv = _lines(E.estimate("boden.parkett", {"qty": 30, "parkettart": "massiv"}))
    assert "Schleifen und versiegeln" not in fertig and "Schleifen und versiegeln" in massiv


def test_supplied_covering_answer_changes_the_note():
    yes = _notes(E.estimate("boden.laminat", {"qty": 30}))
    no = _notes(E.estimate("boden.laminat", {"qty": 30, "belag_bauseits": False}))
    assert "belag_beigestellt" in yes and "belag_enthalten" not in yes
    # Wave E P07 (calc_tool-04): "Nein" prices the laminate now, and says so.
    assert "belag_enthalten" in no and "belag_beigestellt" not in no
    assert "belag_nicht_enthalten" not in no


def test_generator_harness_mirrors_qty_from():
    import engine
    from schema import JobType, Operation, Question
    job = JobType(key="x.y", trade="fliesen", label_de="x", unit="m2",
                  setup_hours=(0, 0), typical_size=(1, 2),
                  operations=[Operation("a", "a", "lfm", (0.0, 0.0), material_per_unit=(1, 1),
                                        qty_from="sqrt:4"),
                              Operation("b", "b", "Stk", (0.0, 0.0), material_per_unit=(10, 10),
                                        qty_from="n")],
                  guided_form=[Question("n", "n", "number", default=0)])
    assert engine.estimate(job, 25)["material"] == (20.0, 20.0)
    assert engine.estimate(job, 25, answers={"n": 2})["material"] == (40.0, 40.0)


def test_qty_from_answer_needs_a_numeric_default():
    """One validation rule for every family's second quantity (merge of the
    Wave C branches): a number question that is not the job's quantity, with
    a default of 0 or more. Fliesen's "opens at 0" and elektrik's positive
    metres both pass; a question with no default does not."""
    from schema import JobType, Operation, Question, validate_questions

    def job(default):
        return JobType(key="x.y", trade="fliesen", label_de="x", unit="m2",
                       setup_hours=(0, 0), typical_size=(1, 2),
                       operations=[Operation("b", "b", "Stk", (0.1, 0.1), qty_from="n")],
                       guided_form=[Question("n", "n", "number", default=default)])
    validate_questions([job(0)])
    validate_questions([job(2)])
    with pytest.raises(AssertionError, match="no numeric default"):
        validate_questions([job(None)])
