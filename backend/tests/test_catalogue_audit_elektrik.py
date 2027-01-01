"""Elektrik audit (1 January 2027): the findings fixed on the existing jobs
and the twelve new ones (tools/catalogue/audit_elektrik.py). On the catalogue
before the audit these fail; the translation and section checks are rules that
held before and have to go on holding."""
import asyncio
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services import catalogue_i18n as I18N  # noqa: E402
from services import catalogue_ui as UI  # noqa: E402
from services import estimate_links as LINKS  # noqa: E402
from services import estimator as E  # noqa: E402
from services import recurring_offer as RO  # noqa: E402

NEW = {
    # job: countries whose band a page backs
    "elektrik.regie": ("AT", "DE"), "elektrik.erdung": (), "elektrik.erdkabel": ("DE",),
    "elektrik.badluefter": ("DE",), "elektrik.baustrom": (),
    "elektrik.gartenbeleuchtung": (), "elektrik.notstrom": (),
    "elektrik.wechselrichter": ("DE",), "elektrik.pv_anschluss": ("AT",),
    "elektrik.notlicht_pruefung": (), "elektrik.wlan": (), "elektrik.treppenhauslicht": (),
}


def est(job, country="AT", **answers):
    job = f"elektrik.{job}" if "." not in job else job
    answers.setdefault("qty", E.app_open_qty(E.get_job(job)))
    return E.estimate(job, answers, country=country)


def lines(r):
    return {ln["description"]: ln for ln in r["lines"]}


def notes(r):
    return {n["key"]: n for n in r["notes"]}


def net(r):
    return r["lines_net_before_minimum"]


def form(job, country="AT"):
    return {q["key"]: q for q in E.survey(f"elektrik.{job}", country=country)["form"]}


# ── Percentages on the whole job became lines ────────────────────────────
def test_a_new_socket_feed_is_priced_by_the_metre():
    # elektroklar.at 2026: 140-220 gross + Anfahrt 69 = 174-241 net.
    r = est("steckdose", qty=1, leitung="neue_zuleitung")
    assert 174 <= net(r) <= 245
    assert lines(r)["Schlitz fräsen"]["qty"] == 4
    assert net(est("steckdose", qty=1, leitung="neue_zuleitung", sd_laenge=8)) > net(r)


def test_the_control_cable_of_a_door_station_is_its_own_line():
    assert "Steuerleitung verlegen, Schlitz fräsen und schließen" in lines(
        est("gegensprechanlage", leitung="nein"))
    one = net(est("gegensprechanlage", leitung="nein")) - net(est("gegensprechanlage"))
    six = (net(est("gegensprechanlage", leitung="nein", parteien=6))
           - net(est("gegensprechanlage", parteien=6)))
    assert one == pytest.approx(six)        # the same 10 m


def test_the_door_station_default_is_near_the_sources():
    # hausjournal.net: audio set with fitting 485; elektroklar.at repairs 89-189.
    assert net(est("gegensprechanlage")) < 700 and net(est("gegensprechanlage", "DE")) < 700
    assert net(est("gegensprechanlage", gs_umfang="klingel")) < 250


def test_the_patch_panel_costs_the_same_for_one_and_eight_outlets():
    diff = [net(est("datendose", qty=n, patchfeld=False)) - net(est("datendose", qty=n))
            for n in (1, 8)]
    assert diff[0] == pytest.approx(diff[1]) and diff[0] > 0


def test_holes_in_a_wall_are_counted():
    base = net(est("leitung_verlegen", laenge=25))
    two = net(est("leitung_verlegen", laenge=25, lv_durchbrueche=2))
    long_ = net(est("leitung_verlegen", laenge=60, lv_durchbrueche=2)) - net(
        est("leitung_verlegen", laenge=60))
    assert two > base
    assert two - base == pytest.approx(long_, rel=0.02)


