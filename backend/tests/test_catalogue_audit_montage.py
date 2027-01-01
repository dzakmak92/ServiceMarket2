"""Montage and Umzug audit, 1 January 2027
(tools/catalogue/audit_montage.py and the corrected jobs of the two trades)."""
import json
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "tools" / "catalogue"))

import audit_montage  # noqa: E402
from services import catalogue_i18n as I  # noqa: E402
from services import catalogue_ui as U  # noqa: E402
from services import estimator as E  # noqa: E402

CAT = json.loads((BACKEND / "data" / "estimation_catalogue.json").read_text())
JOBS = {j["key"]: j for j in CAT["jobs"]}
NEW = [j.key for j in audit_montage.JOBS]
TRADES = ("montage", "umzug")
COUNTRIES = ("AT", "DE")
DE_ONLY = {"montage.balkonkraftwerk"}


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
    assert len(NEW) == len(set(NEW)) == 17
    assert set(NEW) <= set(JOBS)


@pytest.mark.parametrize("country", COUNTRIES)
@pytest.mark.parametrize("key", NEW)
def test_a_new_job_is_priced(key, country):
    job = JOBS[key]
    if country == "AT" and key in DE_ONLY:
        assert not E.priced_in(job, "AT")
        return
    assert E.priced_in(job, country), key
    assert net(key, country) > 0
    for row in E.band_checks(key, country):
        assert row["ok"], row
    if not job["market_band_" + country.lower()]:
        assert country in job["offer_without_band"]
        # Three people by the hour have a German range, two have none.
        if key != "umzug.team_stunde":
            assert E.confidence_for(job, country) == "low"


@pytest.mark.parametrize("key", NEW)
def test_a_new_job_is_complete(key):
    job = JOBS[key]
    assert job["aliases_de_at"] and job["aliases_de_de"]
    assert len(job["buyer_questions"]) >= 2 and job["photo_requests"] and job["sources"]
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
    for sec, _t, _keys in U.SECTIONS[trade]:
        for lang in ("en", "tr", "es"):
            assert U.SECTION_LABELS[f"{trade}.{sec}"][lang]


def test_every_answer_of_the_two_trades_can_be_priced():
    for key, job in JOBS.items():
        if job["trade"] not in TRADES:
            continue
        for q in job["guided_form"]:
            values = ([v for v, _ in q["options"]] if q["type"] == "choice" else
                      [True, False] if q["type"] == "bool" else [0, 3])
            for v in values:
                for c in COUNTRIES:
                    assert net(key, c, **{q["key"]: v}) > 0, (key, q["key"], v)


@pytest.mark.parametrize("trade", TRADES)
def test_every_help_line_is_translated(trade):
    for key, job in JOBS.items():
        if job["trade"] != trade or job.get("hidden"):
            continue
        for q in E.survey(key)["form"]:
            shown = U.decorate_question(q, "en")
            if shown.get("help_de"):
                assert shown["help"] != shown["help_de"], (key, q["key"])


def test_one_key_with_two_help_lines_keeps_them_apart():
    # `wand` has a help line on a shelf and none on a shower.
    shelf = next(q for q in E.survey("montage.regal")["form"] if q["key"] == "wand")
    shower = next(q for q in E.survey("sanitaer.duschkabine")["form"] if q["key"] == "wand")
    assert U.decorate_question(shelf, "en")["help"].startswith("Decides the plugs")
    assert not U.decorate_question(shower, "en")["help"]


@pytest.mark.parametrize("country", COUNTRIES)
def test_the_same_job_takes_the_same_hours_in_two_trades(country):
    # Only the hours: Montage sells the kitchen job at its own hourly rate.
    assert est("umzug.kueche", country)["hours"] == est("kueche.uebersiedeln", country)["hours"]


KITCHEN = ("geraet_tauschen", "uebersiedeln", "rueckwand", "spuele_tauschen", "reparatur",
           "arbeitsplatte_stein", "planung")


@pytest.mark.parametrize("country", COUNTRIES)
def test_montage_opens_the_kitchen_jobs(country):
    """Küche is not offered and a trade sees only its own jobs, so a kitchen
    fitter under Montage found the fitting but no repair, sink or splashback."""
    rate = est("montage.kueche", country)["hourly_mid"]
    shown = [k for _, _, keys in U.SECTIONS["montage"] for k in keys]
    for key in (f"kueche.{k}" for k in KITCHEN):
        job = E.get_job(key)
        assert job["trade"] == "montage" and not job.get("hidden"), key
        assert E.priced_in(job, country) and shown.count(key) == 1, key
        assert est(key, country)["hourly_mid"] == rate, key
    # Its two halves are Montage jobs already; a third entry would be a double.
    assert E.get_job("kueche.auffrischen")["trade"] == "kueche"
    assert "montage.kueche" in shown


