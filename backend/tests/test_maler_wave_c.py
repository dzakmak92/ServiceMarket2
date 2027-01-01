"""Catalogue Wave C, Maler: the family re-fitted to its sourced bands.

Each test names the finding it holds in place (catalogue review, scope
Maler). Runs on the shipped catalogue JSON; no DB.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import estimator as E  # noqa: E402

MALER = sorted(j["key"] for j in E.catalogue()["jobs"] if j["key"].startswith("maler."))


def _lines(r):
    return {ln["description"] for ln in r["lines"]}


def _notes(r):
    return {n["key"] for n in r["notes"]}


@pytest.mark.parametrize("job_key", MALER)
@pytest.mark.parametrize("country", ["AT", "DE"])
def test_every_maler_job_opens_inside_its_band(job_key, country):
    """Acceptance of the re-fit: the positions sent, per unit, at the size
    the app opens with and default answers, lie in the sourced band."""
    b = E.band_check(job_key, country)
    # Wave E P06: a new job sourced in one country only has no band (and is
    # not offered) in the other.
    if b is None and job_key in {"maler.mikrozement", "maler.metall_lackieren",
                                 "maler.dachuntersicht"}:
        return
    # Maler audit: offered without a band where no page prices the job.
    if b is None and country in (E.get_job(job_key).get("offer_without_band") or ()):
        return
    assert b["ok"], b


def test_mould_is_split_into_surface_and_plaster(country="AT"):
    """mal-07: the plaster job re-plasters; the surface job does not chip."""
    putz = E.estimate("maler.schimmel_putz", {"flaeche": 6}, country=country)
    assert "Sanier- bzw. Kalkputz auftragen" in _lines(putz)
    assert "Befallenen Putz abschlagen und entsorgen" in _lines(putz)
    flach = E.estimate("maler.schimmelsanierung", {"flaeche": 6}, country=country)
    assert not any("Putz" in d for d in _lines(flach))
    assert "schimmel_nur_oberflaeche" in _notes(flach)


@pytest.mark.parametrize("job_key", ["maler.schimmelsanierung", "maler.schimmel_putz"])
def test_containment_follows_the_area_not_a_tap(job_key):
    """mal-07: "mehr als 0,5 m²" is derived from the area. A posted True on a
    0.4 m² job no longer prints the critical note or prices the Abschottung."""
    small = E.estimate(job_key, {"flaeche": 0.4, "umfang_gross": True})
    assert "schimmel_grossflaechig" not in _notes(small)
    assert "Arbeitsbereich abschotten" not in _lines(small)
    assert small["answers_echo"]["umfang_gross"] is True  # the echo is what was posted
    big = E.estimate(job_key, {"flaeche": 4, "umfang_gross": False})
    assert "schimmel_grossflaechig" in _notes(big)
    assert "Arbeitsbereich abschotten" in _lines(big)
    form = E.survey(job_key)["form"]
    assert "umfang_gross" not in {q["key"] for q in form}


def test_austrian_mould_note_does_not_cite_the_german_authority():
    at = E.estimate("maler.schimmelsanierung", {"flaeche": 4}, country="AT")
    de = E.estimate("maler.schimmelsanierung", {"flaeche": 4}, country="DE")
    pick = lambda r: next(n["text_de"] for n in r["notes"]  # noqa: E731
                          if n["key"] == "schimmel_grossflaechig")
    assert "Umweltbundesamt" not in pick(at)
    assert "Umweltbundesamt" in pick(de)


def test_facade_cleaning_treats_algae_and_impregnates_only_on_request():
    """mal-10."""
    base = E.estimate("maler.fassade_reinigen", {"qty": 150}, country="AT")
    assert "Algen- und Biozidbehandlung" in _lines(base)
    assert not any("Imprägn" in d for d in _lines(base))
    imp = E.estimate("maler.fassade_reinigen", {"qty": 150, "impraegnierung": True},
                     country="AT")
    extra = (imp["lines_net"] - base["lines_net"]) / 150
    assert 4.0 <= extra <= 8.0, extra   # REPORT 4.2: 4-8 EUR/m² when chosen
    dust = E.estimate("maler.fassade_reinigen", {"qty": 150, "verschmutzung": "staub"})
    assert "Algen- und Biozidbehandlung" not in _lines(dust)


def test_facade_height_is_charged_once_and_masking_is_priced():
    """mal-11, mal-09."""
    form = {q["key"] for q in E.survey("maler.fassade")["form"]}
    assert "hoehe" in form and "access" not in form
    r = E.estimate("maler.fassade", {"qty": 150})
    assert "Fenster, Türen und Boden abdecken" in _lines(r)
    assert "fassade_ausbessern" in _notes(r)


def test_crack_repair_and_stripping_say_what_is_not_in_the_price():
    """mal-09."""
    assert "anstrich_nach_rissen" in _notes(E.estimate("maler.risse_sanieren", {}))
    assert "nachspachteln_nicht_enthalten" in _notes(E.estimate("maler.tapete_entfernen", {}))


@pytest.mark.parametrize("job_key", ["maler.innenanstrich", "maler.decke",
                                     "maler.wohnung_komplett", "maler.spachteln_q3",
                                     "maler.spachteln_q4"])
def test_room_height_is_asked_and_priced(job_key):
    """mal-12."""
    low = E.estimate(job_key, {"raumhoehe": "bis_2_60"})["lines_net"]
    high = E.estimate(job_key, {"raumhoehe": "ueber_3_20"})["lines_net"]
    assert high > low * 1.10


def test_new_woodchip_is_not_hung_over_old():
    """mal-14."""
    q = next(q for q in E.survey("maler.tapezieren")["form"] if q["key"] == "untergrund")
    assert "raufaser" not in {v for v, _ in q["options"]}


def test_a_fence_is_cheaper_per_m2_than_a_timber_facade():
    """mal-15: daibau.at Holzzaun 7.50-20 against Holzfassade 15-30 EUR/m²."""
    zaun = E.estimate("maler.holzschutz", {"qty": 60, "bauteil": "zaun"})["lines_net"]
    fassade = E.estimate("maler.holzschutz", {"qty": 60, "bauteil": "fassade"})["lines_net"]
    assert zaun < fassade


def test_wall_area_field_says_it_is_wall_area():
    """Calculator study: floor area typed here quoted 38 % of the walls."""
    q = next(q for q in E.survey("maler.innenanstrich")["form"] if q.get("is_quantity"))
    assert q["key"] == "wandflaeche" and "nicht Bodenfläche" in q["label_de"]
    assert E.estimate("maler.innenanstrich", {"qty": 40})["qty"] == 40   # old callers


def test_small_job_premium_is_not_sent_as_if_it_were_a_factor():
    """mal-13."""
    assert "small_job_premium" not in E.estimate("maler.schimmelsanierung", {})["job"]
    assert "small_job_premium" not in E.survey("maler.schimmelsanierung")["job"]


@pytest.mark.parametrize("job_key", ["maler.tuer_lackieren", "maler.heizkoerper_lackieren",
                                     "maler.holzfenster_streichen"])
def test_piece_jobs_are_banded_per_piece(job_key):
    """E5 / jrn-04: two windows are not compared against the price of one."""
    assert E.get_job(job_key)["band_basis"] == "per_unit"


def test_piece_answers_move_the_price():
    """E15: the new lacquer questions are price drivers, not notes."""
    def net(job, **a):
        return E.estimate(job, {"anzahl": 2, **a})["lines_net"]
    assert net("maler.holzfenster_streichen", fenstertyp="kastenfenster") > \
        net("maler.holzfenster_streichen")
    assert net("maler.holzfenster_streichen", seiten="nur_innen") < \
        net("maler.holzfenster_streichen")
    assert net("maler.tuer_lackieren", seiten="einseitig") < net("maler.tuer_lackieren")
    assert net("maler.tuer_lackieren", tuerart="kassette_glas") > net("maler.tuer_lackieren")
    assert net("maler.heizkoerper_lackieren", baulaenge="ueber_1m") > \
        net("maler.heizkoerper_lackieren")
