"""Catalogue Wave A data fixes: each finding pinned to what the estimator does.

E13 the generator's question validator, E14 notes against the priced lines,
E19 the German PV zero rate, E21 quantity help in every language, and the
model fixes for the E-Befund, the outdoor socket, the wallbox FI, the office
cleaning band, garden debris and the sofa.
"""
import asyncio
import json
import re
import string
import sys
from dataclasses import replace
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "tools" / "catalogue"))

from services import catalogue_ui as U  # noqa: E402
from services import estimator as E  # noqa: E402

import alljobs  # noqa: E402
import note_claims  # noqa: E402
from schema import Operation as Op, Question as Q, validate_questions  # noqa: E402

CAT = json.loads((BACKEND / "data" / "estimation_catalogue.json").read_text())
JOBS = {j.key: j for j in alljobs.ALL_JOBS}


def notes(r):
    return [n["key"] for n in r["notes"]]


def labels(r):
    return " | ".join(ln["description"] for ln in r["lines"])


# ── E13: the validator ──────────────────────────────────────────────────

def _job_with(q, **pricing):
    job = replace(JOBS["elektrik.aussensteckdose"], guided_form=[q])
    for k, v in pricing.items():
        setattr(q, k, v)
    return job


def test_validator_rejects_a_choice_default_that_is_not_an_option():
    q = Q("x", "X", "choice", affects="variant", options=[("a", "A"), ("b", "B")], default="c")
    with pytest.raises(AssertionError, match="not one of its options"):
        validate_questions([_job_with(q)])


def test_validator_rejects_a_missing_choice_default():
    q = Q("x", "X", "choice", affects="variant", options=[("a", "A")], default=None)
    with pytest.raises(AssertionError, match="x"):
        validate_questions([_job_with(q)])


def test_validator_sees_a_bool_default_priced_under_its_string_key():
    # Tables are keyed "True"/"False" as in the JSON; a True default with an
    # uplift on "True" used to pass because the check looked up True.
    q = Q("x", "X", "bool", affects="variant", default=True)
    job = _job_with(q, uplift={"True": (0.1, 0.2)})
    with pytest.raises(AssertionError, match="default answer"):
        validate_questions([job])


def test_the_catalogue_itself_validates():
    validate_questions(alljobs.ALL_JOBS)


def test_no_choice_or_bool_question_ships_without_a_default():
    missing = [(j["key"], q["key"]) for j in CAT["jobs"] for q in j["guided_form"]
               if q["type"] in ("choice", "bool") and q.get("default") is None]
    assert missing == []


# ── E14: notes agree with the price ─────────────────────────────────────

def test_every_scope_note_holds_in_every_answer_state():
    assert note_claims.check(alljobs.ALL_JOBS, CAT["notes"]) == []


def test_the_claims_check_catches_an_unpriced_inclusion():
    job = replace(JOBS["fliesen.verlegen_boden"], note_keys=["abdichtung_nassbereich"])
    problems = note_claims.check([job], CAT["notes"])
    assert any("abdichtung_nassbereich" in p for p in problems)


def test_the_claims_check_catches_an_exclusion_that_is_priced():
    # Wave C (fl-02): the wall job no longer prices a whole-wall Abdichtung
    # by default, so the waterproofing job itself is the one that does.
    job = replace(JOBS["fliesen.abdichtung"], note_keys=["abdichtung_nicht_enthalten"])
    problems = note_claims.check([job], CAT["notes"])
    assert any("abdichtung_nicht_enthalten" in p for p in problems)


def test_a_new_scope_note_without_a_claim_fails():
    problems = note_claims.check([], {"neu": {"de": "Die Reinigung ist enthalten."}})
    assert problems and "no entry" in problems[0]


def test_bathroom_tiling_promises_only_the_waterproofing_it_prices():
    # Wave C (fl-01/fl-02) replaced "nicht enthalten" with the position: a
    # bathroom floor prices the Verbundabdichtung, and the wall prices the
    # area the customer gives, none by default.
    r = E.estimate("fliesen.verlegen_boden", {"qty": 8, "raum": "bad"})
    assert "abdichtung_nassbereich" in notes(r) and "abdichtung" in labels(r).lower()
    assert "abdichtung_nicht_enthalten" not in notes(r)
    wohn = E.estimate("fliesen.verlegen_boden", {"qty": 8})
    assert "abdichtung_nassbereich" not in notes(wohn)
    assert "abdichtung" not in labels(wohn).lower()
    wand = E.estimate("fliesen.verlegen_wand", {"qty": 8, "raum": "bad"})
    assert "abdichtung_nassbereich" not in notes(wand)
    assert "abdichtung" not in labels(wand).lower()
    wand = E.estimate("fliesen.verlegen_wand", {"qty": 8, "raum": "bad", "abdichtung_m2": 3})
    assert "abdichtung_nassbereich" in notes(wand) and "abdichtung" in labels(wand).lower()


