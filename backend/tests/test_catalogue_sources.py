"""Catalogue Wave D, "sources": structured sources, derived confidence, band
VAT, and the export harness (E17, E18, E20; int-07, int-08, int-20, eng-16).

Each test reads the shipped catalogue or the generator that writes it:
  · every source is a dict of six keys, and confidence is what the sources
    earn per country — never more;
  · a country whose band no page of its own backs is "low" there (int-08);
  · a band recorded gross is compared net (rates-07);
  · the generator's band check agrees with the app's, within 0.5 %, on every
    job in both countries (int-20);
  · the harness rejects each class of fault it was written for;
  · the export reproduces the shipped JSON byte for byte.
"""
import copy
import json
import shutil
import subprocess
import re
import sys
from dataclasses import replace
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "tools" / "catalogue"))

from services import catalogue_ui as U  # noqa: E402
from services import estimator as E  # noqa: E402

import alljobs  # noqa: E402
import engine  # noqa: E402
import harness  # noqa: E402
import sources as SRC  # noqa: E402

DATA = BACKEND / "data" / "estimation_catalogue.json"
CAT = json.loads(DATA.read_text())
JOBS = {j["key"]: j for j in CAT["jobs"]}
GEN = {j.key: j for j in alljobs.ALL_JOBS}
RANK = {"low": 0, "medium": 1, "high": 2}
PAIRS = [(k, c) for k in sorted(JOBS) for c in ("AT", "DE")]


# ── E17: shape and derived confidence ────────────────────────────────────
def test_every_source_is_a_dict_of_the_contract():
    for j in CAT["jobs"]:
        for s in j["sources"]:
            assert isinstance(s, dict), (j["key"], s)
            assert set(s) == {"url", "figure", "unit", "as_of", "vat", "country"}, j["key"]
            assert not SRC.shape_errors(s), (j["key"], SRC.shape_errors(s))


def test_dead_and_unsourced_pages_are_gone():
    """int-07: the 404 pages, the index pages and the snippets without a URL."""
    urls = {s["url"] for j in CAT["jobs"] for s in j["sources"]}
    for dead in ("fixbuddy.at/ratgeber/was-kostet-maler", "daibau.at/baukostenrechner/fassade",
                 "daibau.at/baukostenrechner/gartengestaltung",
                 "daibau.at/baukostenrechner/fliesenlegerarbeiten",
                 "daibau.at/baukostenrechner/bodenbelaege", "my-hammer.at"):
        # Wave E P12: a dead path, not every path it starts (daibau's live
        # ".../fassaden", opened 24.12.2026, is not the dead ".../fassade").
        assert not any(re.search(re.escape(dead) + r"(?![\w-])", u) for u in urls), dead


@pytest.mark.parametrize("key", sorted(JOBS))
def test_confidence_is_earned(key):
    j = JOBS[key]
    derived = {c: SRC.derived_confidence(j["sources"], c) for c in ("AT", "DE")}
    assert RANK[j["confidence"]] <= max(RANK[d] for d in derived.values()), (key, derived)
    for c in ("AT", "DE"):
        # Without a market range in the country it is always "low".
        want = (min(j["confidence"], derived[c], key=RANK.get)
                if j["market_band_" + c.lower()] else "low")
        assert j["confidence_by_country"][c] == want, (key, c)


def test_derived_confidence_counts_distinct_pages_with_a_figure():
    a = {"url": "https://a.example/x", "figure": "5-8", "unit": "m²", "as_of": "2026",
         "vat": "net", "country": "AT"}
    assert SRC.derived_confidence([a], "AT") == "medium"
    assert SRC.derived_confidence([a, dict(a)], "AT") == "medium"   # same page twice
    assert SRC.derived_confidence([a, {**a, "url": "https://b.example/"}], "AT") == "high"
    assert SRC.derived_confidence([a, {**a, "url": "https://b.example/"}], "DE") == "low"
    assert SRC.derived_confidence([{**a, "figure": ""}], "AT") == "low"
    assert SRC.derived_confidence([{**a, "country": "AT+DE"}], "DE") == "medium"


def test_a_band_without_its_own_country_source_is_low_there():
    """int-08: DE bands that only Austrian pages back are "low" in Germany."""
    only_at = [j for j in CAT["jobs"] if j["band_source_country"]["DE"] == "AT"]
    assert only_at
    for j in only_at:
        assert j["confidence_by_country"]["DE"] == "low", j["key"]
        assert E.confidence_for(j, "DE") == "low"
    # garten.bewaesserung was the example here until Wave D rates gave its DE
    # band a German page (de_bands.py); fliesen.terrasse still has none.
    j = JOBS["fliesen.terrasse"]
    assert j["band_source_country"] == {"AT": "AT", "DE": "AT"}
    assert E.survey("fliesen.terrasse", "DE")["job"]["confidence"] == "low"
    assert E.estimate("fliesen.terrasse", {}, country="DE")["job"]["confidence"] == "low"
    assert JOBS["garten.bewaesserung"]["band_source_country"] == {"AT": "AT", "DE": "DE"}


