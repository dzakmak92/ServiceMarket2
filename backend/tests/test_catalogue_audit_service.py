"""Reinigung, KFZ, Fahrrad and Gutachter audit, 1 January 2027
(tools/catalogue/audit_service.py and the corrected jobs of the four trades)."""
import json
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "tools" / "catalogue"))

import audit_service  # noqa: E402
from routes import estimate_routes as R  # noqa: E402
from services import calculator_public as CP  # noqa: E402
from services import catalogue_export as X  # noqa: E402
from services import catalogue_i18n as I  # noqa: E402
from services import catalogue_ui as U  # noqa: E402
from services import estimate_links as L  # noqa: E402
from services import estimator as E  # noqa: E402

CAT = json.loads((BACKEND / "data" / "estimation_catalogue.json").read_text())
JOBS = {j["key"]: j for j in CAT["jobs"]}
NEW = [j.key for j in audit_service.JOBS]
TRADES = ("reinigung", "kfz", "fahrrad", "gutachter")
COUNTRIES = ("AT", "DE")
# The Austrian and the German vehicle inspection.
ONE_COUNTRY = {"kfz.pickerl": "AT", "kfz.hu_au": "DE"}


def est(key, country="AT", **answers):
    return E.estimate(key, answers, country=country)


def net(key, country="AT", **answers):
    return est(key, country, **answers)["lines_net_before_minimum"]


def texts(r):
    return " | ".join(ln["description"] for ln in r["lines"])


def notes(r):
    return [n["key"] for n in r["notes"]]


# ── New jobs ─────────────────────────────────────────────────────────────
def test_the_new_jobs_are_shipped():
    assert len(NEW) == len(set(NEW)) == 35
    assert set(NEW) <= set(JOBS)


@pytest.mark.parametrize("country", COUNTRIES)
@pytest.mark.parametrize("key", NEW)
def test_a_new_job_is_priced(key, country):
    job = JOBS[key]
    if ONE_COUNTRY.get(key, country) != country:
        assert not E.priced_in(job, country)
        return
    assert E.priced_in(job, country), key
    assert net(key, country) > 0
    for row in E.band_checks(key, country):
        assert row["ok"], row
    if not job["market_band_" + country.lower()]:
        assert country in job["offer_without_band"]
        # Each has one page with single prices for that country, not a range.
        if (key, country) not in {("fahrrad.platten", "AT"), ("kfz.aufbereitung", "DE")}:
            assert E.confidence_for(job, country) == "low"


@pytest.mark.parametrize("key", NEW)
def test_a_new_job_is_complete(key):
    job = JOBS[key]
    assert job["aliases_de_at"] and job["aliases_de_de"]
    assert 2 <= len(job["buyer_questions"]) <= 4 and job["photo_requests"]
    assert job["sources"] or job["confidence"] == "low"
    have = I.translated_keys()
    shown = [job["label_de"]] + [o["label_de"] for o in job["operations"]]
    note_keys = list(job["note_keys"])
    for q in job["guided_form"]:
        shown.append(q["label_de"])
        shown += [label for _v, label in q.get("options") or []]
        shown += [t for row in (q.get("op_labels") or {}).values() for t in row.values()]
        note_keys += (q.get("note_if") or {}).values()
    shown += [q["label_de"] for q in job["buyer_questions"]] + job["photo_requests"]
    for n in note_keys:
        shown += [CAT["notes"][n]["de"], *(CAT["notes"][n].get("de_country") or {}).values()]
    assert not [s for s in shown if s not in have]


@pytest.mark.parametrize("trade", TRADES)
def test_every_visible_job_of_the_trade_has_a_section(trade):
    placed = [k for _s, _t, keys in U.SECTIONS[trade] for k in keys]
    visible = {j["key"] for j in E.jobs(include_hidden=True)
               if j["trade"] == trade and not j.get("hidden")}
    assert visible <= set(placed) and len(placed) == len(set(placed))


@pytest.mark.parametrize("trade", TRADES)
def test_every_help_line_is_translated(trade):
    for key, job in JOBS.items():
        if job["trade"] != trade or job.get("hidden"):
            continue
        for q in E.survey(key)["form"]:
            shown = U.decorate_question(q, "en")
            if shown.get("help_de"):
                assert shown["help"] != shown["help_de"], (key, q["key"])


def test_every_answer_of_the_four_trades_can_be_priced():
    for key, job in JOBS.items():
        if job["trade"] not in TRADES:
            continue
        for q in job["guided_form"]:
            values = ([v for v, _ in q["options"]] if q["type"] == "choice" else
                      [True, False] if q["type"] == "bool" else [0, 3])
            for v in values:
                for c in COUNTRIES:
                    assert net(key, c, **{q["key"]: v}) > 0, (key, q["key"], v)