def test_the_wall_does_not_slow_a_cable_on_the_surface():
    a = est("leitung_verlegen", verlegung="aufputz")
    b = est("leitung_verlegen", verlegung="aufputz", untergrund="beton")
    assert net(a) == net(b) and "staub" not in notes(b)


def test_the_wallbox_route_moves_the_route_only():
    base, wall = lines(est("wallbox")), est("wallbox", verlegung="unterputz")
    assert lines(wall)["Absicherung (LS) im Verteiler"]["unit_price"] == \
        base["Absicherung (LS) im Verteiler"]["unit_price"]
    assert "Zuleitung 5×6 mm² unter Putz verlegen, Schlitz fräsen und schließen" in lines(wall)
    buried = est("wallbox", verlegung="erdverlegt")
    assert notes(buried)["erdarbeiten_extra"]["text_de"]
    assert E.get_job("elektrik.erdkabel")


def test_the_dishwasher_gets_a_single_phase_feed():
    r = est("herdanschluss", geraet="spueler", vorhanden=False)
    assert "Zuleitung 3×2,5 mm² verlegen" in lines(r)
    assert net(r) < net(est("herdanschluss", vorhanden=False))
    assert "anschluss_konzessioniert" not in notes(est("herdanschluss", geraet="spueler"))


@pytest.mark.parametrize("job,answers", [
    ("verteiler_klein", {"vk_arbeit": "nur_fi", "fi": "vorhanden"}),
])
def test_only_the_rcd_is_never_an_empty_quote(job, answers):
    assert "FI-Schutzschalter nachrüsten oder tauschen" in lines(est(job, **answers))


def test_a_full_board_is_priced_and_said():
    r = est("verteiler_klein", platz=False)
    assert "Verteiler erweitern (Unterverteiler)" in lines(r)
    assert "unterverteiler_enthalten" in notes(r)


# ── Quantities ───────────────────────────────────────────────────────────
def test_three_rooms_cost_about_three_rooms():
    one, three = (net(est("raum_neu_verkabeln", qty=n)) for n in (1, 3))
    assert three > 2.4 * one


def test_night_storage_disposal_follows_the_number():
    one, six = (net(est("nachtspeicher_demontage", "DE", qty=n)) for n in (1, 6))
    assert six > 3 * one
    assert "asbest" in notes(est("nachtspeicher_demontage", "DE", ns_asbest="unbekannt"))[
        "nachtspeicher_ungeprueft"]["text_de"]


def test_the_pv_check_asks_for_the_size():
    assert E.get_job("elektrik.pv_check")["unit"] == "psch"
    small, mid, big = (net(est("pv_check", "DE", pc_kwp=k)) for k in ("bis_10", "10_30", "ueber_30"))
    assert small < mid < big


# ── Answers that were missing ────────────────────────────────────────────
def test_cameras_outside_need_a_hole_and_the_recorder_is_named():
    out, inside = est("videoueberwachung"), est("videoueberwachung", vu_ort="innen")
    assert any("urchführung" in t for t in lines(out))
    assert not any("urchführung" in t for t in lines(inside))
    assert "video_rekorder_extra" in notes(out)


def test_the_infrared_panel_is_chosen():
    prices = {k: net(est("infrarotheizung", ir_geraet=k))
              for k in ("bauseits", "wand", "spiegel", "decke")}
    assert len(set(prices.values())) == 4
    assert list(prices) == sorted(prices, key=prices.get)


def test_the_balcony_unit_names_the_austrian_dispute():
    at, de = est("balkonkraftwerk"), est("balkonkraftwerk", "DE")
    assert "Bundesinnung" in notes(at)["bkw_anschluss"]["text_de"]
    assert "960 Wp" in notes(de)["bkw_anschluss"]["text_de"]
    assert "960 Wp" not in notes(at)["bkw_anschluss"]["text_de"]
    assert "Festanschluss im Freien setzen und anschließen" in lines(
        est("balkonkraftwerk", bk_stecker="fest"))


