"""Wave E P08-data-sanitaer: the new Sanitär jobs and the Vorwand on the WC.

  sanitaer-06/-07/-17  Hebeanlage, Rückstausicherung, Enthärtungsanlage and
                       the Wartung each installation starts
  sanitaer-08          Legionellenprüfung, per sampling point, DE only
  critic               Leckortung as its own job, optional insurance report
  elektrik-06          Durchlauferhitzer
  sanitaer-01          Stand-WC to wall-hung: the Vorwand lines, which stay
                       when the customer supplies the WC
  sanitaer-04/-11/-15/-16  Gäste-WC, Duschwanne, the small AT jobs, Küche
  sanitaer-09          the German lead ban on the lead answer

No database: pytest or `python -m pytest tests/test_sanitaer_wave_e.py`.
"""
import sys
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

from services import catalogue_ui as U, estimator as E, recurring_offer  # noqa: E402

CAT = E.catalogue()
JOBS = {j["key"]: j for j in CAT["jobs"]}

DE_ONLY = ["sanitaer.hebeanlage", "sanitaer.hebeanlage_wartung", "sanitaer.rueckstausicherung",
           "sanitaer.rueckstau_wartung", "sanitaer.enthaertung", "sanitaer.enthaertung_wartung",
           "sanitaer.legionellenpruefung", "sanitaer.durchlauferhitzer", "sanitaer.gaeste_wc"]
AT_ONLY = ["sanitaer.eckventil", "sanitaer.siphon", "sanitaer.armatur_reparatur",
           "sanitaer.bidet", "sanitaer.kuechenanschluss"]
BOTH = ["sanitaer.leckortung", "sanitaer.duschwanne_tausch"]
NEW = DE_ONLY + AT_ONLY + BOTH


def _offered(country):
    return {j["key"] for j in E.jobs(country=country)}


def _keys(est):
    return [ln["rate_key"].rsplit(".", 1)[-1] for ln in est["lines"]]


# ── offered where a page prices them, and inside that band ──────────────

def test_a_job_is_offered_only_where_a_page_prices_it():
    at, de = _offered("AT"), _offered("DE")
    for k in DE_ONLY:
        assert k in de and k not in at, k
    for k in AT_ONLY:
        assert k in at and k not in de, k
    for k in BOTH:
        assert k in at and k in de, k


@pytest.mark.parametrize("key", NEW)
def test_every_new_job_holds_its_band_at_every_answer_band(key):
    for country in ("AT", "DE"):
        for r in E.band_checks(key, country) if hasattr(E, "band_checks") else [E.band_check(key, country)]:
            if r:
                assert r["ok"], r


@pytest.mark.parametrize("key", NEW)
def test_every_new_job_has_structured_sources_words_and_a_lead_form(key):
    j = JOBS[key]
    assert j["sources"] and all(s.get("url", "").startswith("https://") and s.get("as_of")
                                for s in j["sources"])
    assert j.get("buyer_questions") and j.get("photo_requests")
    assert any(U.search_match(w, U.search_words(j)) for w in [j["label_de"]])


@pytest.mark.parametrize("query,key", [
    ("Hebeanlage", "sanitaer.hebeanlage"), ("Rückstauklappe", "sanitaer.rueckstausicherung"),
    ("Enthärtungsanlage", "sanitaer.enthaertung"), ("Legionellenprüfung", "sanitaer.legionellenpruefung"),
    ("Leckortung", "sanitaer.leckortung"), ("Durchlauferhitzer", "sanitaer.durchlauferhitzer"),
    ("Gäste-WC renovieren", "sanitaer.gaeste_wc"), ("Duschtasse tauschen", "sanitaer.duschwanne_tausch"),
    ("Eckventil tropft", "sanitaer.eckventil"), ("Brauchwasserwärmepumpe", "sanitaer.boiler"),
])
def test_customer_words_find_the_new_jobs(query, key):
    hits = [k for k, j in JOBS.items() if U.search_match(query, U.search_words(j))]
    assert key in hits, (query, hits)


