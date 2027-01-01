"""Catalogue audit, integration: what the last two checks of the engine and
of the finished catalogue found, one test per finding."""
import asyncio
from pathlib import Path

import pytest

from services import (calculator_public, catalogue_ui, estimate_links, estimate_merge,
                      estimate_package, estimator as E, op_quantity, tax_rules, units)

JOBS = {j["key"]: j for j in E.jobs(include_hidden=True)}


def est(key, country="AT", **answers):
    return E.estimate(key, answers, country=country)


def container(result):
    return [ln for ln in result["lines"] if ln.get("line_role") == E.ROLE_CONTAINER]


def merged(*results):
    lines, _ = estimate_merge.quote_lines(
        [{"result": r, "lines": [dict(ln) for ln in r["lines"]], "excluded": []}
         for r in results])
    return lines


# ── numbers from the website widget ──────────────────────────────────────
@pytest.mark.parametrize("text,want", [
    ("1.250", 1250), ("1.250,5", 1250.5), ("1,5", 1.5), ("1.5", 1.5), ("1250", 1250),
    ("1.250.000", 1250000), (" 12 ", 12)])
def test_the_public_calculator_reads_a_german_number(text, want):
    assert calculator_public._number(text) == want


def test_the_public_calculator_refuses_what_is_no_number():
    for bad in ("abc", "", "1e999", None, True):
        assert calculator_public._number(bad) is None, bad