def test_the_flat_has_no_old_installation_question_and_says_what_is_left_out():
    assert "altanlage" not in form("wohnung_neuinstallation")
    assert "maler_putz_nicht_enthalten" in notes(est("wohnung_neuinstallation"))


def test_a_new_house_is_no_occupied_flat():
    assert not {"condition", "access"} & set(form("neubau_haus"))
    assert E.get_job("elektrik.neubau_haus")["market_band_at"] == [90, 130]


# ── Country rules ────────────────────────────────────────────────────────
def test_surge_protection_is_the_german_default():
    assert form("zaehlerschrank", "DE")["zs_uess"]["default"] is True
    off = est("zaehlerschrank", "DE", zs_uess=False)
    assert "uess_de" in notes(off) and net(off) < net(est("zaehlerschrank", "DE"))
    assert "uess_de" in notes(est("verteiler", "DE", uess=False))
    assert "uess_de" not in notes(est("verteiler", "AT", uess=False))


def test_german_notes_stay_in_germany():
    assert "wallbox_14a" in notes(est("wallbox", "DE"))
    assert "wallbox_14a" not in notes(est("wallbox", "AT"))
    assert "pa_steuerung_at" in notes(est("pv_anschluss", "AT"))
    assert "pa_steuerung_at" not in notes(est("pv_anschluss", "DE"))
    for c in ("AT", "DE"):
        assert "ISO 15118-20" in notes(est("wallbox", c))["wallbox_iso"]["text_de"]


def test_a_note_without_countries_is_printed_in_both():
    table = E.catalogue()["notes"]
    limited = {k for k, n in table.items() if n.get("countries")}
    assert limited == {"uess_de", "wallbox_14a", "zs_14a", "pa_steuerung_at", "pa_steuer_de",
                       "gehoelz_beseitigen",
                       # Sanitär audit: German law and grid rules only.
                       "gas_gmodg_de", "dh_netzbetreiber", "legionellen_pflicht",
                       "legionellen_gewerbe", "legionellen_stelle",
                       # Heizung audit: AwSV, KÜO and the Länder tariffs.
                       "oeltank_fachbetrieb_de", "abnahme_zustaendig_de", "fss_hoheitlich",
                       "kehrtarif_land", "kehrtarif_anderes_land", "tarif_land_at",
                       # Bau audit: § 35c EStG, and ÖNORM B 3151.
                       "estg_35c_daemmwert", "rueckbau_750t",
                       # Holz audit: the Vienna grant and the BAFA condition.
                       "foerderung_sonnenschutz_wien", "foerderung_sonnenschutz_de",
                       # Montage audit: what Austria has no price for yet, and
                       # the German rules for a plug-in solar unit.
                       "versicherung_angebot", "stimmen_angebot", "packmaterial_angebot",
                       "bkw_voraussetzung", "bkw_register", "bkw_zustimmung",
                       # Fliesen/Boden audit: the German ban of 31.10.1993.
                       "asbest_vor_1993",
                       # Service audit: the Austrian bicycle rate, and the
                       # inspection each country has for itself.
                       "fahrrad_ust", "fahrrad_ust_pruefen", "pickerl_fristen",
                       "pickerl_maengel", "hu_maengel"}
    assert all(set(table[k]["countries"]) <= {"AT", "DE"} for k in limited)


@pytest.mark.parametrize("job,answers,at,de", [
    ("elektrik.e_befund", {"objekt": "gewerbe"}, 60, 48),
    ("elektrik.geraetepruefung", {"geraeteart": "buero"}, 120, 6),
    ("elektrik.geraetepruefung", {"geraeteart": "werkstatt"}, 60, 6),
    ("elektrik.geraetepruefung", {"geraeteart": "baustelle"}, 12, 3),
    ("elektrik.blitzschutz_pruefung", {}, 36, 48),
])
def test_the_contract_follows_the_country(job, answers, at, de):
    for country, months in (("AT", at), ("DE", de)):
        s = RO.suggest({"net_total": 300, "decided_at": date(2027, 1, 1)},
                       [{"job_key": job, "answers": answers, "net": 300}],
                       today=date(2027, 1, 1), country=country)
        assert s[0]["interval_months"] == months, (country, s[0])
        assert ("ESV 2012" in s[0]["basis_de"]) == (country == "AT")


