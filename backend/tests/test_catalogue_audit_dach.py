"""Dach, Gerüst and Metallbau audit, 1 January 2027 (tools/catalogue/audit_dach.py
and the corrected jobs of the three trades)."""
import json
import sys
from datetime import date
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "tools" / "catalogue"))

import audit_dach  # noqa: E402
from services import catalogue_ui as U  # noqa: E402
from services import estimator as E  # noqa: E402

CAT = json.loads((BACKEND / "data" / "estimation_catalogue.json").read_text())
JOBS = {j["key"]: j for j in CAT["jobs"]}
NEW = [j.key for j in audit_dach.JOBS]
COUNTRIES = ("AT", "DE")


def est(key, country="DE", **answers):
    return E.estimate(key, answers, country=country)


def net(key, country="DE", **answers):
    return est(key, country, **answers)["lines_net_before_minimum"]


def texts(r):
    return " | ".join(ln["description"] for ln in r["lines"])


def notes(r):
    return [n["key"] for n in r["notes"]]


# ── New jobs ─────────────────────────────────────────────────────────────
def test_the_new_jobs_are_shipped():
    assert len(NEW) == len(set(NEW)) == 28
    assert set(NEW) <= set(JOBS)
    by_trade = {t: sum(k.startswith(t + ".") for k in NEW)
                for t in ("metallbau", "geruest", "dach")}
    assert by_trade == {"metallbau": 12, "geruest": 7, "dach": 9}


@pytest.mark.parametrize("country", COUNTRIES)
@pytest.mark.parametrize("key", NEW)
def test_a_new_job_is_priced_in_both_countries(key, country):
    job = JOBS[key]
    assert E.priced_in(job, country), key
    assert net(key, country) > 0
    for row in E.band_checks(key, country):
        assert row["ok"], row
    # No page, no range and no claim of confidence.
    if not job["market_band_" + country.lower()]:
        assert country in job["offer_without_band"]
        assert E.confidence_for(job, country) == "low"


def test_no_band_rests_on_a_page_that_was_not_opened():
    # daibau.at refused; every Austrian figure of the study came from there.
    for key in NEW:
        job = JOBS[key]
        assert not job["market_band_at"], key
        for answers in (job.get("band_by_answer") or {}).values():
            assert not any(b["AT"] for b in answers.values()), key


@pytest.mark.parametrize("key", NEW)
def test_a_new_job_has_words_form_and_section(key):
    job = JOBS[key]
    assert job["aliases_de_at"] and job["aliases_de_de"]
    assert len(job["buyer_questions"]) >= 2 and job["photo_requests"]
    assert key in [k for _s, _t, keys in U.SECTIONS[job["trade"]] for k in keys]


def test_every_answer_of_a_new_job_can_be_priced():
    for key in NEW:
        for q in JOBS[key]["guided_form"]:
            opts = [v for v, _ in q["options"]] if q["type"] == "choice" else (
                ["True", "False"] if q["type"] == "bool" else [0, 3])
            for v in opts:
                if q["key"] == "qty" or (v == 0 and q.get("is_quantity")):
                    continue
                for c in COUNTRIES:
                    r = E.estimate(key, {q["key"]: v}, country=c)
                    assert r["total_net"][0] >= 0, (key, q["key"], v)


def test_the_two_canopies_are_the_same_work():
    """The same hours and material; the locksmith's hour is his own rate."""
    for c in COUNTRIES:
        for m in ("glas", "edelstahl_glas", "holz", "alu"):
            a, b = est("metallbau.vordach", c, vd_material=m), est("vordach.montage", c, vd_material=m)
            assert a["hours"] == b["hours"], (c, m)
            assert [ln["unit_price"] for ln in a["lines"] if ln["kind"] == "material"] == [
                ln["unit_price"] for ln in b["lines"] if ln["kind"] == "material"], (c, m)
            assert a["lines_net"] > b["lines_net"]


