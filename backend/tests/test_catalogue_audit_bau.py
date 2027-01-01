"""Trockenbau, Maurer and Abriss audit, 1 January 2027
(tools/catalogue/audit_bau.py and the corrected jobs of the three trades)."""
import asyncio
import json
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "tools" / "catalogue"))
sys.path.insert(0, str(BACKEND / "tests"))

import audit_bau  # noqa: E402
from services import catalogue_ui as U  # noqa: E402
from services import estimator as E  # noqa: E402

CAT = json.loads((BACKEND / "data" / "estimation_catalogue.json").read_text())
JOBS = {j["key"]: j for j in CAT["jobs"]}
NEW = [j.key for j in audit_bau.JOBS]
TRADES = ("maurer", "trockenbau", "abriss")
COUNTRIES = ("AT", "DE")
GRAVES = ("steinmetz.grabmal_neu", "steinmetz.nachbeschriftung", "steinmetz.grabmal_abbau")


def est(key, country="DE", **answers):
    return E.estimate(key, answers, country=country)


def net(key, country="DE", **answers):
    return est(key, country, **answers)["lines_net_before_minimum"]


def texts(r):
    return " | ".join(ln["description"] for ln in r["lines"])


def notes(r):
    return [n["key"] for n in r["notes"]]


def line(r, word):
    rows = [ln for ln in r["lines"] if word in ln["description"]]
    assert rows, (word, texts(r))
    return sum(ln["qty"] * ln["unit_price"] for ln in rows)


# ── New jobs ─────────────────────────────────────────────────────────────
def test_the_new_jobs_are_shipped():
    assert len(NEW) == len(set(NEW)) == 23
    assert set(NEW) <= set(JOBS)
    assert {t: sum(k.startswith(t + ".") for k in NEW) for t in TRADES} == {
        "maurer": 10, "trockenbau": 6, "abriss": 7}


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


@pytest.mark.parametrize("key", NEW)
def test_a_new_job_has_words_form_and_section(key):
    job = JOBS[key]
    assert job["aliases_de_at"] and job["aliases_de_de"]
    assert len(job["buyer_questions"]) >= 2 and job["photo_requests"]
    assert key in [k for _s, _t, keys in U.SECTIONS[job["trade"]] for k in keys]


def test_every_answer_of_the_three_trades_can_be_priced():
    for key, job in JOBS.items():
        if job["trade"] not in TRADES:
            continue
        for q in job["guided_form"] or []:
            opts = [v for v, _ in q["options"]] if q["type"] == "choice" else (
                ["True", "False"] if q["type"] == "bool" else [3])
            for v in opts:
                for c in COUNTRIES:
                    r = E.estimate(key, {q["key"]: v}, country=c)
                    assert r["total_net"][0] >= 0, (key, q["key"], v)


def test_the_hourly_jobs_price_the_hours_ordered():
    for key, hours, people in (("maurer.regie", "mr_stunden", "mr_personen"),
                               ("trockenbau.regie", "tr_stunden", "tr_personen")):
        q = {x["key"]: x for x in JOBS[key]["guided_form"]}
        assert hours in q and people in q
        a, b = net(key, **{hours: 4}), net(key, **{hours: 8})
        assert b > a * 1.5, key


# ── Walls and openings ───────────────────────────────────────────────────
def test_an_opening_takes_its_rubble_away():
    for c in COUNTRIES:
        r = est("maurer.durchbruch", c)
        assert line(r, "Bauschutt abtransportieren") > 0
        wide = est("maurer.durchbruch", c, md_breite="breit")
        assert line(wide, "Bauschutt") > line(r, "Bauschutt") * 1.5
        assert net("maurer.durchbruch", c, md_dicke="bis_40") > net("maurer.durchbruch", c)
        assert net("maurer.durchbruch", c, md_wandart="beton") > net("maurer.durchbruch", c)


def test_a_drywall_opening_needs_no_beam_and_no_engineer():
    r = est("maurer.durchbruch", wand="leicht")
    assert "Gipskartonwand" in texts(r)
    assert "Sturz" not in texts(r) and "Statiker" not in texts(r)
    small = est("maurer.durchbruch", wand="nichttragend")
    assert "Fertigsturz" in texts(small) and "Statiker" not in texts(small)


def test_widening_a_door_in_a_bearing_wall_is_priced_as_one():
    plain = est("barrierefrei.tuerverbreiterung")
    bearing = est("barrierefrei.tuerverbreiterung", tv_wand="ja")
    for word in ("Abstützung", "Stahlsturz", "Statiker"):
        assert word in texts(bearing) and word not in texts(plain)
    # The rubble is charged once.
    assert sum("ntsorg" in ln["description"] for ln in plain["lines"]) == 1


def test_wall_thickness_is_asked_only_of_a_brick_wall():
    brick = net("abriss.nichttragende_wand", an_dicke="bis_25")
    assert brick > net("abriss.nichttragende_wand")
    stud = net("abriss.nichttragende_wand", wandart="staenderwand")
    assert net("abriss.nichttragende_wand", wandart="staenderwand", an_dicke="bis_25") == stud
    assert net("abriss.nichttragende_wand", wandart="staenderwand", an_lagen="doppelt") > stud


def test_the_stud_wall_line_says_how_often_it_is_boarded():
    assert "doppelt" not in JOBS["trockenbau.staenderwand"]["label_de"].lower()
    r = est("trockenbau.staenderwand", beplankung="einfach")
    assert "Einfach beplanken" in texts(r) and "oppelt" not in texts(r)