# ── Bicycle repairs at 10 % in Austria ───────────────────────────────────
OWN_AT = {"rate": 20.0, "treatment": "standard", "country": "AT"}


def test_a_bicycle_repair_is_taxed_at_ten_percent_in_austria():
    r = est("fahrrad.service")
    assert r["vat_treatment"] == "reduced" and "fahrrad_ust" in notes(r)
    assert {ln["tax_treatment"] for ln in r["lines"]} == {"reduced"}
    vat = R._job_vat(OWN_AT, r)
    assert vat["rate"] == 10.0 and vat["treatment"] == "reduced"
    assert L.gross_of(r) == pytest.approx(r["lines_net"] * 1.10, abs=0.01)


def test_more_material_than_work_stays_at_the_normal_rate():
    # A cassette and a chain cost more than fitting them.
    r = est("fahrrad.antrieb", fa_kassette=True, fa_kettenblatt=True)
    assert r["vat_treatment"] is None and "fahrrad_ust_pruefen" in notes(r)
    assert R._job_vat(OWN_AT, r) == OWN_AT
    assert L.gross_of(r) == pytest.approx(r["lines_net"] * 1.20, abs=0.01)


def test_the_reduced_rate_is_austrian_and_not_for_small_businesses():
    r = est("fahrrad.service", "DE")
    assert r["vat_treatment"] is None and not {"fahrrad_ust", "fahrrad_ust_pruefen"} & set(notes(r))
    at = est("fahrrad.service")
    small = {"rate": 0.0, "treatment": "kleinunternehmer", "country": "AT"}
    german = {"rate": 19.0, "treatment": "standard", "country": "DE"}
    assert R._job_vat(small, at) == small and R._job_vat(german, at) == german


def test_only_bicycle_repairs_carry_the_rule():
    marked = {k for k, j in JOBS.items() if j.get("vat_treatment_at")}
    # Reading out a motor is a service on electronics; it stays at 20 %.
    assert marked == {k for k, j in JOBS.items() if j["trade"] == "fahrrad"} - {
        "fahrrad.ebike_diagnose"}
    assert X._vat(JOBS["fahrrad.service"], "AT")["rate"] == 10.0
    assert X._vat(JOBS["fahrrad.service"], "DE")["rate"] == 19.0
    assert X._vat(JOBS["kfz.bremsen"], "AT")["rate"] == 20.0


# ── Minimum per visit, and contracts without one ─────────────────────────
@pytest.mark.parametrize("country,low", [("AT", 55.0), ("DE", 56.8)])
def test_one_window_is_not_an_eighteen_euro_visit(country, low):
    r = est("reinigung.fenster", country, anzahl=1)
    assert r["lines_net_before_minimum"] < 25
    assert r["lines_net"] == pytest.approx(low, abs=0.1)


@pytest.mark.parametrize("key", ["reinigung.hausbetreuung", "reinigung.unterhalt_buero",
                                 "reinigung.ordination", "kfz.aufbereitung"])
def test_a_contract_visit_is_not_topped_up(key):
    r = est(key)
    assert r["lines_net"] == r["lines_net_before_minimum"]


# ── A contract holds one visit per period ────────────────────────────────
@pytest.mark.parametrize("key,q", [("reinigung.unterhalt_buero", "frequenz"),
                                   ("reinigung.ordination", "op_frequenz")])
def test_three_visits_a_week_are_not_sold_as_one(key, q):
    rec = JOBS[key]["recurrence"]
    assert rec["cadence"] is None
    assert rec["cadence_from"][q] == {"woechentlich": "weekly", "dreimal": None,
                                      "taeglich": None}


# ── Cleaning ─────────────────────────────────────────────────────────────
def test_a_garage_is_swept_by_a_machine():
    # ÖNORM D 2050: 641-3,548 m²/h; it was 0.022-0.05 h/m², 21 to 54 hours.
    r = est("reinigung.tiefgarage", flaeche=850)
    kehren = next(ln for ln in r["lines"] if ln["description"].startswith("Maschinell kehren"))
    op = next(o for o in JOBS["reinigung.tiefgarage"]["operations"] if o["key"] == "kehren")
    assert op["hours_per_unit"] == [0.3, 0.7]  # per 100 m²
    assert kehren["qty"] == 8.5 and kehren["unit"] == "100 m²"
    assert "waschen" not in kehren["description"]
    wet = texts(est("reinigung.tiefgarage", verfahren="nass"))
    assert "Scheuersaugmaschine" in wet and "Maschinell kehren" not in wet