def test_a_new_lightning_conductor_is_checked_after_three_years_in_austria():
    for country, year in (("AT", 2030), ("DE", 2031)):
        s = RO.suggest({"decided_at": date(2027, 1, 1)},
                       [{"job_key": "elektrik.blitzschutz", "answers": {}, "net": 4000}],
                       today=date(2027, 1, 1), country=country)
        assert s[0]["starts_on"].startswith(str(year))


def test_inspection_notes_quote_the_austrian_rule():
    assert "ESV 2012 § 9" in notes(est("e_befund"))["befund_intervall"]["text_de"]
    assert "ESV 2012 § 9" in notes(est("geraetepruefung"))["geraete_intervall"]["text_de"]
    assert "DGUV" in notes(est("geraetepruefung", "DE"))["geraete_intervall"]["text_de"]


# ── § 35a EStG ───────────────────────────────────────────────────────────
@pytest.mark.parametrize("job,answers,cls", [
    ("elektrik.neubau_haus", {}, "none"), ("elektrik.geraetepruefung", {}, "none"),
    ("elektrik.baustrom", {}, "none"), ("elektrik.notlicht_pruefung", {}, "none"),
    ("elektrik.blitzschutz", {"bs_anlass": "neubau"}, "none"),
    ("elektrik.blitzschutz", {}, "handwerker"),
    ("elektrik.e_befund", {"objekt": "gewerbe"}, "none"),
    ("elektrik.e_befund", {"objekt": "wohnung"}, "handwerker"),
])
def test_the_household_deduction_follows_the_answer(job, answers, cls):
    assert LINKS.tax_class(E.get_job(job), answers) == cls
    r = E.estimate(job, {"qty": 1, **answers}, country="DE")
    assert LINKS.decorate(r)["tax_35a_class"] == cls


def test_the_quote_pdf_reads_the_class_with_the_answers(monkeypatch):
    from db import pg
    from services import quote_pdf, tax_rules

    async def fetch(sql, *args):
        return [{"job_key": "elektrik.blitzschutz", "answers": '{"bs_anlass": "neubau"}'}]
    monkeypatch.setattr(pg, "fetch", fetch)
    ql = [{"job_key": "elektrik.blitzschutz", "kind": "labor", "net_amount": 1000,
           "vat_rate": 19}]
    classes = asyncio.run(quote_pdf.classes_35a("q", ql))
    assert classes == {"elektrik.blitzschutz": "none"}
    assert tax_rules.quote_credit_35a(ql, 0, classes=classes)["credit"] == 0
    assert tax_rules.quote_credit_35a(ql, 0)["credit"] > 0
    # Any other quote is counted exactly as before.
    assert asyncio.run(quote_pdf.classes_35a("q", [{"job_key": "elektrik.wallbox"}])) is None


# ── The new jobs ─────────────────────────────────────────────────────────
@pytest.mark.parametrize("key", NEW)
def test_a_new_job_is_complete(key):
    j = E.get_job(key)
    assert len(j["guided_form"]) >= 4 and j["operations"]
    assert j["aliases_de_at"] and j["aliases_de_de"]
    assert 2 <= len(j["buyer_questions"]) <= 4 and len(j["photo_requests"]) >= 2
    for c in ("AT", "DE"):
        assert key in {x["key"] for x in E.jobs(country=c)}
        band = j[f"market_band_{c.lower()}"]
        if c in NEW[key]:
            assert band and E.band_check(key, c)["ok"]
        else:
            assert band is None and c in j["offer_without_band"]
            assert E.estimate(key, {}, country=c)["market_band"] is None
        r = est(key, c)
        assert net(r) > 0 and notes(r)
    if j["confidence"] != "low":
        assert key == "elektrik.regie"


