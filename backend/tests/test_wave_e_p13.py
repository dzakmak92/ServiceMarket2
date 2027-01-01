"""Catalogue Wave E P13 (data: Garten): new garden jobs and answers.

Pure catalogue and estimator arithmetic, no database. Each priced answer is
checked against the figure of the page it comes from (tools/catalogue/
garten_gold.py names them); each default is the band's.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "catalogue"))

from services import catalogue_ui as U  # noqa: E402
from services import estimate_links as L  # noqa: E402
from services import estimator as E  # noqa: E402

NEW = ["garten.stubbenfraesen", "garten.hecke_roden", "garten.maehroboter_installation",
       "garten.zisterne", "garten.stuetzmauer", "garten.teich", "garten.pflaster_reinigung",
       "garten.erdarbeiten_regie", "garten.gruenschnitt_abholung", "garten.garten_roden",
       "garten.kiesweg", "garten.gartenhaus", "garten.baum_pflanzen", "garten.strauchschnitt",
       "garten.kunstrasen", "garten.beetpflege"]


def _net(key, answers, country="DE"):
    return E.estimate(key, answers, country=country)["lines_net"]


@pytest.mark.parametrize("key", NEW)
def test_every_new_job_is_sourced_offered_and_lands_in_its_band(key):
    j = E.get_job(key)
    assert j["sources"] and j["rate_trade"] in ("garten_pflege", "galabau")
    assert j["buyer_questions"] and j["photo_requests"]
    for c in ("AT", "DE"):
        band = j.get(f"market_band_{c.lower()}")
        offered = key in {x["key"] for x in E.jobs(country=c)}
        assert offered == bool(band), (key, c)
        if band:
            assert E.band_check(key, c)["ok"], (key, c)


@pytest.mark.parametrize("key", NEW)
def test_every_new_job_has_a_section(key):
    keys = {k for _s, _t, ks in U.SECTIONS["garten"] for k in ks}
    assert key in keys


def test_stump_follows_the_price_per_cm():
    # meister-job: a 40 cm stump about 210 EUR with Anfahrt and Entsorgung.
    price = {d: _net("garten.stubbenfraesen", {"anzahl": 1, "sf_durchmesser": d})
             for d in ("bis_30", "30_50", "50_80", "ueber_80")}
    assert 150 <= price["30_50"] <= 260
    assert price["bis_30"] < price["30_50"] < price["50_80"] < price["ueber_80"]


def test_fence_types_follow_clean_invoice():
    base = _net("garten.zaun", {"laenge": 30})

    def per_m(a):
        return (_net("garten.zaun", {"laenge": 30, **a}) - base) / 30
    assert per_m({"za_typ": "maschendraht"}) < 0 < per_m({"za_typ": "holz"}) < per_m({"za_typ": "wpc"})
    # 6 EUR/lfm strips + 120 EUR einflechten for 30 lfm, gross: 8.40 net.
    # Garten audit: the strips fit a wire mesh fence only, so they are a type.
    assert 7 <= per_m({"za_typ": "dsm_streifen"}) <= 10
    assert 32 <= per_m({"za_fundament": "streifen"}) <= 64
    # aroundhome: Drehtorantrieb 500-1,000 + Montage 200-1,000 on top of the gate.
    drive = (_net("garten.zaun", {"laenge": 30, "tor": "zweifluegelig_antrieb"})
             - _net("garten.zaun", {"laenge": 30, "tor": "zweifluegelig"}))
    assert drive == 1350
    keys = [n["key"] for n in E.estimate("garten.zaun", {"tor": "zweifluegelig_antrieb"},
                                         country="DE")["notes"]]
    assert "tor_antrieb" in keys and "tor_standard" not in keys


def test_paving_stone_follows_clean_invoice():
    base = _net("garten.pflaster", {"flaeche": 60})
    klinker = (_net("garten.pflaster", {"flaeche": 60, "pf_belag": "klinker"}) - base) / 60
    granit = (_net("garten.pflaster", {"flaeche": 60, "pf_belag": "naturstein"}) - base) / 60
    assert 20 <= klinker <= 50 and 70 <= granit <= 150


@pytest.mark.parametrize("key", ["garten.rollrasen", "garten.rasen_neu"])
def test_topsoil_is_daibaus_figure(key):
    base = _net(key, {"flaeche": 180}, "AT")
    extra = (_net(key, {"flaeche": 180, "ra_oberboden": True}, "AT") - base) / 180
    assert 26 <= extra <= 40


def test_winter_service_per_call_out():
    # meister-job: 30 m², one Einsatz about 69 EUR; EFH 25-80 EUR per Einsatz.
    one = _net("garten.winterdienst", {"flaeche": 30, "wd_abrechnung": "pro_einsatz"})
    assert 25 <= one <= 80
    both = _net("garten.winterdienst", {"flaeche": 30, "wd_abrechnung": "bereitschaft_plus_einsatz"})
    assert round(both - one, 2) == 200   # 20-60 EUR/Monat over November to March
    keys = [n["key"] for n in E.estimate("garten.winterdienst", {"wd_abrechnung": "pro_einsatz"},
                                         country="DE")["notes"]]
    assert "winterdienst_je_einsatz" in keys


def test_hired_scarifier_is_a_line_and_off_by_default():
    base = _net("garten.vertikutieren", {"flaeche": 300})
    assert _net("garten.vertikutieren", {"flaeche": 300, "vk_geraet": "miete"}) - base == 30


def test_tank_answers_follow_meister_job():
    base = _net("garten.zisterne", {})
    assert 500 <= _net("garten.zisterne", {"zi_volumen": "8000"}) - base <= 1300
    assert 250 <= _net("garten.zisterne", {"zi_pumpe": "hauswasserwerk"}) - base <= 800


def test_the_hour_has_no_axis_and_no_uplift():
    r = E.estimate("garten.erdarbeiten_regie", {"stunden": 8}, country="DE")
    assert r["condition"] is None and r["access"] is None
    hard = E.estimate("garten.erdarbeiten_regie",
                      {"stunden": 8, "condition": "altbau_bewohnt", "access": "enge_treppe"},
                      country="DE")
    assert hard["lines_net"] == r["lines_net"]


def test_recurrence_is_exported_as_a_suggestion():
    rec = {k: E.get_job(k)["recurrence"] for k in
           ("garten.hecke_schnitt", "garten.laub", "garten.vertikutieren", "garten.beetpflege")}
    assert rec["garten.hecke_schnitt"]["cadence"] == "yearly"
    assert rec["garten.laub"]["season_months"] == [10, 11]
    assert rec["garten.vertikutieren"]["season_months"] == [3, 4]
    assert all("Vorschlag" in r["basis_de"] for r in rec.values())


def test_follow_ups_are_offered_only_where_the_job_is():
    j = E.get_job("garten.baumfaellung")
    assert [r["job_key"] for r in L.cross_sell(j, "AT")] == ["garten.stubbenfraesen",
                                                             "garten.baum_pflanzen"]
    assert [r["job_key"] for r in L.cross_sell(j, "DE")] == ["garten.stubbenfraesen"]
    assert [r["job_key"] for r in L.cross_sell(E.get_job("garten.pflaster"), "AT")] == []


def test_garden_care_is_haushaltsnah_and_building_work_handwerker():
    assert E.get_job("garten.beetpflege")["tax_35a_class"] == "haushaltsnah"
    assert E.get_job("garten.strauchschnitt")["tax_35a_class"] == "haushaltsnah"
    assert not E.get_job("garten.zisterne").get("tax_35a_class")