def test_rent_is_not_topped_up_to_the_scaffold_minimum():
    # meister-job.de: 115-210 EUR a week; the German minimum is 1,200 EUR.
    for key in ("geruest.fahrgeruest", "geruest.verlaengerung", "geruest.schutzdach",
                "geruest.umbau"):
        r = est(key)
        assert r["lines_net"] == r["lines_net_before_minimum"] < 1200, key
    assert est("geruest.klein")["lines_net"] == pytest.approx(1200, abs=0.01)
    assert {j["key"] for j in CAT["jobs"] if j.get("no_min_callout")} == {
        "geruest.fahrgeruest", "geruest.verlaengerung", "geruest.schutzdach", "geruest.umbau",
        # Cleaning audit: contract work and a handover at the workshop have no
        # minimum (test_catalogue_audit_service.py).
        "hausmeister.pauschale_we", "kfz.aufbereitung", "reinigung.haushalt_regelmaessig",
        "reinigung.hausbetreuung", "reinigung.ordination", "reinigung.unterhalt_buero"} | {
        # Vienna's 66.48 EUR is a yearly minimum tariff, not a call-out fee.
        j["key"] for j in CAT["jobs"] if j["key"].startswith("rauchfangkehrer.")
        and j["key"] != "rauchfangkehrer.kehrung_tarif"}


def test_statics_are_either_priced_or_named_as_missing():
    for key, q in (("metallbau.balkon", "bl_statik"), ("metallbau.stahltreppe", "sp_statik"),
                   ("metallbau.stahltraeger", "sr_statik"), ("dach.dachstuhl", "ds_statik")):
        assert "statik_pflicht" in notes(est(key))
        with_it = est(key, **{q: "wir"})
        assert "Statische Berechnung" in texts(with_it)
        assert "statik_pflicht" not in notes(with_it)


def test_rent_has_no_35a_credit():
    for key in ("geruest.fahrgeruest", "geruest.verlaengerung"):
        assert JOBS[key]["tax_35a_class"] == "none"


# ── Corrected jobs ───────────────────────────────────────────────────────
def test_reroofing_removes_the_old_battens():
    assert "Alte Lattung" in texts(est("dach.ziegel_umdecken"))


def test_slate_does_not_make_the_old_roof_dearer_to_remove():
    def part(r, word):
        return sum(ln["total_net"] if "total_net" in ln else ln["qty"] * ln["unit_price"]
                   for ln in r["lines"] if word in ln["description"])
    a, b = est("dach.ziegel_umdecken"), est("dach.ziegel_umdecken", dz_deckung="schiefer")
    assert part(a, "Altdeckung abnehmen") == pytest.approx(part(b, "Altdeckung abnehmen"))


def test_proven_asbestos_free_sheets_are_cheaper_than_unknown_ones():
    q = next(q for q in JOBS["dach.ziegel_umdecken"]["guided_form"]
             if q["key"] == "dz_altdeckung")
    assert "faserzement_asbestfrei" in [v for v, _ in q["options"]]
    for c in COUNTRIES:
        free = est("dach.ziegel_umdecken", c, dz_altdeckung="faserzement_asbestfrei")
        unknown = est("dach.ziegel_umdecken", c, dz_altdeckung="faserzement")
        assert free["lines_net"] < unknown["lines_net"]
        assert "faserzement_altdeckung" not in notes(free)


def test_a_living_space_under_the_roof_gets_a_secondary_roof():
    r = est("dach.ziegel_umdecken", "AT", dz_unterdach=True)
    assert "Unterdach" in texts(r) and "unterdach_norm" in notes(r)
    note = next(n for n in r["notes"] if n["key"] == "unterdach_norm")
    assert "ÖNORM B 4119" in note["text_de"]
    de = est("dach.ziegel_umdecken", dz_unterdach=True)
    assert "ÖNORM" not in next(n for n in de["notes"] if n["key"] == "unterdach_norm")["text_de"]


def test_downpipes_are_counted_in_their_own_metres():
    a = net("dach.rinne", qty=25, ri_fallrohr_lfm=10)
    b = net("dach.rinne", qty=25, ri_fallrohr_lfm=20)
    assert b > a
    # A longer gutter no longer brings longer downpipes.
    longer = est("dach.rinne", qty=50, ri_fallrohr_lfm=10)
    pipe = [ln for ln in longer["lines"] if "Fallrohr montieren" in ln["description"]]
    assert pipe and all(ln["qty"] == 10 for ln in pipe)


