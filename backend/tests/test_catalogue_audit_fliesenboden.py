"""Fliesen and Boden audit, 1 January 2027
(tools/catalogue/audit_fliesenboden.py and the corrected jobs of the two trades)."""
import json
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "tools" / "catalogue"))

import audit_fliesenboden  # noqa: E402
from services import catalogue_i18n as I  # noqa: E402
from services import catalogue_ui as U  # noqa: E402
from services import estimate_package as P  # noqa: E402
from services import estimator as E  # noqa: E402

CAT = json.loads((BACKEND / "data" / "estimation_catalogue.json").read_text())
JOBS = {j["key"]: j for j in CAT["jobs"]}
NEW = [j.key for j in audit_fliesenboden.JOBS]
TRADES = ("fliesen", "boden")
COUNTRIES = ("AT", "DE")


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
    assert len(NEW) == len(set(NEW)) == 12
    assert set(NEW) <= set(JOBS)


@pytest.mark.parametrize("country", COUNTRIES)
@pytest.mark.parametrize("key", NEW)
def test_a_new_job_is_priced(key, country):
    job = JOBS[key]
    assert E.priced_in(job, country) and net(key, country) > 0
    for row in E.band_checks(key, country):
        assert row["ok"], row
    if not job["market_band_" + country.lower()]:
        assert country in job["offer_without_band"]
        assert E.confidence_for(job, country) == "low"


@pytest.mark.parametrize("key", NEW)
def test_a_new_job_is_complete(key):
    job = JOBS[key]
    assert job["aliases_de_at"] and job["aliases_de_de"]
    assert len(job["buyer_questions"]) >= 2 and job["photo_requests"] and job["sources"]


def test_every_text_of_the_two_trades_is_translated():
    have, missing = I.translated_keys(), set()
    for job in JOBS.values():
        if job["trade"] not in TRADES:
            continue
        shown = [job["label_de"]] + [o["label_de"] for o in job["operations"]]
        note_keys = list(job["note_keys"]) + [r["note"] for r in job.get("note_rules") or []]
        for o in job["operations"]:
            note_keys += o.get("note_keys") or []
        for q in job["guided_form"]:
            shown += [q["label_de"]] + [label for _v, label in q.get("options") or []]
            note_keys += (q.get("note_if") or {}).values()
        for q in job["buyer_questions"]:
            shown += [q["label_de"]] + [label for _v, label in q.get("options") or []]
        shown += job["photo_requests"]
        for n in note_keys:
            shown += [CAT["notes"][n]["de"], *(CAT["notes"][n].get("de_country") or {}).values()]
        missing |= {s for s in shown if s not in have}
    assert not missing


@pytest.mark.parametrize("trade", TRADES)
def test_every_visible_job_of_the_trade_has_a_section(trade):
    placed = [k for _s, _t, keys in U.SECTIONS[trade] for k in keys]
    visible = {j["key"] for j in E.jobs(include_hidden=True)
               if j["trade"] == trade and not j.get("hidden")}
    assert visible <= set(placed) and len(placed) == len(set(placed))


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


@pytest.mark.parametrize("country", COUNTRIES)
def test_dry_screed_has_the_same_hours_as_in_drywall(country):
    def hours(key):
        return sum(ln.get("hours") or 0 for ln in est(key, country)["lines"])
    a, b = JOBS["estrich.trocken"], JOBS["trockenbau.trockenestrich"]
    assert [(o["hours_per_unit"], o["material_per_unit"]) for o in a["operations"]] == \
        [(o["hours_per_unit"], o["material_per_unit"]) for o in b["operations"]]
    assert hours("estrich.trocken") == hours("trockenbau.trockenestrich")
    assert a["trade"] == "boden"


def test_a_level_shower_leaves_the_drain_to_the_plumber():
    r = est("fliesen.dusche_bodengleich", "DE", belag_bauseits=False)
    assert "dusche_ablauf" in notes(r) and "Wandfliesen liefern" in texts(r)
    # skylinebau: 1,400-3,200 EUR net with drain and channel.
    assert net("fliesen.dusche_bodengleich", "AT") < 1400
    assert JOBS["fliesen.dusche_bodengleich"]["site_visit_required"]


def test_scratches_are_cheaper_than_new_staves():
    for c in COUNTRIES:
        k = "boden.parkett_reparieren"
        assert net(k, c, pr_art="kratzer") < net(k, c, pr_art="lose") < net(k, c)
    assert "parkett_nass" in notes(est("boden.parkett_reparieren", pr_nass=True))