@pytest.mark.parametrize("key", NEW)
def test_every_answer_of_a_new_job_does_something(key):
    base = est(key)
    for q in E.survey(key)["form"]:
        if q["key"] in ("qty", "condition", "access") or q.get("is_quantity"):
            continue
        values = [True, False] if q["type"] == "bool" else [o[0] for o in q.get("options") or []]
        if q["type"] == "number":
            continue
        seen = {(net(est(key, **{q["key"]: v})), frozenset(notes(est(key, **{q["key"]: v}))))
                for v in values}
        assert len(seen) > 1, (key, q["key"])
    assert base["lines"]


@pytest.mark.parametrize("key,number,line", [
    ("elektrik.erdung", "er_erder", "Tiefenerder einschlagen"),
    ("elektrik.erdung", "er_anschluesse", "Rohr oder Metallteil anschließen"),
    ("elektrik.baustrom", "bt_monate", "Miete Baustromverteiler"),
    ("elektrik.notstrom", "no_kreise", "Stromkreis auf den Notbetrieb umlegen"),
    ("elektrik.erdkabel", "ek_durchbruch", "Wanddurchführung herstellen und abdichten"),
    ("elektrik.notlicht_pruefung", "nl_akkus", "Akku tauschen (Arbeitszeit)"),
    ("elektrik.pv_anschluss", "pa_laenge", "Wechselstromleitung verlegen"),
])
def test_numbers_reach_their_line(key, number, line):
    assert lines(est(key, **{number: 7}))[line]["qty"] == 7


def test_an_hour_ordered_is_an_hour_billed():
    r = est("regie", qty=5)
    assert lines(r)["Elektriker, Arbeitszeit"]["qty"] == 5
    night = E.estimate("elektrik.regie", {"qty": 2, "zeit": "nacht_sonntag"}, country="AT")
    assert net(night) > net(est("regie", qty=2))


def test_the_trench_is_priced_at_the_garden_rate():
    row = lines(est("erdkabel"))["Graben ausheben und verfüllen"]
    assert row["rate_key"] and row["unit_price"] < 25
    assert "Graben ausheben und verfüllen" not in lines(est("erdkabel", ek_graben="bauseits"))


def test_the_inverter_is_zero_rated_in_germany_only():
    de = est("wechselrichter", "DE", qty=1)
    assert all(ln.get("tax_treatment") == "zero" for ln in de["lines"])
    assert not any(ln.get("tax_treatment") == "zero" for ln in est("wechselrichter", "AT")["lines"])


def test_the_staircase_is_called_by_its_local_name():
    at = next(j for j in E.jobs(country="AT") if j["key"] == "elektrik.treppenhauslicht")
    assert "Stiegenhaus" in str(at)


# ── Words and places ─────────────────────────────────────────────────────
def test_every_text_of_the_trade_is_translated():
    have = I18N.translated_keys()
    missing = set()
    for j in E.catalogue()["jobs"]:
        if j["trade"] != "elektrik":
            continue
        for text in [j["label_de"], *(o["label_de"] for o in j["operations"]),
                     *(q["label_de"] for q in j["guided_form"])]:
            if text not in have:
                missing.add(text)
        for q in j["guided_form"]:
            missing |= {t for row in (q.get("op_labels") or {}).values()
                        for t in row.values() if t not in have}
            if q.get("help_de"):
                assert set(UI.FIELD_HELP_I18N[q["key"]]) == {"en", "tr", "es"}, q["key"]
    assert not missing


def test_every_job_has_one_place_on_the_page():
    placed = [k for _s, _t, keys in UI.SECTIONS["elektrik"] for k in keys]
    jobs = {j["key"] for j in E.catalogue()["jobs"] if j["trade"] == "elektrik"}
    assert sorted(placed) == sorted(jobs)
    zoned = [s for _z, _t, secs in UI.ZONES["elektrik"] for s in secs]
    assert sorted(zoned) == sorted(k for k, _t, _j in UI.SECTIONS["elektrik"])