def test_a_full_garage_costs_further_trips():
    assert "Weitere Anfahrten" in texts(est("reinigung.tiefgarage", belegung="belegt"))
    assert "Weitere Anfahrten" not in texts(est("reinigung.tiefgarage"))


@pytest.mark.parametrize("country", COUNTRIES)
def test_a_roof_window_does_not_move_the_glass_roof(country):
    def roof(**a):
        r = est("reinigung.fenster", country, anzahl=18, fe_glasdach_m2=20, **a)
        return sum(ln["qty"] * ln["unit_price"] for ln in r["lines"] if "Glasdach" in ln["description"])
    assert roof() > 0
    assert roof(art="dachfenster") == roof() == roof(rahmen=False) == roof(bauschluss=True)


def test_the_reach_note_follows_the_answer():
    for key, q in (("reinigung.fenster", "fe_zugang"), ("reinigung.graffiti", "gf_zugang")):
        assert "erreichbarkeit" in notes(est(key))
        lift = notes(est(key, **{q: "buehne"}))
        assert "erreichbarkeit" not in lift and "hoehe_hilfsmittel" in lift


def test_graffiti_does_not_promise_one_method():
    assert "Lösemittel" not in texts(est("reinigung.graffiti"))


def test_construction_clean_has_the_two_prices_of_its_page():
    rough = est("reinigung.bauendreinigung", "DE", flaeche=150, bauphase="grob")
    assert 2 <= rough["lines_net"] / 150 <= 4          # meister-job.de, net
    assert "Feinreinigung" not in texts(rough) and "Fenster" not in texts(rough)
    without = est("reinigung.bauendreinigung", fenster_mit=False)
    assert "Fenster" not in texts(without)
    assert without["lines_net"] < est("reinigung.bauendreinigung")["lines_net"]


def test_a_staircase_grows_with_its_floors():
    # ÖNORM D 2050 Tab. 1: 65 m²/h, about 25 m² a floor.
    low, mid, high = (net("reinigung.hausbetreuung", geschosse=g)
                      for g in ("bis_3", "bis_6", "ueber_6"))
    assert mid / low > 1.35 and high / low > 1.8
    assert net("reinigung.hausbetreuung", hs_breite="ab_5") > low


def test_a_handover_clean_is_dearer_and_asks_for_the_oven():
    base = net("reinigung.grundreinigung")
    assert net("reinigung.grundreinigung", gr_anlass="endreinigung") > base
    for q in ("gr_backofen", "gr_kuehlschrank", "gr_balkon"):
        assert net("reinigung.grundreinigung", **{q: True}) > base


def test_upholstery_has_no_doubled_journey():
    job = JOBS["reinigung.polstermoebel"]
    assert not job.get("hours_factor")
    assert "pm_moebelart" not in {q["key"] for q in job["guided_form"]}
    assert net("reinigung.polstermoebel", pm_matratzen=1) > net("reinigung.polstermoebel")


@pytest.mark.parametrize("country", COUNTRIES)
@pytest.mark.parametrize("art", ["maschine", "hand", "seide"])
def test_each_kind_of_rug_has_its_own_range(country, art):
    form = {q["key"]: q for q in JOBS["reinigung.teppichwaesche"]["guided_form"]}
    if art not in [v for v, _ in form["tw_art"]["options"]]:
        art = form["tw_art"]["default"]
    r = est("reinigung.teppichwaesche", country, tw_flaeche=7.5, tw_art=art)
    lo, hi = r["market_band"]
    assert lo * 7.5 <= r["lines_net"] <= hi * 7.5


def test_hard_floor_care_is_offered_without_a_range():
    job = JOBS["reinigung.hartboden_grund"]
    assert not job.get("hidden")
    for c in COUNTRIES:
        assert E.priced_in(job, c) and E.confidence_for(job, c) == "low"


# ── Pests ────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("answers", [{"schaedling": "marder"}, {"sb_methode": "waerme"}])
def test_what_is_priced_after_a_visit_quotes_the_visit(answers):
    r = est("reinigung.schaedlinge", **answers)
    assert not [ln for ln in r["lines"] if ln["description"].startswith("Behandlung")]
    assert CP.after_visit(JOBS["reinigung.schaedlinge"], answers)
    assert not CP.after_visit(JOBS["reinigung.schaedlinge"], {})