def test_scaffold_note_follows_the_answer():
    noetig = E.estimate("maler.fassade", {"qty": 150, "geruest": "noetig"})
    bauseits = E.estimate("maler.fassade", {"qty": 150, "geruest": "bauseits"})
    # Wave E P06 (maler-01): the scaffold is priced now, and the note says so.
    assert "geruest_enthalten" in notes(noetig)
    assert "geruest_erforderlich" not in notes(noetig)
    assert "geruest_nicht_enthalten" not in notes(noetig)
    assert "geruest_nicht_enthalten" in notes(bauseits)
    assert "geruest_enthalten" not in notes(bauseits)
    # Unanswered = the default "noetig", noted as such.
    assert "geruest_enthalten" in notes(E.estimate("maler.fassade", {"qty": 150}))


def test_painter_surcharges_are_called_included():
    r = E.estimate("maler.innenanstrich", {"qty": 40, "farbwechsel": True, "nikotin": True})
    texts = " ".join(n["text_de"] for n in r["notes"])
    assert "gesondert ausgewiesen" not in texts
    assert "im Preis berücksichtigt" in texts
    hk = E.estimate("maler.heizkoerper_lackieren", {"demontage": True})
    assert "heizkoerper_demontage" in notes(hk)
    assert "Abmontieren" not in " ".join(n["text_de"] for n in hk["notes"])


def test_flat_roof_no_longer_claims_disposal_it_does_not_price():
    # Catalogue Wave C (geb-06): the default is now the complete renewal,
    # which prices the removal and its disposal; the claim this test guards
    # (no disposal note without disposal) now holds on the "on the existing
    # roof" answers, and the default prices what its note says.
    # Dach audit: for the waterproofing alone one note says it with the slope.
    for scope, note in (("auf_bestand", "rueckbau_nicht_enthalten"),
                        ("nur_abdichtung", "flachdach_nur_abdichtung")):
        r = E.estimate("dach.flachdach", {"fd_umfang": scope})
        assert r["disposal"][1] == 0
        assert "abtransport" not in notes(r) and note in notes(r)
        assert "nicht enthalten" in CAT["notes"][note]["de"]
    full = E.estimate("dach.flachdach", {})
    assert full["disposal"][1] > 0
    assert "abtransport" in notes(full) and "rueckbau_nicht_enthalten" not in notes(full)


def test_pest_control_follow_up_is_not_promised():
    r = E.estimate("reinigung.schaedlinge", {})
    text = next(n["text_de"] for n in r["notes"] if n["key"] == "nachkontrolle")
    assert "nicht enthalten" in text


def test_sofa_transport_is_priced_and_supplied_fabric_drops_the_fabric():
    r = E.estimate("polster.sofa", {})
    assert "Abholung und Rücklieferung" in labels(r)
    own = E.estimate("polster.sofa", {"stoff_bauseits": True})
    assert "Bezugsstoff" not in labels(own)
    assert own["total_net"][1] < r["total_net"][1]
    assert "stoff_bauseits" in notes(own)


def test_wallbox_fi_is_a_position_and_an_existing_one_removes_it():
    need = E.estimate("elektrik.wallbox", {"fi_vorhanden": False})
    have = E.estimate("elektrik.wallbox", {"fi_vorhanden": True})
    assert "FI-Schutzschalter" in labels(need) and "FI-Schutzschalter" not in labels(have)
    assert have["total_net"][1] < need["total_net"][1]
    assert "fi_typ_b" in notes(need) and "fi_typ_b" not in notes(have)


# ── per-country legal wording ───────────────────────────────────────────

def _text(r, key):
    return next(n["text_de"] for n in r["notes"] if n["key"] == key)


def test_wallbox_grid_notice_cites_nav_in_germany_only():
    de = _text(E.estimate("elektrik.wallbox", {}, country="DE"), "netzbetreiber_meldung")
    at = _text(E.estimate("elektrik.wallbox", {}, country="AT"), "netzbetreiber_meldung")
    assert "§ 19 Abs. 2 NAV" in de and "12 kVA" in de
    assert "NAV" not in at and "11 kW" not in at


def test_barrier_free_funding_is_per_country_and_dated():
    de = _text(E.estimate("sanitaer.wanne_zu_dusche", {}, country="DE"), "foerderung_barrierefrei")
    at = _text(E.estimate("sanitaer.wanne_zu_dusche", {}, country="AT"), "foerderung_barrierefrei")
    assert "Stand 12/2026" in de and "4.180" in de and "§ 40 Abs. 4 SGB XI" in de
    assert "KfW" not in at and "Pflegefonds" not in at


def test_smoke_alarm_note_claims_no_universal_duty():
    t = _text(E.estimate("elektrik.rauchmelder", {}), "rauchmelder_pflicht")
    assert "in allen" not in t


def test_survey_uses_the_country_wording():
    de = E.survey("elektrik.wallbox", "DE")["always_notes"]
    assert any("NAV" in n["de"] for n in de)
    plain = E.survey("elektrik.wallbox")["always_notes"]
    assert not any("NAV" in n["de"] for n in plain)


# ── E19: German PV zero rate ────────────────────────────────────────────

