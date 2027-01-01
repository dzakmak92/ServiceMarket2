"""Garten audit (1 January 2027): the findings fixed on the existing jobs, the
18 new ones (tools/catalogue/audit_garten.py) and the yearly care package. On
the catalogue before the audit these fail; the translation and section checks
are rules that held before and have to go on holding."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services import catalogue_i18n as I18N  # noqa: E402
from services import catalogue_ui as UI  # noqa: E402
from services import estimate_links as LINKS  # noqa: E402
from services import estimate_package as P  # noqa: E402
from services import estimator as E  # noqa: E402

NEW = {
    # job: countries whose band a page backs
    "garten.stunde": ("DE",), "garten.platten_verlegen": ("AT", "DE"),
    "garten.rasen_duengen": ("DE",), "garten.bewaesserung_wartung": ("DE",),
    "garten.gartentor": ("AT",), "garten.straeucher_pflanzen": ("DE",),
    "garten.randsteine": ("AT", "DE"), "garten.pflaster_reparatur": ("AT",),
    "garten.zaun_reparatur": ("AT",), "garten.strauch_roden": ("DE",),
    "garten.baumkontrolle": (), "garten.gartenplanung": ("AT", "DE"),
    "garten.gelaende_modellieren": ("DE",), "garten.natursteinmauer": ("DE",),
    "garten.winterfest": ("DE",), "garten.grabpflege": ("AT",),
    "garten.wiese_maehen": (), "garten.teich_pflege": ("AT",),
}


def est(job, country="AT", **answers):
    job = job if "." in job else f"garten.{job}"
    answers.setdefault("qty", E.app_open_qty(E.get_job(job)))
    return E.estimate(job, answers, country=country)


def lines(r):
    return {ln["description"]: ln for ln in r["lines"]}


def notes(r):
    return {n["key"]: n for n in r["notes"]}


def net(r):
    return r["lines_net_before_minimum"]


# ── Winter service: a season is its visits ───────────────────────────────
def test_the_season_follows_the_number_of_visits():
    r = est("winterdienst", qty=100)
    assert lines(r)["Anfahrt und Rüsten, je Einsatz"]["qty"] == 15
    assert net(est("winterdienst", qty=100, wd_einsaetze=30)) > 1.8 * net(r)
    # meister-job: 30 m² with 15 visits 890 EUR, flat 600. It was 178.
    assert 600 <= net(est("winterdienst", qty=30)) <= 890


def test_standby_is_charged_once():
    a = est("winterdienst", bereitschaft="bereitschaft_24",
            wd_abrechnung="bereitschaft_plus_einsatz")
    b = est("winterdienst", wd_abrechnung="bereitschaft_plus_einsatz")
    assert sum("Bereitschaft" in t for t in lines(a)) == 1 and net(a) == net(b)


# ── Trees ────────────────────────────────────────────────────────────────
def test_the_austrian_felling_price_follows_austrian_pages():
    assert 330 <= net(est("baumfaellung", qty=1)) <= 800
    assert net(est("baumfaellung", qty=1)) < net(est("baumfaellung", "DE", qty=1))
    # The stump keeps its own daibau price (120-200) beside the cheaper felling.
    assert 120 <= est("baumfaellung", qty=1)["optional_lines"][0]["unit_price"] <= 200


def test_the_platform_is_hired_by_the_day():
    one, three = (est("baumschnitt", qty=3, groesse="gross", buehne_tage=n) for n in (1, 3))
    assert round(net(three) - net(one), 2) == 860
    assert lines(three)["Hubarbeitsbühne, Miete je Tag"]["qty"] == 3


def test_piecewise_felling_is_in_the_price_and_the_note_says_so():
    assert "im Preis enthalten" in notes(est("baumfaellung"))["stueckfaellung"]["text_de"]
    assert "nach tatsächlichem Aufwand" not in notes(est("baumfaellung"))[
        "stueckfaellung"]["text_de"]


def test_the_german_cutting_season_stays_in_germany():
    for job in ("garten_roden", "hecke_roden", "strauch_roden"):
        assert "gehoelz_beseitigen" in notes(est(job, "DE"))
        assert "gehoelz_beseitigen" not in notes(est(job, "AT"))
    at, de = (str(notes(est("hecke_schnitt", c))) for c in ("AT", "DE"))
    assert "§ 39" in de and "§ 39" not in at


# ── Fence, walls, paving, drainage ───────────────────────────────────────
def test_the_fence_is_priced_per_country():
    at, de = (net(est("zaun", c, qty=60)) / 60 for c in ("AT", "DE"))
    assert 36 <= at <= 115 and 75 <= de <= 150 and at < de


def test_gates_may_have_a_drive():
    plain = net(est("zaun", tor="schiebetor"))
    assert net(est("zaun", tor="schiebetor_antrieb")) > plain
    assert "Gartentür einflügelig mit Antrieb" in lines(est("zaun", tor="einfluegelig_elektrisch"))


@pytest.mark.parametrize("job,question,line", [
    ("zaun", "za_typ", "Doppelstabmatten montieren"),
    ("zisterne", "zi_volumen", "Erdtank aus Kunststoff, 5.000 l"),
])
def test_a_line_is_named_after_the_answer(job, question, line):
    other = {"za_typ": "holz", "zi_volumen": "3000"}[question]
    assert line in lines(est(job))
    assert line not in lines(est(job, **{question: other}))


def test_shafts_of_a_drain_are_counted():
    two, four = (net(est("drainage", dr_schaechte=n)) for n in (2, 4))
    assert round(four - two, 2) == 220


def test_a_thin_gabion_costs_less_than_a_wall():
    assert net(est("mauer_gabione", mg_dicke="zaun_25")) < net(est("mauer_gabione"))
    assert E.get_job("garten.mauer_gabione")["market_band_de"] is None


def test_no_digging_on_a_slab():
    r = est("terrasse_holz", unterkonstruktion="platte")
    assert "Untergrund herstellen" not in lines(r)


def test_dirt_is_asked_once():
    keys = {q["key"] for q in E.survey("garten.pflaster_reinigung")["form"]}
    assert "pr_schmutz" in keys and "condition" not in keys
    a, b, c = (net(est("pflaster_reinigung", pr_schmutz=s)) for s in ("normal", "stark", "extrem"))
    assert a < b < c


# ── Pool, shed, robot, clearing ──────────────────────────────────────────
def test_the_pool_names_what_is_in_it():
    r = lines(est("pool"))
    assert {"Betonplatte unter dem Becken", "Hinterfüllen und verdichten",
            "Kran zum Einheben des Beckens"} <= set(r)
    assert round(net(est("pool")) - net(est("pool", po_kran=False)), 2) == 800
    small = lines(est("pool", groesse="klein"))["Kran zum Einheben des Beckens"]
    assert small["unit_price"] == 800        # the size moves the basin, not the crane


def test_the_shed_follows_its_size():
    a, b, c = (net(est("gartenhaus", gh_groesse=s)) for s in ("bis_6", "bis_12", "bis_20"))
    assert a < b < c


def test_a_robot_without_wire_needs_no_wire():
    wire, free = est("maehroboter_installation"), est("maehroboter_installation", mr_draht="ohne")
    assert "Begrenzungs- und Suchdraht verlegen" in lines(wire)
    assert "Begrenzungs- und Suchdraht verlegen" not in lines(free) and net(free) < net(wire)
    # "The robot itself is not included" only where it was asked for.
    assert "maehroboter_geraet" not in notes(wire)
    assert "maehroboter_geraet" in notes(est("maehroboter_installation", mr_geraet="liefern"))


def test_clearing_follows_what_grows_there():
    low, mid, high = (net(est("garten_roden", "DE", gr_bewuchs=b))
                      for b in ("wiese", "gestruepp", "verholzt"))
    assert low < mid < high and 2000 <= mid <= 2200      # clean-invoice: 2,040 net


def test_what_stays_is_not_loaded():
    r = lines(est("hecke_schnitt", gruenschnitt="verbleibt"))
    assert "Grünschnitt aufladen und entsorgen" not in r and "Hecke schneiden" in r


@pytest.mark.parametrize("job", [
    "kiesweg", "kunstrasen", "gartenhaus", "hecke_roden", "erdarbeiten_regie", "stuetzmauer"])
def test_the_cable_question_says_something(job):
    for c in ("AT", "DE"):
        a, b = (set(notes(est(job, c, leitungen=v))) for v in ("unbekannt", "bekannt"))
        assert a != b


# ── § 35a EStG ───────────────────────────────────────────────────────────
@pytest.mark.parametrize("job,answers,cls", [
    ("garten.vertikutieren", {}, "haushaltsnah"), ("garten.baumschnitt", {}, "haushaltsnah"),
    ("garten.stunde", {"gs_arbeit": "pflege"}, "haushaltsnah"),
    ("garten.stunde", {"gs_arbeit": "bau"}, "handwerker"),
    ("garten.gartenplanung", {}, "none"), ("garten.grabpflege", {}, "none"),
])
def test_the_household_deduction(job, answers, cls):
    assert LINKS.tax_class(E.get_job(job), answers) == cls


# ── The new jobs ─────────────────────────────────────────────────────────
@pytest.mark.parametrize("key", NEW)
def test_a_new_job_is_complete(key):
    j = E.get_job(key)
    assert len(j["guided_form"]) >= 4 and j["operations"] and j["sources"]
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


@pytest.mark.parametrize("key", NEW)
def test_every_answer_of_a_new_job_does_something(key):
    for q in E.survey(key)["form"]:
        if q["key"] in ("qty", "condition", "access") or q.get("is_quantity"):
            continue
        values = {"bool": [True, False], "number": [1, 7]}.get(
            q["type"], [o[0] for o in q.get("options") or []])
        seen = {(net(r), frozenset(notes(r)))
                for r in (est(key, **{q["key"]: v}) for v in values)}
        assert len(seen) > 1, (key, q["key"])


@pytest.mark.parametrize("key,number,line", [
    ("garten.stunde", "gs_gruen", "Grünschnitt abfahren und entsorgen, je m³"),
    ("garten.platten_verlegen", "pv_rand", "Randsteine in Beton setzen"),
    ("garten.zaun_reparatur", "zr_pfosten", "Pfosten tauschen und neu betonieren"),
    ("garten.gelaende_modellieren", "gm_erde", "Humus liefern und einbauen"),
    ("garten.gelaende_modellieren", "gm_abfuhr", "Erde laden und abfahren"),
    ("garten.winterfest", "wf_kuebel", "Kübelpflanze einpacken und umstellen"),
])
def test_numbers_reach_their_line(key, number, line):
    assert lines(est(key, **{number: 7}))[line]["qty"] == 7


def test_two_gardeners_are_two_times_the_hours():
    r = lines(est("stunde", qty=4, gs_personen=2))
    assert r["Gartenpflege, Arbeitszeit"]["qty"] == 8
    assert "Gartenbau, Arbeitszeit" in lines(est("stunde", gs_arbeit="bau"))


def test_the_gate_repair_prices_its_parts():
    r = est("gartentor", gt_art="reparatur")
    assert "tor_ersatzteile" in notes(r) and "Tor einstellen, Teile tauschen" in lines(r)
    assert net(r) < 300 < net(est("gartentor"))


# ── The package: a year of garden care ───────────────────────────────────
def test_a_year_of_care_is_visits_times_one_visit():
    r = P.estimate_package("garten_jahrespflege", {}, country="DE")
    mow = next(p for p in r["positions"] if p["job_key"] == "garten.rasenmaehen")
    assert mow["visits"] == 14
    assert mow["lines_net"] == pytest.approx(14 * mow["visit_net"], abs=0.01)
    assert r["total_net"] == pytest.approx(sum(p["lines_net"] for p in r["positions"]), abs=0.01)
    assert {p["job_key"] for p in r["optional_positions"]} == {
        "garten.winterdienst", "garten.vertikutieren"}
    # clean-invoice: 200-500 m² with lawn, hedge, beds, fertiliser 2,400-4,800
    # a year, VAT not stated: near its lower end at the German VAT.
    assert 2400 <= r["total_gross"] <= 4800


def test_visits_and_zeros_are_taken():
    full = P.estimate_package("garten_jahrespflege", {})["total_net"]
    less = P.estimate_package("garten_jahrespflege", {"maehen": 7})["total_net"]
    assert less < full
    r = P.estimate_package("garten_jahrespflege", {"hecke": 0, "laubgaenge": 0})
    assert not {"garten.hecke_schnitt", "garten.laub"} & {p["job_key"] for p in r["positions"]}


def test_a_package_without_visits_is_untouched():
    for key, b in E.catalogue()["bundles"].items():
        if key != "garten_jahrespflege":
            assert not any("visits" in p or "visits_from" in p for p in b["positions"])
            # Fliesen/Boden audit: a bathroom without old tiles takes a 0.
            assert key == "bad_fliesen" or not any(i.get("zero") for i in b["inputs"])


# ── Words and places ─────────────────────────────────────────────────────
def test_every_text_of_the_trade_is_translated():
    have, missing = I18N.translated_keys(), set()
    for j in E.catalogue()["jobs"]:
        if j["trade"] != "garten":
            continue
        texts = [j["label_de"], *(j.get("label_de_country") or {}).values(),
                 *(o["label_de"] for o in j["operations"]), *(j.get("photo_requests") or [])]
        for q in j["guided_form"]:
            texts += [q["label_de"], *(o[1] for o in q.get("options") or [])]
            texts += [t for row in (q.get("op_labels") or {}).values() for t in row.values()]
            if q.get("help_de"):
                assert set(UI.FIELD_HELP_I18N[q["key"]]) == {"en", "tr", "es"}, q["key"]
        for q in j.get("buyer_questions") or []:
            texts += [q["label_de"], *(t for _v, t in q.get("options") or [])]
        missing |= {t for t in texts if t not in have}
    assert not missing


def test_every_job_has_one_place_on_the_page():
    placed = [k for _s, _t, keys in UI.SECTIONS["garten"] for k in keys]
    jobs = {j["key"] for j in E.catalogue()["jobs"] if j["trade"] == "garten"}
    assert sorted(placed) == sorted(jobs)
    zoned = [s for _z, _t, secs in UI.ZONES["garten"] for s in secs]
    assert sorted(zoned) == sorted(k for k, _t, _j in UI.SECTIONS["garten"])


def test_every_garden_job_asks_the_buyer():
    for j in E.catalogue()["jobs"]:
        if j["trade"] == "garten":
            assert len(j["buyer_questions"]) >= 2 and j["photo_requests"], j["key"]
            assert j["aliases_de_at"] and j["aliases_de_de"], j["key"]