def test_asbestos_note_names_the_ban_and_the_listed_firm():
    note = CAT["notes"]["faserzement_altdeckung"]
    assert "1990" not in note["de"] + note["de_country"]["AT"]
    assert "31.10.1993" in note["de"]
    assert "ermächtigt" in note["de_country"]["AT"] and "339/2025" in note["de_country"]["AT"]


def test_gmodg_names_the_exemption_and_the_flat_roof_value():
    flat = CAT["notes"]["gmodg_36_flachdach"]["de_country"]
    steep = CAT["notes"]["gmodg_36_daemmpflicht"]["de_country"]["DE"]
    assert "0,20" in flat["DE"] and "GModG" not in flat["AT"]
    assert "0,24" in steep and "31.12.1983" in steep and "31.12.1983" in flat["DE"]
    assert "gmodg_36_flachdach" in notes(est("dach.flachdach"))


def test_scaffold_extras_and_weeks():
    base = net("geruest.standard", qty=200)
    assert net("geruest.standard", qty=200, gr_netz=True) - base == pytest.approx(800, abs=1)
    assert net("geruest.standard", qty=200, gr_plane=True) - base == pytest.approx(1200, abs=1)
    # 0.40-1.40 EUR per m² and week.
    assert net("geruest.standard", qty=200, gr_wochen=4) - base == pytest.approx(720, abs=1)
    assert "geruest_oeffentlich" in notes(est("geruest.standard", "AT"))


def test_green_roof_sits_in_its_page_range():
    row = E.band_check("dach.begruenung", "DE")
    assert row["ok"] and row["value"] < 60
    assert "60–150 kg/m²" in CAT["notes"]["gruendach_statik"]["de"]


def test_bands_without_a_page_are_gone():
    assert not JOBS["geruest.standard"]["market_band_at"]
    assert not JOBS["metallbau.gelaender"]["market_band_at"]


def test_flat_roof_asks_how_people_get_up_not_how_steep_it_is():
    assert JOBS["dach.flachdach"]["access_axis"] == "flachdach"
    labels = CAT["modifiers"]["access_axes"]["flachdach"]
    assert not any("geneigt" in t or "Steil" in t for t in labels["options"].values())


# ── § 35c EStG from 2027 ─────────────────────────────────────────────────
def _c35(key, cost, on, **answers):
    rows = E.subsidy(key, cost, country="DE", application_date=on, answers=answers)
    return next((r for r in rows if r["key"] == "estg_35c"), None)


def test_35c_rates_change_with_2027():
    new = _c35("fenster.tausch", 10000, date(2027, 1, 1))
    assert new["per_year_eur"] == [500.0, 500.0, 500.0]
    assert new["range_eur"] == [1500.0, 1500.0]
    old = _c35("fenster.tausch", 10000, date(2026, 12, 31))
    assert old["per_year_eur"] == [700.0, 700.0, 600.0]
    # At most 10,000 a year, so 30,000 for one measure.
    assert _c35("fenster.tausch", 500000, date(2027, 6, 1))["range_eur"] == [30000.0, 30000.0]


def test_a_new_roof_is_funded_only_with_insulation():
    on = date(2027, 1, 1)
    assert _c35("dach.ziegel_umdecken", 40000, on) is None
    assert _c35("dach.ziegel_umdecken", 40000, on, dz_daemmung="bestand") is None
    assert _c35("dach.ziegel_umdecken", 40000, on, dz_daemmung="aufsparren")
    assert _c35("dach.flachdach", 20000, on)  # the default insulates
    assert _c35("dach.flachdach", 20000, on, fd_umfang="nur_abdichtung") is None
    keys = {r["key"] for r in E.subsidy("dach.flachdach", 20000, country="DE",
                                        application_date=on)}
    assert keys == {"beg_em_huelle", "estg_35c"}


# ── Generator ────────────────────────────────────────────────────────────
def test_other_trades_question_keys_do_not_price_the_new_jobs():
    import pricing
    audit_dach.check_keys(pricing.PRICING)