# ── installation, then its Wartung ──────────────────────────────────────

QUOTE = {"customer_id": "c-1", "net_total": D("3000.00"),
         "decided_at": datetime(2026, 12, 20, 10, tzinfo=timezone.utc)}


@pytest.mark.parametrize("install,service,months", [
    ("sanitaer.hebeanlage", "sanitaer.hebeanlage_wartung", 12),
    ("sanitaer.rueckstausicherung", "sanitaer.rueckstau_wartung", 6),
    ("sanitaer.enthaertung", "sanitaer.enthaertung_wartung", 12),
])
def test_an_installation_offers_its_wartung_priced_as_the_visit(install, service, months):
    rec = JOBS[install]["recurrence"]
    assert rec["service_job"] == service and rec["first_after_months"] == months
    s = recurring_offer.suggest(QUOTE, [{"job_key": install, "answers": {}}],
                                today=QUOTE["decided_at"].date(), country="DE")[0]
    assert s["job_key"] == service
    assert s["price_single"] == round(E.estimate(service, {}, country="DE")["lines_net"], 2)
    assert any(c["job_key"] == service for c in JOBS[install]["cross_sell"])


def test_the_intervals_come_from_the_building_and_the_norm():
    hw = JOBS["sanitaer.hebeanlage_wartung"]["recurrence"]
    assert recurring_offer.schedule_for(hw, {"hw_objekt": "efh"})[0] == "yearly"
    assert recurring_offer.schedule_for(hw, {"hw_objekt": "mfh"}) == ("every_n_months", 6)
    assert recurring_offer.schedule_for(hw, {"hw_objekt": "gewerbe"}) == ("every_n_months", 3)
    rw = JOBS["sanitaer.rueckstau_wartung"]["recurrence"]
    assert (rw["cadence"], rw["interval_months"]) == ("every_n_months", 6)
    lg = JOBS["sanitaer.legionellenpruefung"]["recurrence"]
    assert recurring_offer.schedule_for(lg, {"lg_objekt": "wohnen"}) == ("every_n_months", 36)
    assert recurring_offer.schedule_for(lg, {"lg_objekt": "gewerbe"}) == ("every_n_months", 12)


def test_the_installation_says_the_wartung_is_not_in_it():
    est = E.estimate("sanitaer.hebeanlage", {}, country="DE")
    assert "hebeanlage_wartung" in JOBS["sanitaer.hebeanlage"]["note_keys"]
    assert not any("artung" in ln["description"] for ln in est["lines"])


# ── answers ─────────────────────────────────────────────────────────────

def test_legionella_is_priced_per_sampling_point_with_one_call_out():
    four = E.estimate("sanitaer.legionellenpruefung", {"lg_stellen": 4}, country="DE")
    six = E.estimate("sanitaer.legionellenpruefung", {"lg_stellen": 6}, country="DE")
    probe = lambda e: next(ln for ln in e["lines"] if ln["rate_key"].endswith(".probe"))  # noqa: E731
    anfahrt = lambda e: next(ln for ln in e["lines"] if ln["rate_key"].endswith(".anfahrt"))  # noqa: E731
    assert probe(four)["qty"] == 4 and probe(six)["qty"] == 6
    assert anfahrt(four)["qty"] == anfahrt(six)["qty"] == 1
    assert anfahrt(four)["unit_price"] == anfahrt(six)["unit_price"]
    befund = E.estimate("sanitaer.legionellenpruefung", {"lg_befund": True}, country="DE")
    assert "gefaehrdung" in _keys(befund) and "gefaehrdung" not in _keys(four)


def test_leak_detection_report_and_tracer_gas():
    base = E.estimate("sanitaer.leckortung", {}, country="AT")
    report = E.estimate("sanitaer.leckortung", {"lo_bericht": True}, country="AT")
    gas = E.estimate("sanitaer.leckortung", {"lo_verfahren": "tracergas"}, country="AT")
    assert "bericht" not in _keys(base) and "bericht" in _keys(report)
    assert report["lines_net"] > base["lines_net"] and gas["lines_net"] > base["lines_net"]
    assert any(c["job_key"] == "sanitaer.rohrbruch" for c in JOBS["sanitaer.leckortung"]["cross_sell"])