def test_the_second_treatment_replaces_its_note():
    assert "nachkontrolle" in notes(est("reinigung.schaedlinge"))
    both = est("reinigung.schaedlinge", sb_nachbehandlung=True)
    assert "nachkontrolle_enthalten" in notes(both) and "nachkontrolle" not in notes(both)
    first = net("reinigung.schaedlinge")
    assert both["lines_net"] < 2 * first


def test_wasps_are_one_job():
    form = {q["key"]: q for q in JOBS["reinigung.schaedlinge"]["guided_form"]}
    assert "wespen" not in [v for v, _ in form["schaedling"]["options"]]


@pytest.mark.parametrize("country", COUNTRIES)
def test_a_nest_behind_a_scaffold_is_not_the_cheapest(country):
    easy = net("schaedlinge.wespennest", country)
    assert net("schaedlinge.wespennest", country, wn_lage="geruest") >= net(
        "schaedlinge.wespennest", country, wn_lage="dach") > easy
    job = JOBS["schaedlinge.wespennest"]
    assert CP.after_visit(job, {"wn_lage": "geruest"}) and CP.after_visit(job, {"wn_art": "hornissen"})


def test_a_sunday_nest_costs_the_surcharge_of_the_page():
    base = net("schaedlinge.wespennest")
    assert 67 <= base <= 120
    assert net("schaedlinge.wespennest", wn_termin="sonntag") - base == pytest.approx(26, abs=0.01)
    assert not JOBS["schaedlinge.wespennest"].get("emergency_capable")


# ── Cars and bicycles ────────────────────────────────────────────────────
@pytest.mark.parametrize("key,q", [("kfz.service_klein", "kfz_ort"),
                                   ("kfz.reifenwechsel", "kfz_ort"),
                                   ("fahrrad.service", "fr_ort")])
def test_going_to_the_customer_is_a_line(key, q):
    r = est(key, **{q: "vor_ort"})
    assert "Anfahrt zum Kunden" in texts(r)
    assert "Anfahrt zum Kunden" not in texts(est(key))
    assert r["lines_net"] - est(key)["lines_net"] > 20


def test_the_large_bicycle_service_is_twice_the_small_one():
    # Decathlon AT: 69.99 and 139.99 EUR.
    small, large = net("fahrrad.service"), net("fahrrad.service", fr_umfang="gross")
    assert 1.8 <= large / small <= 2.2


def test_a_tyre_change_says_what_is_done_and_what_is_not():
    r = est("kfz.reifenwechsel", kfz_leistung="reifen")
    assert "Felgen montieren" in texts(r) and "reifen_zubehoer" in notes(r)
    assert "rdks_sensoren" not in notes(est("kfz.reifenwechsel"))
    assert "rdks_sensoren" in notes(est("kfz.reifenwechsel", kfz_rdks=True))


def test_the_pickerl_and_the_hu_stay_in_their_country():
    assert E.priced_in(JOBS["kfz.pickerl"], "AT") and not E.priced_in(JOBS["kfz.pickerl"], "DE")
    assert E.priced_in(JOBS["kfz.hu_au"], "DE") and not E.priced_in(JOBS["kfz.hu_au"], "AT")
    assert "Mai 2027" in CAT["notes"]["pickerl_fristen"]["de"]
    assert CAT["notes"]["pickerl_fristen"]["countries"] == ["AT"]


# ── Surveyors ────────────────────────────────────────────────────────────
def test_the_damage_report_has_the_pages_range():
    job = JOBS["gutachter.bauschaden"]
    assert job["market_band_at"] == [667, 2083] and job["market_band_de"] == [672, 2101]
    more = est("gutachter.bauschaden", ga_umfang="mehrere")
    base = est("gutachter.bauschaden")

    def report(r):
        return next(ln["qty"] * ln["unit_price"] for ln in r["lines"] if "Gutachten" in ln["description"])
    assert report(more) > report(base)


def test_an_asbestos_sample_promises_no_finding():
    r = est("asbest.probe_analyse", "DE")
    assert "Befund" not in texts(r)
    assert "1993" in " ".join(n["text_de"] for n in r["notes"])
    assert net("asbest.probe_analyse", ap_weitere=2) > net("asbest.probe_analyse")


def test_the_energy_advice_names_the_grant():
    text = " ".join(n["text_de"] for n in est("gutachter.energieberatung_isfp", "DE")["notes"])
    assert "650 €" in text and "850 €" in text and "42watt" not in text


def test_a_valuation_gives_no_household_credit():
    # BMF letter of 9.11.2016, Rdnr. 20.
    for key in NEW:
        if key.startswith("gutachter."):
            assert JOBS[key]["tax_35a_class"] == "none", key
