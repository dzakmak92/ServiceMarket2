"""Wave C merge: what joining the eight family branches had to settle.

* A job without a condition or access axis carries no hidden default uplift,
  and its price did not move when the uplift went (it was folded into the
  job's own hours).
* A yes/no answer reads the same whether it arrives as True, "true", "ja" or
  1 — in the uplifts, drops, adds and notes alike, in the estimator and in the
  generator's harness.
* Two data reviews: the PV system line says what its amount is, and the AT
  band of the WC swap is the swap's, not a Badsanierung's.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "catalogue"))

from services import estimator as E  # noqa: E402
from services.answer_match import answer_key, by_answer  # noqa: E402

JOBS = {j["key"]: j for j in E.catalogue()["jobs"]}
NO_COND = sorted(k for k, j in JOBS.items() if j["condition_axis"] == "none")
NO_ACC = sorted(k for k, j in JOBS.items() if j["access_axis"] == "none")


# ── a) no axis, no uplift ────────────────────────────────────────────────

# Default positions (lines_net_before_minimum per unit at the app's opening
# quantity, net, AT) measured on the family branches before the fix. The fold
# keeps every one of them; ±1 % is the brief's tolerance.
BEFORE_AT = {
    "sanitaer.notdienst_anfahrt": 117.26, "sanitaer.rohrreinigung_wc": 242.93,
    "sanitaer.kamerabefahrung": 197.65, "sanitaer.armatur": 375.57,
    "elektrik.stoerungssuche": 266.9, "elektrik.e_befund": 266.68,
    "elektrik.herdanschluss": 162.25, "schluessel.tueroeffnung": 117.27,
    "dach.kaminkehren": 52.44, "umzug.wohnung": 45.25,
    "reinigung.schaedlinge": 215.81, "montage.stunde": 60.68,
    "montage.moebel": 115.89, "gutachter.bauschaden": 1236.6,
}
# Wave E P03 (handwerker_klein-02): the Regiestunde is no longer folded
# (axes.FITTED_WITHOUT_HIDDEN_UPLIFT), so it bills 1.0 h per hour ordered.
BEFORE_AT["montage.stunde"] = 52.08
# Wave E P05 (service-14): the Türöffnung's AT hours fitted to AK Wien's
# Werktag-zugefallen mean (133.22 gross / 1.2 = 111).
BEFORE_AT["schluessel.tueroeffnung"] = 111.18
# Montage audit: the Austrian hours of a move fitted to regionalsuche.at
# (22.7.2025: four rooms and more 1,200-1,800 EUR), which the old price
# of 1,810 EUR net for 40 m³ was above; now 1,359 EUR net.
BEFORE_AT["umzug.wohnung"] = 33.97


def test_the_axis_none_jobs_are_the_ones_measured():
    assert set(BEFORE_AT) <= set(NO_COND)
    # Wave D added seven service templates without a condition axis
    # (Heizung und Klima, axes.FITTED_WITHOUT_HIDDEN_UPLIFT).
    # Wave E P08-data-sanitaer: twelve Sanitär service, repair and
    # plant-room jobs (sanitaer_gold_a/_b.py, axes._P08_SERVICE).
    # Wave E P09a: three more (Wartung, Öltank, Heizungsprüfung).
    # Wave E P09b: + the battery retrofit and the PV-Anlagencheck.
    # Wave E P12: the three Grabmal jobs (axes.JOB_AXES) and the two
    # Gutachter jobs (asbestos sampling, iSFP) have neither axis.
    # Wave E P13: the Minibagger hour (garten.erdarbeiten_regie), priced per
    # hour ordered, has neither (fitted without the hidden uplift; its hour
    # line is uplift-exempt).
    p12 = {"steinmetz.grabmal_neu", "steinmetz.nachbeschriftung", "steinmetz.grabmal_abbau",
           "asbest.probe_analyse", "gutachter.energieberatung_isfp"}
    assert p12 <= set(NO_COND) and p12 <= set(NO_ACC)
    # Wave E P14-data-service added eleven service templates without one
    # (tools/catalogue/service_gold.py; Teppichwäsche keeps the soiling axis)
    # and twelve without an access axis.
    # Maler audit: the painter's Regie hour has no condition axis; WDVS and
    # Dachuntersicht price their scaffold and lost the access axis that
    # charged for it again.
    # Elektrik audit: a new house is no occupied flat (neither axis), a mast or
    # lightning conductor sits outside (no condition), and the twelve new jobs
    # ask what slows them themselves; a site supply has no access axis.
    audit_e = {
        "elektrik.neubau_haus", "elektrik.blitzschutz", "elektrik.blitzschutz_pruefung",
        "elektrik.sat_anlage"}
    assert audit_e <= set(NO_COND)
    # Garten audit: see tests/test_catalogue_audit_garten.py for the new jobs;
    # the surface cleaning and the clearing ask for the dirt and the growth
    # themselves, and a load of cuttings has no ground.
    import audit_garten
    garten = {j.key for j in audit_garten.JOBS} | {
        "garten.pflaster_reinigung", "garten.gruenschnitt_abholung", "garten.garten_roden"}
    # Sanitär audit: seventeen new jobs, tests/test_catalogue_audit_sanitaer.py.
    import audit_sanitaer
    # Heizung audit: thirty more, tests/test_catalogue_audit_heizung.py; the
    # PV cleaning asks how the modules are reached and lost the access axis.
    import audit_heizung
    # Dach audit: 28 more (test_catalogue_audit_dach.py); gutter cleaning and
    # the roof inspection ask how the roof is reached and how steep it is.
    import audit_dach
    # Bau audit: 23 more (test_catalogue_audit_bau.py).
    import audit_bau
    # Holz audit: 33 more (test_catalogue_audit_holz.py); a front door and a
    # garage door stand at ground level and ask for no floor.
    import audit_holz
    # Montage audit: 17 more (test_catalogue_audit_montage.py); a clearance
    # asks for the floor itself and lost the access axis.
    import audit_montage
    # Fliesen/Boden audit: twelve more (test_catalogue_audit_fliesenboden.py).
    import audit_fliesenboden
    # Service audit: 35 more (test_catalogue_audit_service.py).
    import audit_service
    new = garten | {j.key for j in (audit_sanitaer.JOBS + audit_heizung.JOBS
                                    + audit_dach.JOBS + audit_bau.JOBS + audit_holz.JOBS
                                    + audit_montage.JOBS + audit_fliesenboden.JOBS
                                    + audit_service.JOBS)} | {
        "umzug.entruempelung",
        # They ask for the place or the height with a question of their own.
        "kfz.service_klein", "kfz.reifenwechsel", "fahrrad.service",
        "reinigung.fenster", "reinigung.graffiti",
        "haustuer.tausch", "garagentor.tausch", "garagentor.service",
        "solar.pv_reinigung", "dach.rinne_reinigen", "dach.wartung"}
    no_cond, no_acc = set(NO_COND) - new, set(NO_ACC) - new
    assert (len(no_cond) == 23 + 7 + 12 + 3 + 2 + len(p12) + 1 + 11 + 1 + 4 + 12
            and len(no_acc) == 7 + 2 + len(p12) + 1 + 12 + 2 + 2)


@pytest.mark.parametrize("job", sorted(set(NO_COND) | set(NO_ACC)))
def test_a_job_without_an_axis_has_no_uplift_for_it(job):
    j = JOBS[job]
    est = E.estimate(job, {}, country="AT")
    if j["condition_axis"] == "none":
        assert est["condition"] is None
    if j["access_axis"] == "none":
        assert est["access"] is None
    # Without the questions there is nothing for an uplift to come from:
    # every labour line is at 1.0 unless one of the job's own answers moved it.
    if j["condition_axis"] == "none" and j["access_axis"] == "none":
        assert all(abs((ln.get("uplift") or 1.0) - 1.0) < 1e-9 for ln in est["lines"]), \
            [(ln["rate_key"], ln.get("uplift")) for ln in est["lines"]]
    # And a posted answer for the axis the job does not have changes nothing.
    hard = E.estimate(job, {"condition": "altbau_bewohnt", "access": "enge_treppe"},
                      country="AT")
    if j["condition_axis"] == "none" and j["access_axis"] == "none":
        assert hard["lines_net"] == est["lines_net"]


def test_a_job_with_an_axis_still_takes_the_default_uplift():
    est = E.estimate("maler.innenanstrich", {"qty": 50}, country="AT")
    assert est["condition"] == "renovierung_leer"
    assert any(abs(ln.get("uplift", 1) - 1.185) < 1e-6 for ln in est["lines"])


@pytest.mark.parametrize("job,before", sorted(BEFORE_AT.items()))
def test_the_default_price_did_not_move(job, before):
    # The sweep's tariff has no Austrian band any more (Heizung audit), so its
    # price comes from the estimate itself.
    bc = E.band_check(job, "AT")
    value = bc["value"] if bc else E.estimate(job, {"qty": 1}, country="AT")[
        "lines_net_before_minimum"]
    assert abs(value - before) <= before * 0.01, (value, before)


def test_the_fold_reached_exactly_the_jobs_without_an_axis():
    import alljobs
    folded = set(alljobs.NONE_AXIS_FOLDED)
    # The access default (eg_oder_lift) costs 0, so a job whose only missing
    # axis is access has nothing to fold; a condition-"none" job always has.
    # Jobs added after the merge were fitted without the hidden uplift and
    # have nothing to fold (Wave D, axes.FITTED_WITHOUT_HIDDEN_UPLIFT).
    import axes
    expected = {j.key for j in alljobs.ALL_JOBS if j.condition_axis == "none"
                and j.key not in axes.FITTED_WITHOUT_HIDDEN_UPLIFT}
    assert folded == expected


def test_the_harness_prices_an_axis_none_job_without_the_uplift():
    import alljobs
    import engine
    job = next(j for j in alljobs.ALL_JOBS if j.key == "umzug.wohnung")
    a = engine.estimate(job, 40, condition="renovierung_leer")
    b = engine.estimate(job, 40, condition="altbau_bewohnt", access="enge_treppe")
    assert a["total"] == b["total"]
    factor = job.hours_factor["AT"]   # Montage audit
    assert a["setup"] == pytest.approx([h * factor for h in job.setup_hours])


# ── b) yes/no answers ────────────────────────────────────────────────────

@pytest.mark.parametrize("given,key", [
    (True, "True"), (False, "False"), ("true", "True"), ("False", "False"),
    ("ja", "True"), ("Nein", "False"), (" yes ", "True"), ("no", "False"),
    (1, "True"), (0, "False"), ("1", "True"), ("0", "False"),
    ("vielleicht", "vielleicht"),
])
def test_a_yes_no_answer_has_one_key(given, key):
    assert answer_key("bool", given) == key


def test_a_choice_keeps_its_literal_ja_nein():
    assert answer_key("choice", "nein") == "nein"
    assert by_answer("choice", {"nein": ["x"]}, "nein") == ["x"]
    assert by_answer("choice", {"False": ["x"]}, "nein") is None


def _lines(est):
    return {ln["rate_key"].rsplit(".", 1)[-1] for ln in est["lines"]}


@pytest.mark.parametrize("yes,no", [("ja", "nein"), ("true", "false"), (1, 0), ("1", "0")])
def test_string_booleans_price_like_booleans(yes, no):
    # adds: the Fensterbank is only priced on a yes.
    t = E.estimate("fenster.tausch", {"qty": 3, "fensterbank": True})
    s = E.estimate("fenster.tausch", {"qty": 3, "fensterbank": yes})
    f = E.estimate("fenster.tausch", {"qty": 3, "fensterbank": no})
    assert s["lines_net"] == t["lines_net"] and "fensterbank" in _lines(s)
    assert "fensterbank" not in _lines(f)
    # adds on a no: a cooker without a supply line gets one.
    base = E.estimate("elektrik.herdanschluss", {"vorhanden": False})
    assert E.estimate("elektrik.herdanschluss", {"vorhanden": no})["lines_net"] == base["lines_net"]
    assert "zuleitung" in _lines(E.estimate("elektrik.herdanschluss", {"vorhanden": no}))
    # drops: wallpaper the customer supplies is not priced, and says so.
    d = E.estimate("maler.designtapete", {"qty": 20, "material_bauseits": yes})
    assert d["lines_net"] == E.estimate(
        "maler.designtapete", {"qty": 20, "material_bauseits": True})["lines_net"]
    assert "tapete_bauseits_moeglich" in [n["key"] for n in d["notes"]]
    # uplift + note_if: nicotine is priced and noted.
    n = E.estimate("maler.innenanstrich", {"qty": 50, "nikotin": yes})
    assert n["lines_net"] == E.estimate(
        "maler.innenanstrich", {"qty": 50, "nikotin": True})["lines_net"]
    assert n["lines_net"] > E.estimate("maler.innenanstrich", {"qty": 50, "nikotin": no})["lines_net"]


def test_the_harness_reads_string_booleans_too():
    import alljobs
    import engine
    job = next(j for j in alljobs.ALL_JOBS if j.key == "fenster.tausch")
    assert engine.estimate(job, 3, answers={"fensterbank": "ja"})["total"] == \
        engine.estimate(job, 3, answers={"fensterbank": True})["total"]
    assert engine.estimate(job, 3, answers={"fensterbank": "nein"})["total"] == \
        engine.estimate(job, 3, answers={"fensterbank": False})["total"]


# ── c) data reviews ──────────────────────────────────────────────────────

def test_the_pv_fixed_costs_are_named_lines():
    # Heizung audit: one "Fixkosten" line of 4,550 EUR became three that say
    # what they are; together they cost the same (test_catalogue_audit_heizung).
    ops = {o["key"]: o for o in JOBS["solar.pv_dach"]["operations"]}
    assert "system" not in ops and {"ac", "ac_material", "planung"} <= set(ops)
    assert ops["ac"]["qty_from"] == "once"
    assert all(ops[k]["fee_net"] for k in ("ac_material", "planung"))   # a fee counts once
    assert "beim Netzbetreiber" not in ops["planung"]["label_de"]
    assert "Netzbetreiber-Entgelte" in ops["planung"]["label_de"]


def test_the_wc_swap_band_is_a_swap_not_a_bathroom():
    j = JOBS["sanitaer.wc_tauschen"]
    assert j["market_band_at"] == [600, 1513]
    for c in ("AT", "DE"):
        assert E.band_check("sanitaer.wc_tauschen", c)["ok"]