def test_band_meta_is_written_per_country():
    for j in CAT["jobs"]:
        assert set(j["band_vat"]) == {"AT", "DE"}
        assert set(j["band_vat"].values()) <= {"net", "gross", "unknown"}
        assert set(j["band_source_country"].values()) <= {"AT", "DE", "none"}
        for c in ("AT", "DE"):
            if j["band_source_country"][c] == "none":
                assert j["band_as_of"][c] == "" and j["confidence_by_country"][c] == "low"
    assert JOBS["maler.innenanstrich"]["band_as_of"]["AT"] == "2026-06-08"


# ── E18: gross bands are compared net ────────────────────────────────────
def test_a_gross_band_is_taken_net(monkeypatch):
    job = copy.deepcopy(JOBS["maler.decke"])
    job["band_vat"] = {"AT": "gross", "DE": "net"}
    assert E.net_band(job, "AT") == [round(job["market_band_at"][0] / 1.2, 2),
                                    round(job["market_band_at"][1] / 1.2, 2)]
    assert E.net_band(job, "DE") == list(job["market_band_de"])
    gen = replace(GEN["maler.decke"], band_vat={"DE": "gross"})
    assert engine.band_net(gen, "DE") == (round(gen.market_band_de[0] / 1.19, 2),
                                         round(gen.market_band_de[1] / 1.19, 2))


def test_no_band_is_left_all_gross_without_a_declaration():
    assert not harness.band_vat_declared(alljobs.ALL_JOBS)
    assert all("gross" not in j["band_vat"].values() for j in CAT["jobs"])


def test_montage_innentuer_band_is_net():
    """The band was clean-invoice's gross 120-280 per door compared with a net
    estimate; it is that figure net now, and the default still lands in it."""
    j = JOBS["montage.innentuer"]
    assert j["market_band_at"] == [100, 250] and j["market_band_de"] == [105, 235]
    for c in ("AT", "DE"):
        assert E.band_check("montage.innentuer", c)["ok"]


# ── E20: the generator agrees with the app ───────────────────────────────
@pytest.mark.parametrize("key,country", PAIRS)
def test_engine_band_check_matches_the_estimator(key, country):
    app = E.band_check(key, country)
    gen = engine.band_check(GEN[key], country)
    if app is None or gen is None:
        # No band in this country (Wave D newbuild: elektrik.zaehlerschrank
        # is German only) — both sides must say so.
        assert app is None and gen is None, (key, country)
        return
    assert app["qty"] == gen["qty"]
    assert gen["value"] == pytest.approx(app["value"], rel=0.005), (key, country)
    assert app["ok"] and gen["ok"]


def test_harness_is_clean():
    assert harness.run(alljobs.ALL_JOBS) == {}


def _one(job, **kw):
    return harness.run([replace(job, **kw)])


def test_harness_rejects_each_fault():
    j = GEN["maler.decke"]
    assert "derived confidence" in _one(j, confidence="high", sources=[])
    assert "source shape" in _one(j, sources=[{"url": "http://x", "figure": "1"}])
    assert "total band implies typical (1, 1)" in _one(j, band_basis="total",
                                                        typical_size=(1, 3))
    q = next(q for q in j.guided_form if q.type == "choice")
    bad_q = replace(q, default="gibt_es_nicht")
    assert "answer tables, bool keys, default in options" in _one(
        j, guided_form=[bad_q if x is q else x for x in j.guided_form])
    dead = replace(q, uplift={}, material_uplift={}, drops={}, drops_disposal={},
                   note_if={}, adds={}, affects="variant")
    assert "dead question" in _one(
        j, guided_form=[dead if x is q else x for x in j.guided_form])
    op = j.operations[0]
    assert "rate key unit" in _one(j, operations=[op, replace(op, unit="lfm")])
    assert "band at app-open size" in _one(j, market_band_at=(1, 2))


def test_bool_tables_are_keyed_as_the_estimator_reads_them():
    j = GEN["sanitaer.bad_basis"]
    q = next(q for q in j.guided_form if q.type == "bool")
    bad = replace(q, note_if={"ja": "steigleitung_zusatz"})
    assert harness.answer_tables([replace(
        j, guided_form=[bad if x is q else x for x in j.guided_form])])


# ── eng-16: what the card is sent ────────────────────────────────────────
def test_card_sources_put_the_country_first_and_bare_pages_last():
    rows = U.card_sources(JOBS["elektrik.balkonkraftwerk"], "AT")
    assert rows[0]["country"] == "AT" and rows[0]["figure"]
    assert rows[-1]["figure"] == ""
    assert all(set(r) == {"url", "figure", "unit", "as_of", "vat", "country"} for r in rows)


# ── the export reproduces what ships ─────────────────────────────────────
def test_export_reproduces_the_shipped_json(tmp_path):
    """Run the generator in a copy whose output lands beside it, and compare."""
    dest = tmp_path / "backend"
    shutil.copytree(BACKEND / "tools" / "catalogue", dest / "tools" / "catalogue",
                    ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(BACKEND / "services", dest / "services",
                    ignore=shutil.ignore_patterns("__pycache__"))
    (dest / "data").mkdir()
    subprocess.run([sys.executable, "export.py"], cwd=dest / "tools" / "catalogue",
                   check=True, capture_output=True)
    assert (dest / "data" / "estimation_catalogue.json").read_bytes() == DATA.read_bytes()