def test_moisture_limits_follow_the_country_and_the_screed():
    def text(country):
        return " ".join(n["text_de"] for n in est("boden.belegreife", country,
                                                  cm_estrich="caf")["notes"])
    assert "ÖNORM B 5236" in text("AT") and "DIN" not in text("AT")
    assert "0,5 CM-%" in text("DE") and "ÖNORM" not in text("DE")


# ── Package ──────────────────────────────────────────────────────────────
@pytest.mark.parametrize("country", COUNTRIES)
def test_bathroom_package(country):
    r = P.estimate_package("bad_fliesen", country=country)
    assert [p["job_key"] for p in r["positions"]] == [
        "fliesen.entfernen_duennbett", "fliesen.verlegen_boden", "fliesen.verlegen_wand"]
    assert [p["job_key"] for p in r["optional_positions"]] == ["fliesen.dusche_bodengleich"]
    # meister-job.de's example for 30 m² is 3,020 EUR net; this is 26 m².
    assert 2200 < r["total_net"] < 3020
    small = P.estimate_package("bad_fliesen", {"alt": 0}, country=country)
    assert "fliesen.entfernen_duennbett" not in [p["job_key"] for p in small["positions"]]


def test_bathroom_package_meets_the_viennese_example():
    # skylinebau: 5 m² floor and 22 m² wall, work only, 2,600-4,700 EUR net.
    r = P.estimate_package("bad_fliesen", {"alt": 27, "boden": 5, "wand": 22}, country="AT")
    assert 2600 <= r["total_net"] <= 4700


# ── Findings: prices ─────────────────────────────────────────────────────
def test_herringbone_parquet_works_glued_and_clicked():
    for pk in ("verklebt", "klick"):
        b = E.band_check("boden.parkett", "DE", {"verlegeart": "fischgraet", "pk_verlegung": pk})
        assert b["ok"] and b["band"] == [50, 80], b
        assert "Mehraufwand Fischgrätmuster" in texts(
            est("boden.parkett", verlegeart="fischgraet", pk_verlegung=pk))


def test_nailed_parquet_carries_no_glue_and_no_filler():
    r = texts(est("boden.parkett", pk_verlegung="genagelt"))
    assert "nageln" in r and "verkleben" not in r.lower() and "spachteln" not in r.lower()
    for c in COUNTRIES:
        assert E.band_check("boden.parkett", c, {"pk_verlegung": "genagelt"})["ok"]


def test_solid_wood_is_not_laid_floating_without_a_word():
    for art in ("massiv", "dielen"):
        assert "parkett_klick_massiv" in notes(
            est("boden.parkett", parkettart=art, pk_verlegung="klick"))
        assert "parkett_klick_massiv" not in notes(est("boden.parkett", parkettart=art))
    assert "parkett_klick_massiv" not in notes(est("boden.parkett", pk_verlegung="klick"))


def test_glued_vinyl_pays_for_the_glue():
    r = est("boden.vinyl", verlegung="vollflaechig")
    assert "Vinylkleber" in texts(r)
    assert net("boden.vinyl", verlegung="vollflaechig") > net("boden.vinyl") * 1.3


def test_oiling_replaces_the_lacquer():
    r = texts(est("boden.parkett_schleifen", oberflaeche="oel"))
    assert "Ölen" in r and "Versiegel" not in r


def test_german_stairs_and_stone_follow_german_pages():
    for key in ("fliesen.treppe", "fliesen.naturstein"):
        assert E.band_check(key, "DE")["ok"]
        assert net(key, "DE") < net(key, "AT")


def test_quick_screed_additive_is_priced_per_country():
    extra = {c: net("estrich.verlegen", c, es_flaeche=50, es_schnell=True)
             - net("estrich.verlegen", c, es_flaeche=50) for c in COUNTRIES}
    assert extra["AT"] == pytest.approx(800, abs=1)
    assert extra["DE"] == pytest.approx(200, abs=1)


def test_pedestals_need_no_mortar_and_no_tile_grout():
    r = texts(est("fliesen.terrasse", aufbau="stelzlager"))
    assert "Stelzlager" in r and "Fuge" not in r and "Splittbett" not in r
    assert E.band_check("fliesen.terrasse", "AT", {"aufbau": "stelzlager"})["ok"]


def test_a_terrace_says_whether_the_sealing_is_in():
    old, new = est("fliesen.terrasse"), est("fliesen.terrasse", te_abdichtung="neu")
    assert "terrasse_abdichtung_bestand" in notes(old)
    assert "terrasse_abdichtung" not in notes(old)
    assert "terrasse_abdichtung" in notes(new)
    assert "Abdichtung mit Anschlüssen herstellen" in texts(new)
    assert new["lines_net_before_minimum"] > old["lines_net_before_minimum"]


