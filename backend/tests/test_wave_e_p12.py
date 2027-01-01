"""Catalogue Wave E P12-data-dach-bau.

  dach_fassade-01   the asbestos removal on a Faserzement roof is priced, so
                    that roof never costs less than a tiled one
  dach_fassade-07   the gutter cleaning recurs once a year in late autumn,
                    and a new gutter starts that cycle
  innenausbau-10    the Statiker on a load-bearing wall opening, dropped on a
                    non-load-bearing one
  critic            the asbestos notes point at a job the buyer can book
  all new jobs      every band holds at its opening size; the jobs that
                    existed price their defaults as before
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "catalogue"))

from services import estimator as E  # noqa: E402

CAT = E.catalogue()
JOBS = {j["key"]: j for j in CAT["jobs"]}

NEW_JOBS = [
    "dach.rinne_reinigen", "dach.reparatur", "dach.wartung", "dach.reinigung",
    "dach.schneefang", "dach.begruenung", "ueberdachung.terrassendach",
    "ueberdachung.carport", "ueberdachung.lamellenpergola",
    "montage.ueberdachung_bausatz", "vordach.montage", "dach.gaube",
    "daemmung.oberste_geschossdecke", "daemmung.kellerdecke", "daemmung.kerndaemmung",
    "daemmung.zwischensparren", "maurer.horizontalsperre",
    "maurer.kellerabdichtung_innen", "maurer.kellerabdichtung_aussen", "putz.innenputz",
    "putz.fassade_verputzen", "beton.kernbohrung", "beton.bodenplatte",
    "abriss.entkernung", "abriss.gebaeude", "asbest.probe_analyse",
    "asbest.sanierung_boden", "steinmetz.grabmal_neu", "steinmetz.nachbeschriftung",
    "steinmetz.grabmal_abbau", "gutachter.energieberatung_isfp",
]


def _total_mid(r):
    lo, hi = r["total_net"]
    return (lo + hi) / 2


@pytest.mark.parametrize("key", NEW_JOBS)
def test_new_job_is_complete(key):
    job = JOBS[key]
    assert job["label_de"]
    assert job["guided_form"], key
    assert job.get("buyer_questions") and 2 <= len(job["buyer_questions"]) <= 4, key
    assert job.get("photo_requests"), key
    for c in ("AT", "DE"):
        r = E.estimate(key, country=c)
        assert r["total_net"][0] > 0, (key, c)


@pytest.mark.parametrize("key", NEW_JOBS)
def test_new_bands_hold(key):
    import alljobs  # noqa: F401  (the generator's own jobs)
    import engine
    job = next(j for j in alljobs.ALL_JOBS if j.key == key)
    for c in ("AT", "DE"):
        for r in engine.band_checks(job, c):
            assert r["ok"], (key, c, r)


@pytest.mark.parametrize("country", ["AT", "DE"])
def test_faserzement_roof_costs_at_least_a_tiled_one(country):
    base = {"qty": 165}
    tiles = E.estimate("dach.ziegel_umdecken", {**base, "dz_altdeckung": "ziegel"},
                       country=country)
    fibre = E.estimate("dach.ziegel_umdecken", {**base, "dz_altdeckung": "faserzement"},
                       country=country)
    assert _total_mid(fibre) >= _total_mid(tiles)
    assert "faserzement_altdeckung" in [n["key"] for n in fibre["notes"]]
    assert fibre["debris_kg"][0] > 0


def test_faserzement_note_is_country_specific():
    note = CAT["notes"]["faserzement_altdeckung"]
    assert "TRGS 519" in note["de"]
    assert "TRGS" not in note["de_country"]["AT"]
    assert "enthalten" in note["de"] and "nicht enthalten" not in note["de"]


@pytest.mark.parametrize("country", ["AT", "DE"])
def test_defaults_of_the_roofing_and_drywall_jobs_unchanged(country):
    """The options added to jobs that existed cost nothing at their defaults
    (the band snapshot before and after, 2026-12-24)."""
    # Dach audit: plus the old battens, which were laid new but never removed.
    before = {("dach.ziegel_umdecken", "AT"): (13373.72, 28303.43),
              ("dach.ziegel_umdecken", "DE"): (14038.12, 29231.71)}
    r = E.estimate("dach.ziegel_umdecken", {"qty": 165}, country=country)
    assert tuple(r["total_net"]) == pytest.approx(before[("dach.ziegel_umdecken", country)])
    dz = next(q for q in JOBS["dach.ziegel_umdecken"]["guided_form"]
              if q["key"] == "dz_daemmung")
    assert dz["default"] == "unbekannt"


@pytest.mark.parametrize("country", ["AT", "DE"])
def test_statiker_on_load_bearing_opening_only(country):
    tragend = E.estimate("maurer.durchbruch", {"wand": "tragend"}, country=country)
    nicht = E.estimate("maurer.durchbruch", {"wand": "nichttragend"}, country=country)
    def has(r):
        return any("Statiker" in ln["description"] for ln in r["lines"])
    assert has(tragend)
    assert not has(nicht)
    assert "statik_enthalten" in [n["key"] for n in tragend["notes"]]


def test_gutter_cleaning_recurs_and_follows_a_new_gutter():
    rec = JOBS["dach.rinne_reinigen"]["recurrence"]
    assert rec["cadence"] == "yearly" and rec["price_from_quote"]
    assert rec["season_months"] == [10, 11]
    inst = JOBS["dach.rinne"]["recurrence"]
    assert inst["service_job"] == "dach.rinne_reinigen"
    assert inst["first_after_months"] == 12


def test_flat_roof_inspection_twice_a_year():
    rec = JOBS["dach.wartung"]["recurrence"]
    flat = rec["cadence_from"]["dw_dachart"]["flachdach"]
    assert flat == {"cadence": "every_n_months", "interval_months": 6}


def test_asbestos_notes_point_at_the_sampling_job():
    for key in ("asbest_vor_1990", "asbest_bauteile_vor_1990"):
        assert CAT["notes"][key]["target_job_key"] == "asbest.probe_analyse"
    for key in ("asbest.probe_analyse", "asbest.sanierung_boden"):
        assert not JOBS[key].get("market_band_de") and not JOBS[key].get("market_band_at")


def test_no_invented_band_without_a_figure():
    """A country with a band has at least one figured source for it."""
    for key in NEW_JOBS:
        job = JOBS[key]
        for c, band in (("AT", job.get("market_band_at")), ("DE", job.get("market_band_de"))):
            if not band:
                continue
            figured = [s for s in job["sources"]
                       if isinstance(s, dict) and s.get("figure")
                       and s.get("country") in (c, "AT+DE")]
            assert figured, (key, c)


def test_catalogue_file_is_the_generated_one():
    on_disk = json.loads((ROOT / "data" / "estimation_catalogue.json").read_text())
    assert {j["key"] for j in on_disk["jobs"]} >= set(NEW_JOBS)