def test_core_drilling_follows_the_thickness():
    a, b, c = (net("beton.kernbohrung", kb_dicke=d) for d in ("bis_20", "bis_30", "bis_40"))
    assert a < b < c


def test_the_cellar_is_priced_by_depth():
    a, b, c = (net("maurer.kellerabdichtung_aussen", ka_tiefe=d)
               for d in ("bis_15", "bis_20", "bis_25"))
    assert a < b < c


# ── Demolition and asbestos ──────────────────────────────────────────────
def test_a_shed_is_priced_by_what_it_is_built_of_and_how_large():
    for c in COUNTRIES:
        solid, precast, wood = (net("abriss.gebaeude", c, ag_bauart=b)
                                for b in ("massiv", "fertig", "holz"))
        assert solid > precast > wood > 0
        assert net("abriss.gebaeude", c, ag_flaeche=36) > solid * 1.5


@pytest.mark.parametrize("country", COUNTRIES)
def test_an_asbestos_line_always_has_an_asbestos_note(country):
    seen = 0
    for key, job in JOBS.items():
        if job["trade"] not in TRADES:
            continue
        cases = [{}] + [{q["key"]: v} for q in job["guided_form"] or []
                        if q["type"] == "choice" for v, _ in q["options"]]
        for a in cases:
            r = E.estimate(key, a, country=country)
            if "asbest" in texts(r).lower() or "faserzement" in texts(r).lower():
                seen += 1
                assert any(k.startswith("asbest") for k in notes(r)), (key, a)
    assert seen >= 3


def test_the_german_asbestos_note_names_the_date_in_the_law():
    # § 5a GefStoffV: construction begun before 31 October 1993.
    for key in ("abriss.gebaeude", "abriss.entkernung", "abriss.estrich", "abriss.haus"):
        de = next(n for n in est(key, "DE")["notes"] if n["key"] == "asbest_altbau")
        at = next(n for n in est(key, "AT")["notes"] if n["key"] == "asbest_altbau")
        assert "31.10.1993" in json.dumps(de, ensure_ascii=False) and "1990" not in str(de)
        assert "GefStoffV" not in json.dumps(at, ensure_ascii=False)


def test_gypsum_is_kept_apart_under_each_countrys_rule():
    de, at = (json.dumps([n for n in est("abriss.entkernung", c)["notes"]
                          if n["key"] == "recyclinggips"], ensure_ascii=False)
              for c in ("DE", "AT"))
    assert "GewAbfV" in de and "Recyclinggips-V" not in de
    assert "Recyclinggips-V" in at and "GewAbfV" not in at


def test_germany_pays_for_the_skip_as_well_as_the_tonnes():
    for key in ("abriss.entkernung", "abriss.gebaeude"):
        assert "Container (Stellung" in texts(est(key, "DE"))
        assert "inkl. Container" in texts(est(key, "AT"))


def test_the_austrian_750_tonne_rule_stays_in_austria():
    assert "rueckbau_750t" in notes(est("abriss.haus", "AT"))
    assert "rueckbau_750t" not in notes(est("abriss.haus", "DE"))


# ── Insulation ───────────────────────────────────────────────────────────
def test_the_35c_value_is_a_german_note():
    for key in ("daemmung.oberste_geschossdecke", "daemmung.kellerdecke"):
        assert "estg_35c_daemmwert" in notes(est(key, "DE"))
        assert "estg_35c_daemmwert" not in notes(est(key, "AT"))


# ── § 35a EStG ───────────────────────────────────────────────────────────
def test_graves_and_a_demolished_house_have_no_35a_class():
    for key in GRAVES + ("abriss.haus",):
        assert JOBS[key]["tax_35a_class"] == "none", key


def _line(text, net_, job=None, **extra):
    return {"description": text, "kind": "labor", "qty": D("1"), "unit": "h",
            "unit_price": D(net_), "vat_rate": D("19"), "net_amount": D(net_),
            "vat_amount": D(net_) * D("0.19"), "source_quote_line_id": job, **extra}


def test_the_invoice_split_leaves_out_work_that_is_no_35a_work():
    from services.tax_rules import split_35a
    s = split_35a([_line("Grabstein", "100", tax_35a_class="none"), _line("Maurer", "200")])
    assert s["deductible_gross"] == D("238.00") and s["other_gross"] == D("119.00")


def test_an_invoice_line_learns_its_class_from_the_quote_line(monkeypatch):
    from repositories import invoices
    a, b = "11111111-1111-1111-1111-111111111111", "22222222-2222-2222-2222-222222222222"
    asked = []

    async def fetch(sql, *args):
        asked.append(args)
        return [{"id": a, "job_key": "steinmetz.grabmal_neu"},
                {"id": b, "job_key": "maurer.durchbruch"}]
    monkeypatch.setattr(invoices.pg, "fetch", fetch)
    lines = [_line("Grabstein", "100", a), _line("Durchbruch", "100", b), _line("frei", "100")]
    asyncio.run(invoices._add_35a_class(lines))
    assert [ln.get("tax_35a_class") for ln in lines] == ["none", None, None]
    assert asked == [([a, b],)]
    # Nothing came from a quote: no question to the database.
    asyncio.run(invoices._add_35a_class([_line("frei", "100")]))
    assert len(asked) == 1


def test_the_invoice_of_a_gravestone_prints_no_35a_hint():
    from test_invoice_pdf import _de_household, _pdf_text
    grave = [_line("Grabstein aufstellen", "100", tax_35a_class="none")]
    assert "35a" not in _pdf_text(_de_household(lines=grave))
    assert "35a" in _pdf_text(_de_household(lines=[_line("Maurerarbeit", "100")]))