def test_outdoors_left_the_indoor_floor_job():
    q = next(q for q in JOBS["fliesen.verlegen_boden"]["guided_form"] if q["key"] == "raum")
    assert "aussen" not in [v for v, _ in q["options"]]
    lead = JOBS["fliesen.verlegen_boden"]["buyer_questions"]
    assert all(v != "aussen" for b in lead for v, _ in b.get("options") or [])
    # An old draft that still holds the answer opens at the standard price.
    assert net("fliesen.verlegen_boden", qty=20, raum="aussen") == \
        net("fliesen.verlegen_boden", qty=20)


def test_a_bathroom_wall_without_sealing_says_so():
    bare = est("fliesen.verlegen_wand", raum="bad", abdichtung_m2=0)
    assert "abdichtung_wand_fehlt" in notes(bare)
    assert "abdichtung_wand_fehlt" not in notes(
        est("fliesen.verlegen_wand", raum="bad", abdichtung_m2=8))
    assert "abdichtung_wand_fehlt" not in notes(est("fliesen.verlegen_wand"))
    assert "estrich" not in {v for q in JOBS["fliesen.verlegen_wand"]["guided_form"]
                             if q["key"] == "untergrund" for v, _ in q["options"]}


def test_supplied_skirting_is_a_line_of_its_own():
    k = "fliesen.sockelleisten"
    r = est(k, belag_bauseits=False)
    assert "liefern" in texts(r)
    # A ready-made skirting is quicker to fit than a cut one.
    assert net(k, art="fertig") < net(k)


def test_lifted_stair_and_carpet_coverings_cost_something():
    assert net("boden.teppich", belag_bauseits=False) > net("boden.teppich") * 2
    assert "Fliesen für die Stufen liefern" in texts(est("fliesen.treppe", belag_bauseits=False))


def test_removing_glued_parquet_in_germany_stays_in_its_band():
    for c in COUNTRIES:
        for row in E.band_checks("boden.belag_entfernen", c):
            assert row["ok"], row


# ── Findings: words that bind ────────────────────────────────────────────
@pytest.mark.parametrize("key", sorted(E.ASBEST_JAHR_DE))
def test_germany_asks_for_asbestos_up_to_1996(key):
    extra = {"belagsart": "pvc_geklebt"} if key == "boden.belag_entfernen" else {}
    for year, de, at in ((1985, True, True), (1992, True, False), (1995, True, False),
                         (1997, False, False)):
        assert ("asbest_vor_1993" in notes(est(key, "DE", baujahr=year, **extra))) is de
        assert ("asbest_vor_1990" in notes(est(key, "AT", baujahr=year, **extra))) is at
        assert "asbest_vor_1990" not in notes(est(key, "DE", baujahr=year, **extra))
        assert "asbest_vor_1993" not in notes(est(key, "AT", baujahr=year, **extra))


def test_silicone_joints_keep_the_statutory_rights():
    n = CAT["notes"]["silikon_wartungsfuge"]
    for text in (n["de"], *(n.get("de_country") or {}).values()):
        assert "unterliegen nicht" not in text and "unberührt" in text


def test_austria_reads_moisture_by_its_own_standard():
    n = CAT["notes"]["restfeuchte_messung"]
    assert "ÖNORM B 5236" in n["de_country"]["AT"] and "CM-%" not in n["de_country"]["AT"]


def test_screed_notes():
    def form(**a):
        return notes(est("estrich.verlegen", **a))
    assert "estrich_caf" in form(es_art="fliess")
    assert "estrich_caf" not in form()
    assert "estrich_fbh_dicke" in form(es_fbh=True)


def test_the_mortar_bed_note_matches_the_quote():
    assert "dickbett_staerke" in notes(est("fliesen.entfernen_dickbett"))
    assert "dickbett_staerke" not in notes(est("fliesen.entfernen_dickbett", bett="duennbett"))


def test_the_austrian_tile_page_is_quoted_as_it_reads_now():
    for key in ("fliesen.entfernen_duennbett", "fliesen.verlegen_boden", "fliesen.mosaik",
                "fliesen.abdichtung"):
        rows = [s for s in JOBS[key]["sources"] if "fixbuddy" in s["url"]]
        assert rows and all(s["as_of"] == "2026-12" for s in rows)
    assert JOBS["fliesen.entfernen_duennbett"]["market_band_at"] == [18, 42]