# ── skips ────────────────────────────────────────────────────────────────
def test_skips_are_counted_by_weight_in_germany():
    r = est("abriss.estrich", "DE", qty=60)
    kg = sum(r["debris_kg"]) / 2
    payload = E.catalogue()["container_fee"]["DE"]["skip_7_10m3"]["payload_kg"]
    small, big = est("dach.ziegel_umdecken", "DE", qty=100), est("dach.ziegel_umdecken", "DE", qty=250)
    assert container(r)[0]["qty"] == max(1, -(-kg // payload))
    assert container(small)[0]["qty"] == 1 and container(big)[0]["qty"] == 2


def test_the_containers_text_agrees_with_the_price():
    for key, qty in (("abriss.estrich", 60), ("dach.ziegel_umdecken", 250),
                     ("umzug.entruempelung", 30), ("umzug.entruempelung", 8)):
        r = est(key, "DE", qty=qty)
        assert ("Mehrere" in r["container"]) == (container(r)[0]["qty"] > 1), (key, r["container"])


def test_a_quote_adds_up_what_its_positions_throw_away():
    one, two = est("umzug.entruempelung", "DE", qty=60), est("umzug.entruempelung", "DE", qty=30)
    lines = [ln for ln in merged(two, two) if ln.get("line_role") == E.ROLE_CONTAINER]
    assert [ln["qty"] for ln in lines] == [container(one)[0]["qty"]] == [6]
    # Two light positions still share one.
    light = est("abriss.estrich", "DE", qty=5)
    assert [ln["qty"] for ln in merged(light, light) if ln.get("line_role") == E.ROLE_CONTAINER] == [1]


# ── German 0 % on photovoltaics ──────────────────────────────────────────
def test_the_battery_keeps_zero_percent_whatever_its_size():
    for kwh in (10, 31, 60):
        assert est("solar.speicher_nachruesten", "DE", qty=kwh)["vat_treatment"] == "zero"
    over = est("solar.speicher_nachruesten", "DE", qty=10, sp_ueber_30kwp=True)
    assert over["vat_treatment"] != "zero"
    assert est("solar.pv_dach", "DE", qty=30)["vat_treatment"] == "zero"
    assert est("solar.pv_dach", "DE", qty=31)["vat_treatment"] != "zero"
    assert est("solar.speicher_nachruesten", "AT", qty=10)["vat_treatment"] is None


# ── lines sold per 100 m² ────────────────────────────────────────────────
def test_a_small_price_per_square_metre_is_quoted_per_hundred():
    assert units.uncefact_code("100 m²") == "ARE"
    for key in ("garten.rasenmaehen", "garten.winterdienst", "reinigung.tiefgarage"):
        for c in ("AT", "DE"):
            r = est(key, c)
            hundred = [ln for ln in r["lines"] if ln["unit"] == op_quantity.UNIT_100]
            assert hundred, key
            for ln in r["lines"]:
                if ln["unit"] == "m2":
                    assert ln["unit_price"] >= 0.5, (key, c, ln["description"])


def test_a_topped_up_price_is_the_minimum_to_the_cent():
    for qty in (37.5, 75, 100, 150):
        r = est("garten.rasenmaehen", "AT", qty=qty)
        assert r["lines_net"] == E.printed_net(r["lines"]) == 50.0, qty


# ── a region reaches the offered extras ──────────────────────────────────
def test_offered_extras_follow_the_region():
    job = "maler.fassade_reinigen"
    plain = E.estimate(job, {}, country="AT")["optional_lines"]
    vienna = E.estimate(job, {}, country="AT", region="AT-9")["optional_lines"]
    def rate(lines):
        return {ln["rate_key"]: ln["unit_price"] for ln in lines if ln["kind"] == "labor"}
    a, b = rate(plain), rate(vienna)
    assert a and all(b[k] > a[k] for k in a), (a, b)


# ── packages and subsidies use the business's own figures ────────────────
def _package(**kw):
    return estimate_package.estimate_package("bad_teilsanierung", None, country="DE", **kw)


def test_a_small_business_sees_a_package_without_vat():
    base = _package()
    small = _package(vat={"rate": 0.0, "treatment": "kleinunternehmer"})
    assert small["total_net"] == base["total_net"]
    assert small["total_gross"] == small["total_net"] < base["total_gross"]


def test_a_package_takes_the_business_own_hourly_rate():
    assert _package(hourly=(200.0, 200.0))["total_net"] > _package()["total_net"]


def test_a_subsidy_counts_what_the_customer_pays():
    r = {"lines_net": 1000.0, "country": "AT"}
    assert estimate_links.gross_of(r) == 1200.0
    assert estimate_links.gross_of({**r, "vat": {"rate": 0.0}}) == 1000.0


# ── § 35a EStG: nothing for the workshop ─────────────────────────────────
WORKSHOP = {
    "metallbau.gelaender": ["fertigung"], "metallbau.tor": ["fertigung"],
    "metallbau.fenstergitter": ["fertigung"], "metallbau.handlauf": ["zuschnitt", "bogen"],
    "metallbau.franz_balkon": ["fertigung"], "metallbau.balkon": ["gel_fertigung"],
    "metallbau.stahltreppe": ["gel_fertigung"], "metallbau.zaun": ["schmiede_fertigung"],
    "metallbau.stahltraeger": ["zuschnitt"], "metallbau.vordach": ["fertigung"],
}


@pytest.mark.parametrize("key", sorted(WORKSHOP))
def test_metal_made_in_the_workshop_is_left_out_of_35a(key):
    ops = {o["key"]: o for o in JOBS[key]["operations"]}
    for op in ops.values():
        assert bool(op.get("offsite")) == (op["key"] in WORKSHOP[key]), op["key"]
        assert not (op.get("offsite") and "montieren" in op["label_de"]), op["label_de"]


def test_kitchen_fronts_painted_in_the_workshop():
    site = est("maler.kuechenfronten", "DE", kf_verfahren="spritzen")
    shop = est("maler.kuechenfronten", "DE", kf_verfahren="werkstatt")
    off = [ln for ln in shop["lines"] if tax_rules.is_offsite("maler.kuechenfronten", ln["rate_key"])]
    assert len(off) == 3 and not [ln for ln in site["lines"] if tax_rules.is_offsite("maler.kuechenfronten", ln["rate_key"])]
    # The same work at the same price, in both places.
    for extra in ({}, {"kf_seiten": "beide"}, {"kf_rahmen": True}):
        a = est("maler.kuechenfronten", "DE", kf_verfahren="spritzen", **extra)
        b = est("maler.kuechenfronten", "DE", kf_verfahren="werkstatt", **extra)
        pick = {"Reinigen und anschleifen", "Haftgrund auftragen", "Zweimal lackieren, gespritzt"}
        got = [sorted((ln["description"], ln["unit_price"]) for ln in r["lines"]
                      if ln["description"] in pick) for r in (a, b)]
        assert got[0] == got[1] and len(got[0]) == 3, extra


def test_an_answer_about_the_piece_moves_the_workshop_hours():
    def made(**a):
        return sum(ln["qty"] * ln["unit_price"] for ln in est("metallbau.tor", **a)["lines"]
                   if ln["rate_key"] == "metallbau.tor.fertigung" and ln["kind"] == "labor")
    assert made(to_art="gehtuer") < made(to_art="einfluegelig") < made() < made(to_art="schiebetor")


# ── single jobs ──────────────────────────────────────────────────────────
def test_the_retest_fee_is_a_line_of_its_own():
    r = est("kfz.hu_au", "DE", hu_nachpruefung=True)
    keys = [ln["rate_key"] for ln in r["lines"]]
    assert len(keys) == len(set(keys))
    assert any("Gebühr der Prüfstelle für die Nachprüfung" == ln["description"] for ln in r["lines"])


def test_the_sweeps_yearly_minimum_is_no_call_out_fee():
    for key, job in JOBS.items():
        if job["trade"] != "rauchfangkehrer" or not E.priced_in(job, "AT"):
            continue
        r = est(key)
        has = any(ln.get("line_role") == E.ROLE_MIN_CALLOUT for ln in r["lines"])
        assert r["min_callout_net"] is None or key == "rauchfangkehrer.kehrung_tarif", key
        assert not has or key == "rauchfangkehrer.kehrung_tarif", key
    assert est("rauchfangkehrer.kehrung_tarif")["min_callout_net"] == 66.48
    assert not E.priced_in(JOBS["rauchfangkehrer.ofen_reinigen"], "AT")
    assert E.priced_in(JOBS["heizung.ofen_reinigen"], "AT")


def test_every_visible_job_can_be_opened_somewhere():
    for key, job in JOBS.items():
        assert job.get("hidden") or E.priced_in(job, "AT") or E.priced_in(job, "DE"), key


@pytest.mark.parametrize("key", [
    "dach.rinne_reinigen", "dach.reparatur", "dach.wartung", "dach.reinigung", "dach.schneefang",
    "dach.begruenung", "dach.gaube", "ueberdachung.terrassendach", "ueberdachung.carport",
    "solar.speicher_nachruesten", "solar.pv_reinigung"])
def test_a_roofer_in_austria_has_the_daily_jobs(key):
    r = est(key)
    assert E.priced_in(JOBS[key], "AT") and r["lines_net"] > 0
    assert r["market_band"] is None and r["job"]["confidence"] == "low"


def test_no_range_means_low_confidence():
    for key, job in JOBS.items():
        for c in ("AT", "DE"):
            if not job["market_band_" + c.lower()]:
                assert job["confidence_by_country"][c] == "low", (key, c)


def test_no_source_admits_it_was_not_opened():
    for key, job in JOBS.items():
        for s in job["sources"]:
            assert "nicht geprüft" not in s["figure"], key
            assert "profirechner" not in s["url"], key
    assert not JOBS["sanitaer.dichtheitspruefung"]["market_band_at"]


def test_every_help_text_is_translated():
    for key, job in JOBS.items():
        for q in job["guided_form"]:
            de = catalogue_ui.decorate_question(q, "de").get("help")
            for lang in ("en", "tr", "es"):
                assert not de or catalogue_ui.decorate_question(q, lang).get("help") != de, (key, de, lang)


def test_the_package_route_hands_over_rates_speed_and_vat(monkeypatch):
    from routes import estimate_routes as R
    seen = {}

    async def value(v):
        return v
    monkeypatch.setattr(R, "require_pro_id", lambda u: value("p"))
    monkeypatch.setattr(R.trades, "require_job", lambda *a: value(None))
    monkeypatch.setattr(R, "_country_for", lambda p: value("DE"))
    monkeypatch.setattr(R.estimates_repo, "calibrations", lambda p: value([]))
    monkeypatch.setattr(R, "_own_vat", lambda p: value({"rate": 0.0, "treatment": "kleinunternehmer"}))
    monkeypatch.setattr(R, "_rates_for", lambda p: value({"x.y": {"unit_price": 1}}))
    monkeypatch.setattr(R, "_region_for", lambda *a: value("DE-BY"))
    monkeypatch.setattr(R.estimate_package, "estimate_package", lambda key, *a, **kw: seen.update(kw) or {})
    asyncio.run(R.price_package(R.PackageIn(key="bad_teilsanierung"), user={}))
    assert seen["vat"]["rate"] == 0.0 and seen["rates"] and seen["region"] == "DE-BY"
    assert callable(seen["calibration_for"])


# ── the calculator card and the search (walk in the browser) ─────────────
def test_the_card_draws_a_field_for_a_number_question():
    """275 lengths and counts were drawn as a select without options."""
    src = (Path(__file__).resolve().parents[2]
           / "frontend/src/pages/pro/EstimateCards.jsx").read_text(encoding="utf-8")
    at = src.index(": q.type === 'number' ? (")
    assert "<NumberField" in src[at:at + 400]
    base = est("garten.platten_verlegen", "AT")["lines_net"]
    assert est("garten.platten_verlegen", "AT", pv_rand=12.5)["lines_net"] > base
    assert est("garten.platten_verlegen", "AT", pv_rand=None)["lines_net"] == base


def test_a_search_keeps_its_order():
    src = (Path(__file__).resolve().parents[1]
           / "routes/estimate_routes.py").read_text(encoding="utf-8")
    assert "if not q:\n        rows.sort(" in src