def test_a_team_costs_what_the_pages_say_per_hour():
    # regionalsuche.at 80-120 for two; meister-job.de 90-180 for three.
    def hour(country, team):
        return (net("umzug.team_stunde", country, ts_stunden=6, ts_team=team)
                - net("umzug.team_stunde", country, ts_stunden=5, ts_team=team))
    assert 80 <= hour("AT", "zwei") <= 120
    assert 90 <= hour("DE", "drei") <= 180
    assert hour("AT", "zwei") < hour("AT", "drei") < hour("AT", "vier")


def test_a_kept_kitchen_is_not_disposed_of():
    assert est("montage.kueche_abbau")["debris_kg"]
    kept = est("montage.kueche_abbau", ka_ziel="bleibt")
    assert "ntsorgung" in texts(est("montage.kueche_abbau")) and "ntsorgung" not in texts(kept)
    assert "ntsorgung" not in texts(est("montage.kueche_abbau", ka_ziel="weiter"))


def test_plug_in_solar_is_offered_in_germany_only():
    # WKO, 6.11.2025: not permitted on a normal socket in Austria.
    assert "montage.balkonkraftwerk" not in {j["key"] for j in E.jobs(country="AT")}
    got = notes(est("montage.balkonkraftwerk", "DE", bk_miete="miete"))
    assert {"bkw_register", "bkw_zustimmung"} <= set(got)
    # § 12 Abs. 3 UStG: fitted at a dwelling, 0 %.
    assert est("montage.balkonkraftwerk", "DE")["vat_treatment"] == "zero"


# ── § 35a ────────────────────────────────────────────────────────────────
def test_35a_follows_the_ministry_letter():
    # BMF 9.11.2016: a private removal is a service in the household, clearing
    # waste and storage are not.
    for key in ("umzug.wohnung", "umzug.klavier", "umzug.helfer_kleintransport",
                "umzug.team_stunde", "umzug.einpackservice"):
        assert JOBS[key]["tax_35a_class"] == "haushaltsnah", key
    for key in ("umzug.entruempelung", "umzug.einlagerung", "umzug.buero", "umzug.halteverbot",
                "umzug.moebellift", "umzug.einzeltransport"):
        assert JOBS[key]["tax_35a_class"] == "none", key


# ── Corrected Umzug jobs ─────────────────────────────────────────────────
def test_piano_prices_follow_the_kind_of_instrument():
    # herold.at: 120 piano, 180 baby grand, more for a concert grand;
    # meister-job.de: 120-180 / 280-450 / 400-700.
    for c, lo, hi in (("AT", 125, 180), ("DE", 235, 450)):
        up = net("umzug.klavier", c)
        small = net("umzug.klavier", c, kl_art="stutzfluegel")
        big = net("umzug.klavier", c, kl_art="konzertfluegel")
        assert up < small < big and lo <= small <= hi, (c, small)
    assert "fluegel_gewicht" in notes(est("umzug.klavier", kl_art="konzertfluegel"))
    assert "Konzertflügel" in texts(est("umzug.klavier", kl_art="konzertfluegel"))
    for c in COUNTRIES:
        assert all(r["ok"] for r in E.band_checks("umzug.klavier", c)), c


@pytest.mark.parametrize("key,answer,value,note", [
    ("umzug.klavier", "kl_stimmen", True, "stimmen_angebot"),
    ("umzug.klavier", "kl_versicherung", True, "versicherung_angebot"),
    ("umzug.wohnung", "wm_versicherung", True, "versicherung_angebot"),
    ("umzug.wohnung", "einpacken", "selbst_material", "packmaterial_angebot")])
def test_an_answer_without_an_austrian_price_says_so(key, answer, value, note):
    at, de = est(key, "AT", **{answer: value}), est(key, "DE", **{answer: value})
    assert at["lines_net_before_minimum"] == net(key, "AT") and note in notes(at)
    assert de["lines_net_before_minimum"] > net(key, "DE") and note not in notes(de)


@pytest.mark.parametrize("country", COUNTRIES)
def test_a_move_pays_for_the_distance(country):
    more = net("umzug.wohnung", country, wm_km=100) - net("umzug.wohnung", country)
    assert 42 <= more <= 200      # trustlocal.de: 0.50-1.50 a km
    assert "30 km" in texts(est("umzug.wohnung", country, wm_km=100))


def test_austrian_move_is_inside_the_austrian_page():
    # regionalsuche.at: four rooms and more 1,200-1,800, VAT not stated.
    assert 1000 <= net("umzug.wohnung", "AT", qty=40) <= 1800


def test_the_floor_slows_the_carrying_only():
    def line(r, key):
        return next(ln for ln in r["lines"] if ln["rate_key"].endswith(key))
    a, b = est("umzug.wohnung"), est("umzug.wohnung", stockwerk_auszug="ab_5")
    assert line(b, ".tragen")["unit_price"] > line(a, ".tragen")["unit_price"]
    rest = [[ln["unit_price"] for ln in r["lines"] if not ln["rate_key"].endswith(".tragen")]
            for r in (a, b)]
    assert rest[0] == rest[1]