def test_pv_in_germany_up_to_30_kwp_is_zero_rated():
    r = E.estimate("solar.pv_dach", {"qty": 10}, country="DE")
    assert r["vat_treatment"] == "zero"
    assert {ln.get("tax_treatment") for ln in r["lines"]} == {"zero"}
    assert "nullsteuersatz_pv" in notes(r)


def test_pv_above_30_kwp_keeps_the_standard_rate_and_says_why():
    r = E.estimate("solar.pv_dach", {"qty": 40}, country="DE")
    assert r["vat_treatment"] is None
    assert not any(ln.get("tax_treatment") for ln in r["lines"])
    assert "pv_ust_pruefen" in notes(r)


def test_pv_in_austria_is_untouched():
    r = E.estimate("solar.pv_dach", {"qty": 10}, country="AT")
    assert r["vat_treatment"] is None and "nullsteuersatz_pv" not in notes(r)


def test_route_vat_follows_the_job():
    from routes import estimate_routes as R
    own = {"rate": 19.0, "treatment": "standard", "country": "DE", "final": False}
    assert R._job_vat(own, {"vat_treatment": "zero"})["rate"] == 0.0
    assert R._job_vat(own, {"vat_treatment": None}) == own
    klein = {**own, "rate": 0.0, "treatment": "kleinunternehmer", "final": True}
    assert R._job_vat(klein, {"vat_treatment": "zero"}) == klein
    at = {**own, "rate": 20.0, "country": "AT"}
    assert R._job_vat(at, {"vat_treatment": "zero"}) == at


def test_a_quote_line_marked_zero_resolves_to_zero():
    from services import tax_rules as T
    ctx = T.TaxContext(supplier_country="DE", customer_country="DE",
                       customer_is_business=False, customer_has_valid_vat_id=False,
                       customer_is_bauleister=False, supplier_is_kleinunternehmer=False)
    assert T.resolve_treatment(ctx, requested="zero") == "zero"
    assert T.vat_rate("zero", "DE") == 0.0


# ── E21: quantity help in every language ────────────────────────────────

def _fields(fmt):
    return {f for _, f, _, _ in string.Formatter().parse(fmt) if f}


@pytest.mark.parametrize("fmt_id", sorted(U.QTY_HELP))
def test_qty_help_placeholders_match_german(fmt_id):
    row = U.QTY_HELP[fmt_id]
    want = _fields(row["de"])
    for lang, text in row.items():
        assert _fields(text) == want, (fmt_id, lang, text)


def test_english_quantity_help_names_the_typical_size():
    q = next(q for q in E.survey("fliesen.verlegen_boden")["form"] if q.get("is_quantity"))
    out = U.decorate_question(q, "en")
    assert re.match(r"Typically \d", out["help"]), out["help"]


# ── one-line model fixes ────────────────────────────────────────────────

def test_e_befund_is_one_per_installation_and_circuits_scale_hours():
    base = E.estimate("elektrik.e_befund", {})
    big = E.estimate("elektrik.e_befund", {"stromkreise": "ueber_24"})
    assert base["total_net"][1] < 600
    assert base["total_net"][1] < big["total_net"][1] < 2 * base["total_net"][1]


def test_outdoor_socket_without_wall_passage_drops_the_passage():
    yes = E.estimate("elektrik.aussensteckdose", {"durchbruch": True})
    no = E.estimate("elektrik.aussensteckdose", {"durchbruch": False})
    assert "Wanddurchführung" in labels(yes) and "Wanddurchführung" not in labels(no)
    assert "mauerdurchbruch" not in notes(no)


def test_office_cleaning_is_priced_per_visit_not_per_month():
    r = E.estimate("reinigung.unterhalt_buero", {"qty": 240, "frequenz": "dreimal"})
    per_m2_month = r["lines_net"] * 13 / 240
    # Market: 1.50-3.50 EUR/m2 per month net (meister-job.de, 02.09.2026).
    assert 1.2 <= per_m2_month <= 4.0, per_m2_month
    assert "unterhalt_monatlich" in notes(r)


def test_garden_trenches_closed_with_their_own_soil_cart_nothing_away():
    assert E.estimate("garten.bewaesserung", {"qty": 300})["debris_kg"][1] == 0
    drain = E.estimate("garten.drainage", {"qty": 35})["debris_kg"][1]
    hedge = E.estimate("garten.hecke_pflanzen", {"qty": 35})["debris_kg"][1]
    assert drain <= 35 * 270 and hedge <= 35 * 80


def test_unanswered_questions_are_noted_at_their_default():
    r = E.estimate("elektrik.aussensteckdose", {})
    assert "mauerdurchbruch" in notes(r)  # default: Wanddurchführung nötig


def test_therme_overdue_service_costs_more():
    a = E.estimate("sanitaer.therme_wartung", {"letzte": "unter_2j"})
    b = E.estimate("sanitaer.therme_wartung", {"letzte": "ueber_2j"})
    assert b["total_net"][1] > a["total_net"][1]
