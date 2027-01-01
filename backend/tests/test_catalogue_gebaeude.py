"""Catalogue Wave C, family "Dach, Heizung, Solar & more".

Each finding of the family review (geb-01 … geb-24) pinned to what the
estimator does: every job in its sourced band at default answers, the
questions each job now asks, the PV size curve, the radiator drained once per
job, the chimney sweep out of the Dach picker, and the setup line named for
what it is.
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
FAMILY = ("dach.", "heizung.", "solar.", "kfz.", "fahrrad.", "metallbau.",
          "geruest.", "gutachter.")
JOBS = [j for j in CAT["jobs"] if j["key"].startswith(FAMILY)]
# Heizung audit: the new jobs of audit_heizung.py are tested in
# test_catalogue_audit_heizung.py (many have no band, one or two no source).
import audit_heizung as _audit_heizung  # noqa: E402
# Dach audit: the same for audit_dach.py (test_catalogue_audit_dach.py).
import audit_dach as _audit_dach  # noqa: E402
# Service audit: cars, bicycles and surveyors (test_catalogue_audit_service.py).
import audit_service as _audit_service  # noqa: E402
JOBS = [j for j in JOBS
        if j["key"] not in {a.key for a in _audit_heizung.JOBS + _audit_dach.JOBS
                            + _audit_service.JOBS}]

# Wave E P12-data-dach-bau: a job priced for one country only has no band in
# the other and is not offered there (`estimator.jobs(country=...)`, as the
# Wave D Zählerschrank); the two asbestos jobs have no band at all.
import bau_gold as _p12_bau  # noqa: E402
import dach_gold as _p12_dach  # noqa: E402
P12_JOBS = {j.key for j in _p12_dach.NEW_JOBS + _p12_bau.NEW_JOBS}


def _p12_unpriced(key, country):
    job = E.get_job(key)
    return key in P12_JOBS and not job["market_band_" + country.lower()]


def labels(r):
    return [ln["description"] for ln in r["lines"]]


def notes(r):
    return [n["key"] for n in r["notes"]]


def per_unit(key, qty, country="AT", **answers):
    r = E.estimate(key, {"qty": qty, **answers}, country=country)
    return r["lines_net_before_minimum"] / qty


def test_family_has_fifteen_jobs():
    # Plus the four Heizung templates of catalogue Wave D (heizung_klima.py,
    # tested in test_catalogue_heizung_klima.py), the six heat jobs of
    # Wave E P09a (heizung_gold.py, tested in test_wave_e_p09a.py), the
    # three Solar and Solarthermie jobs of Wave E P09b (solar_gold.py,
    # test_wave_e_p09b.py), and the Wave E P12 jobs of this family.
    assert len(JOBS) == 15 + 4 + 6 + 3 + len([j for j in JOBS if j["key"] in P12_JOBS])


@pytest.mark.parametrize("country", ["AT", "DE"])
@pytest.mark.parametrize("key", [j["key"] for j in JOBS])
def test_every_family_job_lands_in_its_band(key, country):
    b = E.band_check(key, country)
    # Wave E P09a: pellets, FBH fräsen and the Heizungsprüfung, and Wave E
    # P09b: the battery retrofit and the PV cleaning are priced for Germany
    # only (no Austrian page), so not offered in Austria and nothing to check.
    if b is None:
        assert (key, country) in {("heizung.pelletheizung", "AT"),
                                  ("heizung.fbh_fraesen", "AT"),
                                  ("heizung.heizungspruefung", "AT"),
                                  # Heizung audit: the bands were German
                                  # prices; offered without a range.
                                  ("heizung.kaminofen", "AT"), ("dach.kaminkehren", "AT"),
                                  ("solar.speicher_nachruesten", "AT"),
                                  # Dach audit: no reliable Austrian page.
                                  ("metallbau.gelaender", "AT"), ("geruest.standard", "AT"),
                                  ("solar.pv_reinigung", "AT")} or _p12_unpriced(key, country), key
        return
    assert b["ok"], b


@pytest.mark.parametrize("key", [j["key"] for j in JOBS if j["key"] != "dach.kaminkehren"])
def test_every_family_job_asks_its_own_price_drivers(key):
    # geb-01: every job but the regulated chimney sweep asks at least one
    # question of its own, and every non-default answer moves the price.
    job = E.get_job(key)
    own = [q for q in job["guided_form"]
           if not q.get("is_quantity") and q["affects"] not in ("condition", "access")
           and q["key"] != "qty"]
    assert own, key
    # Wave E P09b: a question that only prints a note (the battery's Notstrom
    # wish, the PV cleaning's roof and location, which also sets its
    # interval) must print one; it does not move the price.
    for q in [q for q in own if q["affects"] == "note"]:
        # ... or decide the VAT (`derive`, the PV system above 30 kWp).
        assert q.get("note_if") or q.get("derive"), (key, q["key"])
    # Wave E P12: a question that sets how often the job recurs (the flat
    # roof inspected twice a year) is a driver of the contract, not the price.
    cadence = (job.get("recurrence") or {}).get("cadence_from") or {}
    own = [q for q in own if q["affects"] != "note" and q["key"] not in cadence]
    qty = E.app_open_qty(job)
    base = per_unit(key, qty)
    for q in own:
        # Wave E P09a: the borehole metres and collector area price only
        # the heat source that adds their line (wp_quelle).
        if (key, q["key"]) in {("heizung.waermepumpe", "wp_bohrtiefe"),
                               ("heizung.waermepumpe", "wp_kollektor")}:
            src = {"wp_bohrtiefe": "sole_bohrung", "wp_kollektor": "sole_kollektor"}[q["key"]]
            assert (per_unit(key, qty, wp_quelle=src, **{q["key"]: q["default"] + 2})
                    != per_unit(key, qty, wp_quelle=src)), (key, q["key"])
            continue
        alts = ([o[0] for o in q["options"]] if q["type"] == "choice"
                # A number that sets a line's quantity (Wave D: radiators
                # bled) moves the price when it changes.
                else [q["default"] + 2] if q["type"] == "number" else [True, False])
        moved = [a for a in alts if a != q["default"]
                 and abs(per_unit(key, qty, **{q["key"]: a}) - base) > 0.01]
        assert moved, (key, q["key"])


@pytest.mark.parametrize("key", [j["key"] for j in JOBS])
def test_every_family_job_names_a_source(key):
    # geb-17
    assert E.get_job(key)["sources"], key


def test_pv_price_per_kwp_falls_with_size():
    # geb-03: 42watt.de / VZ NRW 2026 — 4-6 kWp 2,090, 9-10 kWp 1,410,
    # >16 kWp 1,010 EUR/kWp (0 % USt, so net).
    five, ten, sixteen = (per_unit("solar.pv_dach", q, "DE") for q in (5, 10, 16))
    assert 1800 <= five <= 2100
    assert 1300 <= ten <= 1500
    assert 1100 <= sixteen <= 1300
    r = E.estimate("solar.pv_dach", {"qty": 10}, country="DE")
    anmeldung = [ln for ln in r["lines"] if "Netzanmeldung" in ln["description"]]
    assert len(anmeldung) == 1 and anmeldung[0]["qty"] == 1


def test_radiator_system_is_drained_once_per_job():
    # geb-09: the refill was 0.3-0.6 h per radiator; it is now in the setup
    # line, which says so, and no operation repeats it.
    r1 = E.estimate("heizung.heizkoerper", {"qty": 1}, country="DE")
    r4 = E.estimate("heizung.heizkoerper", {"qty": 4}, country="DE")
    assert "Anfahrt, Anlage entleeren, wieder befüllen und entlüften" in labels(r4)
    assert not any("Befüllen" in d for d in labels(r4))
    # Per piece, four radiators cost less than one (clean-invoice: 350-650
    # gross each for Typ 22 incl. Montage).
    assert r4["lines_net_before_minimum"] / 4 < r1["lines_net_before_minimum"]
    assert 294 <= r4["lines_net_before_minimum"] / 4 <= 546


def test_heat_pump_prices_foundation_and_balancing():
    # geb-05: the positions VZ RLP found missing from offers.
    r = E.estimate("heizung.waermepumpe", {}, country="DE")
    text = " | ".join(labels(r))
    assert "Fundament" in text and "Hydraulischer Abgleich" in text
    tank = E.estimate("heizung.waermepumpe", {"wp_altanlage": "oeltank"}, country="DE")
    assert "oeltank_nicht_enthalten" in notes(tank)
    new = E.estimate("heizung.waermepumpe", {"wp_altanlage": "keine"}, country="DE")
    assert "Altanlage demontieren" not in labels(new)


def test_chimney_sweep_left_the_roofer():
    # geb-07: own hidden trade, no building axes, Wien tariff as minimum.
    job = E.get_job("dach.kaminkehren")
    assert job["trade"] == "rauchfangkehrer"
    assert job["condition_axis"] == "none" and job["access_axis"] == "none"
    assert "rauchfangkehrer" not in E.OFFERED_TRADES
    dach_jobs = {k for _key, _name, keys in U.SECTIONS["dach"] for k in keys}
    assert "dach.kaminkehren" not in dach_jobs
    r = E.estimate("dach.kaminkehren", {}, country="AT")
    # Kehrtarif Wien 2026: Mindestjahrestarif 79.77 EUR incl. 20 % USt.
    assert r["lines_net"] == pytest.approx(66.48, abs=0.01)


def test_gutter_prices_the_downpipe_unless_it_stays():
    # geb-13
    with_pipe = E.estimate("dach.rinne", {"qty": 25})
    without = E.estimate("dach.rinne", {"qty": 25, "ri_fallrohr": "ohne"})
    assert any("Fallrohr montieren" in d for d in labels(with_pipe))
    assert not any("Fallrohr montieren" in d for d in labels(without))


def test_flat_roof_scope_decides_removal_and_notes():
    # geb-06: complete renewal prices removal; "nur Abdichtung" is the old
    # 45-80 EUR/m² job and says the removal is not included.
    full = per_unit("dach.flachdach", 125)
    only = E.estimate("dach.flachdach", {"qty": 125, "fd_umfang": "nur_abdichtung"})
    assert 100 <= full <= 160
    assert 45 <= only["lines_net_before_minimum"] / 125 <= 80
    # Dach audit: one note says it with the slope.
    assert "flachdach_nur_abdichtung" in notes(only)


def test_fibre_cement_roof_is_not_removed_by_the_roofer():
    r = E.estimate("dach.ziegel_umdecken", {"dz_altdeckung": "faserzement"})
    assert "Altdeckung abnehmen" not in labels(r)
    assert "faserzement_altdeckung" in notes(r) and "abtransport" not in notes(r)


def test_stove_floor_plate_follows_the_floor_not_the_tier():
    # geb-20
    basic = E.estimate("heizung.kaminofen", {}, tier="basic")
    assert any("Bodenplatte" in d for d in labels(basic))
    tiled = E.estimate("heizung.kaminofen", {"ko_boden": "fest"})
    assert not any("Bodenplatte" in d for d in labels(tiled))
    de = E.estimate("heizung.kaminofen", {}, country="DE")
    text = next(n["text_de"] for n in de["notes"] if n["key"] == "rauchfangkehrer")
    assert "Schornsteinfeger" in text and "Rauchfangkehrer" not in text


@pytest.mark.parametrize("key, label", [
    ("kfz.service_klein", "Fahrzeugannahme und Dokumentation"),
    ("kfz.reifenwechsel", "Fahrzeugannahme und Dokumentation"),
    ("fahrrad.service", "Fahrradannahme und Probefahrt"),
    ("gutachter.bauschaden", "Anfahrt und Unterlagen sichten"),
    ("geruest.standard", "Transport und Anfahrt"),
])
def test_setup_line_says_what_it_is(key, label):
    # geb-18
    r = E.estimate(key, {})
    assert label in labels(r)
    assert E.SETUP_LABEL not in labels(r)


def test_scaffold_has_the_german_minimum():
    # geb-14: meister-job.de Mindestpreis ca. 1,200 EUR (DE).
    r = E.estimate("geruest.standard", {"qty": 80}, country="DE")
    assert r["lines_net"] == pytest.approx(1200, abs=0.01)


def test_railing_measures_once_per_job():
    # geb-11
    r = E.estimate("metallbau.gelaender", {"qty": 9})
    assert not any(ln["description"] == "Aufmaß vor Ort" for ln in r["lines"])
    steel = per_unit("metallbau.gelaender", 9)
    inox = per_unit("metallbau.gelaender", 9, mb_ausfuehrung="edelstahl")
    assert 200 <= steel <= 350 and 350 <= inox <= 600


def test_bike_inspection_sits_in_the_german_survey():
    # geb-16: Canyon survey 2026, 49.30-114.30 EUR gross without parts.
    gross = E.estimate("fahrrad.service", {}, country="DE")["lines_net_before_minimum"] * 1.19
    assert 49.30 + 10 <= gross <= 114.30 + 36