def test_reassembly_in_a_german_move_keeps_its_own_hours():
    # Ten pieces at the page's hours in both countries (39 and 40 EUR an hour).
    ten = net("umzug.wohnung", "DE", wm_moebel_stk=10) - net("umzug.wohnung", "DE")
    ten_at = net("umzug.wohnung", "AT", wm_moebel_stk=10) - net("umzug.wohnung", "AT")
    assert ten / 40 == pytest.approx(ten_at / 39, rel=0.01)


@pytest.mark.parametrize("country", COUNTRIES)
def test_a_clearance_asks_for_the_floor_and_credits_valuables(country):
    prices = [net("umzug.entruempelung", country, ue_stock=s)
              for s in ("eg_lift", "1", "2", "ab_3")]
    assert prices == sorted(set(prices))
    # clean-invoice.com: +5-10 % a floor; rechner-portal.de: cellar +15 %.
    assert 1.05 <= prices[1] / prices[0] <= 1.10
    cellar = net("umzug.entruempelung", country, ue_objekt="keller")
    assert 1.08 <= cellar / prices[0] <= 1.18
    # A cellar is its own floor.
    assert net("umzug.entruempelung", country, ue_objekt="keller", ue_stock="ab_3") == cellar
    credit = est("umzug.entruempelung", country, ue_wert="einige")
    assert 0.70 <= credit["lines_net_before_minimum"] / prices[0] <= 0.90
    assert "abzüglich Wertanrechnung" in texts(credit)


# ── Corrected Montage jobs ───────────────────────────────────────────────
@pytest.mark.parametrize("country", COUNTRIES)
def test_insect_screen_is_priced_when_it_is_brought(country):
    own, brought = est("montage.fliegengitter", country), est("montage.fliegengitter", country,
                                                              fg_mitliefern=True)
    assert "element_bauseits" in notes(own) and "element_bauseits" not in notes(brought)
    assert (brought["lines_net_before_minimum"] - own["lines_net_before_minimum"]
            == pytest.approx(108.5, abs=1))         # 80-150 gross, net per screen
    assert JOBS["montage.fliegengitter"]["market_band_at"] is None


@pytest.mark.parametrize("country", COUNTRIES)
def test_an_opening_without_an_old_door_has_no_removal(country):
    bare = est("montage.innentuer", country, it_alttuer=False)
    assert bare["lines_net_before_minimum"] < net("montage.innentuer", country)
    assert "ntsorg" not in texts(bare) and "altbauteil_entsorgung" not in notes(bare)


@pytest.mark.parametrize("country", COUNTRIES)
def test_a_plastered_shutter_box_is_opened(country):
    more = (net("montage.rollladen", country, zugang_kasten="zugeputzt")
            - net("montage.rollladen", country))
    assert more > 100
    motor = (net("montage.rollladen", country, zugang_kasten="zugeputzt", fehler="motor")
             - net("montage.rollladen", country, fehler="motor"))
    assert motor == pytest.approx(more, rel=0.02)   # the fault does not move the box


def test_the_quote_names_what_is_supplied():
    for key, answer, value, word in (
            ("vordach.montage", None, None, "Glas"),
            ("montage.kuechenfronten_tauschen", "kf_material", "massiv", "Massivholz"),
            ("montage.arbeitsplatte_tauschen", "ap_material", "massivholz", "Massivholz"),
            ("barrierefrei.rampe", "rp_art", "schwelle", "Schwellenrampe"),
            ("schluessel.tueroeffnung", "beschaedigung", True, "aufbohren")):
        r = est(key, **({answer: value} if answer else {}))
        if key == "schluessel.tueroeffnung":
            r = est(key, beschaedigung=False) if word not in texts(r) else r
        assert word in texts(r), (key, texts(r))


def test_work_on_the_outside_wall_says_who_brings_the_scaffold():
    for key in ("montage.markise", "vordach.montage"):
        assert "hoehe_hilfsmittel_aussen" in notes(est(key)), key


def test_bulky_waste_needs_no_container():
    for key in ("montage.arbeitsplatte_tauschen", "montage.kuechenfronten_tauschen"):
        assert "Entsorgung" in texts(est(key)), key
        r = est(key)
        assert "Container" not in texts(r) and r["container"] is None, key
    # A whole kitchen and rubble still name one.
    assert est("montage.kueche_abbau", qty=4)["container"]
    assert est("abriss.bad")["container"]


def test_the_kitchen_tear_out_has_one_set_of_hours():
    def hours(key):
        return next(o for o in JOBS[key]["operations"] if o["key"] == "abbau")["hours_per_unit"]
    assert hours("montage.kueche") == hours("montage.kueche_abbau")