def test_supplied_products_drop_only_the_product():
    for key, q in [("sanitaer.enthaertung", "en_liefert"), ("sanitaer.durchlauferhitzer", "dh_liefert")]:
        own = E.estimate(key, {}, country="DE")
        cust = E.estimate(key, {q: "kunde"}, country="DE")
        assert "geraet" in _keys(own) and "geraet" not in _keys(cust)
        assert set(_keys(own)) - {"geraet"} == set(_keys(cust)) - {"geraet"}


def test_new_three_phase_supply_is_the_electricians_line():
    est = E.estimate("sanitaer.durchlauferhitzer", {"dh_neu": True}, country="DE")
    line = next(ln for ln in est["lines"] if ln["rate_key"].endswith(".zuleitung"))
    # 1.75 h at the German Elektrik mid rate (62-112 = 87), not the Sanitär one.
    assert line["unit_price"] == round(1.75 * 87, 2)


# ── sanitaer-01: the Vorwand ────────────────────────────────────────────

VORWAND = {"vorwandelement", "betaetigungsplatte", "vorwand_montage", "anschluss_umbau"}


@pytest.mark.parametrize("country,default", [("AT", 652.65), ("DE", 626.29)])
def test_the_wc_swap_default_does_not_move(country, default):
    est = E.estimate("sanitaer.wc_tauschen", {}, country=country)
    assert abs(est["lines_net"] - default) < 0.5
    assert not VORWAND & set(_keys(est))


@pytest.mark.parametrize("country", ["AT", "DE"])
def test_the_conversion_is_its_vorwand_lines_and_they_stay_when_the_customer_supplies(country):
    umbau = E.estimate("sanitaer.wc_tauschen", {"montageart": "umbau_wandhaengend"}, country=country)
    kunde = E.estimate("sanitaer.wc_tauschen", {"montageart": "umbau_wandhaengend",
                                                "liefert": "kunde"}, country=country)
    assert VORWAND <= set(_keys(umbau)) and VORWAND <= set(_keys(kunde))
    assert "keramik" in _keys(umbau) and "keramik" not in _keys(kunde)
    # No hidden uplift left on the hours: the montage line is the swap's.
    plain = E.estimate("sanitaer.wc_tauschen", {}, country=country)
    m = lambda e: next(ln for ln in e["lines"] if ln["rate_key"].endswith(".montage"))  # noqa: E731
    assert m(umbau)["unit_price"] == m(plain)["unit_price"]
    assert kunde["lines_net"] >= 600
    bc = E.band_check("sanitaer.wc_tauschen", country, {"montageart": "umbau_wandhaengend"})
    assert bc["ok"], bc


# ── sanitaer-04: the Gäste-WC ───────────────────────────────────────────

def test_the_full_guest_toilet_adds_the_frame_wall_and_all_tiles():
    teil = E.estimate("sanitaer.gaeste_wc", {}, country="DE")
    komplett = E.estimate("sanitaer.gaeste_wc", {"gw_umfang": "komplett"}, country="DE")
    assert "fliesen_teil" in _keys(teil) and "fliesen_teil" not in _keys(komplett)
    assert {"vorwand", "fliesen_komplett", "fliesen_abbruch", "elektro", "maler"} <= set(_keys(komplett))
    assert komplett["lines_net"] > teil["lines_net"]


# ── sanitaer-09: the German lead ban ────────────────────────────────────

def test_the_lead_answer_names_the_german_ban_in_germany_only():
    n = CAT["notes"]["bleirohre_vor_1970"]
    assert "12. Januar 2026" in E.note_text(n, "DE")
    assert "12. Januar 2026" not in E.note_text(n, "AT")
