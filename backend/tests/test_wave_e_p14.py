"""Catalogue Wave E, P14-data-service: Entrümpelung by Wohnfläche, the Umzug
add-ons, the rug wash split from the fitted-carpet cleaning, the new service
templates and the hidden backlog (tools/catalogue/service_gold.py, wide3.py).

Pure catalogue and estimator arithmetic, no database.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "catalogue"))

from services import catalogue_export as X  # noqa: E402
from services import catalogue_ui as U  # noqa: E402
from services import estimator as E  # noqa: E402

AREA = 80.0

# clean-invoice.com (Entrümpelung, €/m² Wohnfläche): leicht 20, vollgestellt
# 40-50, Messie 60-100. The Füllgrad answers that stand for them.
CLEAN_INVOICE = {"neubau": (20, 20), "renovierung_bewohnt": (40, 50),
                 "altbau_bewohnt": (60, 100)}

OFFERED_NEW = {
    # job: (AT band offered?, DE)
    "hausmeister.pauschale_we": (False, True),
    "reinigung.haushalt_regelmaessig": (False, True),
    "schaedlinge.wespennest": (True, True),
    "umzug.klavier": (True, True),
    "umzug.einlagerung": (False, True),
    "umzug.helfer_kleintransport": (False, True),
    "reinigung.teppichwaesche": (True, True),
}
HIDDEN_NEW = ["reinigung.sonderreinigung", "schaedlinge.taubenabwehr",
              "gastro.fettabscheider_wartung", "brandschutz.feuerloescher_wartung",
              "reinigung.hartboden_grund"]


def _per_m2(country, fuellgrad):
    r = E.estimate("umzug.entruempelung",
                   {"ue_wohnflaeche": AREA, "condition": fuellgrad}, country=country)
    assert r["qty_source"] == "ue_wohnflaeche"
    lo, hi = r["total_net"]
    return r["lines_net_before_minimum"] / AREA, lo / AREA, hi / AREA


# ── Entrümpelung priced by Wohnfläche ────────────────────────────────────

@pytest.mark.parametrize("country", ["AT", "DE"])
@pytest.mark.parametrize("fuellgrad", sorted(CLEAN_INVOICE))
def test_clearance_by_area_lands_on_the_clean_invoice_figures(country, fuellgrad):
    mid, lo, hi = _per_m2(country, fuellgrad)
    want_lo, want_hi = CLEAN_INVOICE[fuellgrad]
    # The range of the estimate covers the published figure ...
    assert lo <= want_lo and want_hi <= hi, (mid, lo, hi)
    # ... and the default lands on it (light clearance: within 15 % of 20).
    if want_lo == want_hi:
        assert abs(mid - want_lo) / want_lo <= 0.15, mid
    else:
        assert want_lo <= mid <= want_hi, mid


def test_fuller_rooms_cost_more_per_m2():
    order = ["neubau", "renovierung_leer", "renovierung_bewohnt", "altbau_bewohnt"]
    mids = [_per_m2("DE", f)[0] for f in order]
    assert mids == sorted(mids) and len(set(mids)) == 4


@pytest.mark.parametrize("country", ["AT", "DE"])
def test_a_typed_volume_is_unchanged_by_the_area(country):
    base = E.estimate("umzug.entruempelung", {"qty": 30}, country=country)
    both = E.estimate("umzug.entruempelung", {"qty": 30, "ue_wohnflaeche": AREA},
                      country=country)
    assert both["qty"] == base["qty"] == 30
    assert both["qty_source"] == base["qty_source"] == "qty"
    assert both["lines_net_before_minimum"] == base["lines_net_before_minimum"]
    assert both["total_net"] == base["total_net"]


def test_no_area_and_no_volume_keeps_the_default_size():
    r = E.estimate("umzug.entruempelung", {}, country="DE")
    assert r["qty_source"] == "typical_size" and r["qty"] == 30


def test_the_area_question_is_asked_and_the_lead_form_posts_it():
    form = {q["key"] for q in E.survey("umzug.entruempelung")["form"]}
    assert "ue_wohnflaeche" in form
    maps = [b["maps_to"] for b in E.get_job("umzug.entruempelung")["buyer_questions"]]
    assert "ue_wohnflaeche" in maps


# ── Umzug add-ons ─────────────────────────────────────────────────────────

def _desc(r):
    return [ln["description"] for ln in r["lines"]]


def test_a_furniture_lift_replaces_the_floor_surcharge_in_germany():
    base = E.estimate("umzug.wohnung", {}, country="DE")
    stairs = E.estimate("umzug.wohnung", {"stockwerk_auszug": "3_4"}, country="DE")
    lift = E.estimate("umzug.wohnung", {"stockwerk_auszug": "moebellift"}, country="DE")
    assert "Möbellift mit Bedienung (Auszug)" in _desc(lift)
    # Ground-floor carrying plus the lift fee (meister-job 126-248 net, mid 187).
    assert lift["lines_net_before_minimum"] == pytest.approx(
        base["lines_net_before_minimum"] + 187, abs=0.01)
    assert lift["lines_net_before_minimum"] < stairs["lines_net_before_minimum"]


def test_the_lift_has_no_austrian_price_line():
    base = E.estimate("umzug.wohnung", {}, country="AT")
    lift = E.estimate("umzug.wohnung", {"stockwerk_auszug": "moebellift"}, country="AT")
    assert "Möbellift mit Bedienung (Auszug)" not in _desc(lift)
    assert lift["lines_net_before_minimum"] == base["lines_net_before_minimum"]


@pytest.mark.parametrize("answers,line", [
    ({"wm_moebel_stk": 3}, "Möbel ab- und wieder aufbauen"),
    ({"wm_klavier": True}, "Klavier oder Flügel (Schwerlasttransport)"),
    ({"wm_versicherung": True}, "Zusätzliche Transportversicherung"),
    ({"einpacken": "selbst_material"}, "Kartons und Packmaterial (Pauschale)"),
])
def test_each_move_add_on_is_a_line_only_when_asked(answers, line):
    assert line not in _desc(E.estimate("umzug.wohnung", {}, country="DE"))
    assert line in _desc(E.estimate("umzug.wohnung", answers, country="DE"))


# ── new templates ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("job_key", sorted(OFFERED_NEW))
@pytest.mark.parametrize("country", ["AT", "DE"])
def test_new_job_lands_in_its_band_where_it_has_one(job_key, country):
    has = OFFERED_NEW[job_key][0 if country == "AT" else 1]
    offered = {j["key"] for j in E.jobs(country=country)}
    b = E.band_check(job_key, country)
    if has:
        assert job_key in offered and b and b["ok"], b
    else:
        assert job_key not in offered and b is None


@pytest.mark.parametrize("job_key", sorted(OFFERED_NEW))
def test_new_job_has_words_a_lead_form_and_sources(job_key):
    j = E.get_job(job_key)
    assert j["aliases_de_de"] and len(j["buyer_questions"]) >= 2 and j["photo_requests"]
    assert j["sources"] and not j.get("hidden")


def test_recurring_services_bill_by_the_month():
    hm = E.get_job("hausmeister.pauschale_we")["recurrence"]
    assert hm["cadence"] == "monthly" and hm["billing"] == "monthly"
    hr = E.get_job("reinigung.haushalt_regelmaessig")["recurrence"]
    assert hr["cadence_from"]["hr_rhythmus"] == {"woechentlich": "weekly",
                                                 "vierzehntaegig": "fortnightly"}
    assert E.get_job("umzug.einlagerung")["recurrence"]["billing"] == "monthly"


def test_household_services_are_35a_haushaltsnah():
    for k in ("hausmeister.pauschale_we", "reinigung.haushalt_regelmaessig"):
        assert E.get_job(k)["tax_35a_class"] == "haushaltsnah", k


# ── hidden backlog ────────────────────────────────────────────────────────

@pytest.mark.parametrize("job_key", HIDDEN_NEW)
def test_hidden_job_is_not_offered_nor_exported_with_a_price(job_key):
    j = E.get_job(job_key)
    assert j["hidden"] and not j["market_band_at"] and not j["market_band_de"]
    for c in ("AT", "DE"):
        assert job_key not in {x["key"] for x in E.jobs(country=c)}
    row = next(x for x in X.gross_bands(with_buyer=False)["jobs"] if x["key"] == job_key)
    assert row["countries"] == {} and row["offered"] is False


def test_the_extinguisher_service_ships_hidden():
    assert E.get_job("brandschutz.feuerloescher_wartung")["hidden"]


# ── rug wash and fitted carpet are two jobs, one search hit each ─────────

@pytest.mark.parametrize("country", ["AT", "DE"])
@pytest.mark.parametrize("query,job_key", [
    ("Teppich reinigen", "reinigung.teppichwaesche"),
    ("Teppichreinigung", "reinigung.teppichwaesche"),
    ("Teppich waschen", "reinigung.teppichwaesche"),
    ("Teppichbodenreinigung", "reinigung.polster"),
])
def test_carpet_search_finds_one_cleaning_job(country, query, job_key):
    hits = [j["key"] for j in E.jobs(country=country)
            if j["key"].startswith("reinigung.") and U.search_match(query, U.search_words(j))]
    assert hits == [job_key], hits


def test_the_fitted_carpet_says_it_is_cleaned_on_site():
    assert E.get_job("reinigung.polster")["label_de"] == \
        "Teppichbodenreinigung vor Ort (Sprühextraktion)"
