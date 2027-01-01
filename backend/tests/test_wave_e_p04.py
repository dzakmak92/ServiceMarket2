"""Wave E P04: links between jobs, recurrence from an installation, packages,
subsidies, § 35a class per job, the customer questions of every lead form,
the VortexUnit export and search ranking.

No database: pytest or `python -m pytest tests/test_wave_e_p04.py`.
"""
import sys
from datetime import date, datetime, timezone
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools" / "catalogue"))

import pytest  # noqa: E402

from services import (catalogue_export as X, catalogue_ui as U, estimate_links as L,  # noqa: E402
                      estimate_package as P, estimator as E, recurring_offer, tax_rules)

CAT = E.catalogue()
JOBS = {j["key"]: j for j in CAT["jobs"]}
TODAY = date(2026, 12, 24)


def _wp_gross(country="DE"):
    return L.gross_of(E.estimate("heizung.waermepumpe", {}, country=country))


def _kfw(on=TODAY, applicant=None, cost=None):
    rows = E.subsidy("heizung.waermepumpe", cost if cost is not None else _wp_gross(),
                     country="DE", application_date=on, applicant=applicant)
    return next(r for r in rows if r["key"] == "kfw_458")


# ── heizung-06: subsidies ──────────────────────────────────────────────

def test_kfw_458_default_answers_range_and_validity():
    # KfW 458 page (opened 24.12.2026): 30 % up to 80 % of at most 28,000 EUR.
    assert _wp_gross() > 28000
    k = _kfw()
    assert k["range_eur"] == [8400.0, 22400.0]
    assert k["cap_eur"] == 28000 and k["kgb_pct"] == 16
    assert k["valid_until"] == "2027-01-31"
    assert k["valid_text_de"] == "gültig für Antrag bis 31.01.2027"
    assert k["apply_before_start"] is True


def test_kfw_458_steps_down_by_application_date_not_today():
    feb = _kfw(on=date(2027, 2, 1))
    assert feb["kgb_pct"] == 12 and feb["cap_eur"] == 27250
    assert feb["range_eur"] == [round(27250 * 0.30, 2), round(27250 * 0.80, 2)]
    assert feb["valid_until"] == "2027-07-31"
    aug = _kfw(on=date(2027, 8, 1))
    assert aug["kgb_pct"] == 8 and aug["cap_eur"] == 26500
    # No Klimageschwindigkeitsbonus for applications from 01.08.2028.
    assert _kfw(on=date(2028, 8, 1))["kgb_pct"] == 0


def test_kfw_458_applicant_facts_narrow_the_range():
    # Landlord: Grundförderung only.
    assert _kfw(applicant={"selbstnutzer": False})["range_eur"] == [8400.0, 8400.0]
    # Owner-occupier, zVE 25,000, swaps a working gas heater: 30+16+40 capped at 80 %.
    low = _kfw(applicant={"selbstnutzer": True, "zve": 25000, "tauscht_fossil": True})
    assert low["pct_range"] == [80, 80] and low["range_eur"] == [22400.0, 22400.0]
    # zVE 35,000 without a child: 30+16+30 = 76, capped at 70 %.
    mid = _kfw(applicant={"selbstnutzer": True, "zve": 35000, "tauscht_fossil": True})
    assert mid["pct_range"] == [70, 70]
    # The same 35,000 with a child is under the raised 40,000 limit: 80 %.
    kid = _kfw(applicant={"selbstnutzer": True, "zve": 35000, "kind": True,
                          "tauscht_fossil": True})
    assert kid["pct_range"] == [80, 80]
    # zVE 45,000, no fossil swap: 30 + 10.
    assert _kfw(applicant={"selbstnutzer": True, "zve": 45000})["pct_range"] == [40, 40]


def test_kfw_458_multi_family_caps():
    k = _kfw(applicant={"wohneinheiten": 8}, cost=200000)
    assert k["cap_eur"] == 28000 + 5 * 15000 + 2 * 8000
    # Boni only on the owner's own unit (the first 28,000).
    assert k["range_eur"][1] == round(0.30 * k["cap_eur"] + 0.50 * 28000, 2)


def test_austrian_kesseltausch_is_applied_for_before_the_work():
    rows = E.subsidy("heizung.waermepumpe", _wp_gross("AT"), country="AT",
                     application_date=TODAY)
    assert [r["key"] for r in rows] == ["at_kesseltausch"]
    r = rows[0]
    # Heizung audit: the 2027 round is applied for before the start (WKO,
    # 28.10.2026); its maximum amounts are words, no range is calculated.
    assert r["range_eur"] is None and r["apply_before_start"] is True
    assert not r["register_first"] and r["opens_on"] == "2027-01-04"
    assert "opens_on" not in E.subsidy("heizung.waermepumpe", 30000, country="AT",
                                       application_date=date(2027, 1, 4))[0]


def test_beg_huelle_and_35c_on_windows():
    rows = {r["key"]: r for r in E.subsidy("fenster.tausch", 10000, country="DE",
                                           application_date=TODAY)}
    assert rows["beg_em_huelle"]["range_eur"] == [1500.0, 1500.0]
    # iSFP bonus only on the amount above 30,000 for one unit.
    big = E.subsidy("fenster.tausch", 50000, country="DE", application_date=TODAY)
    beg = next(r for r in big if r["key"] == "beg_em_huelle")
    assert beg["range_eur"] == [4500.0, round(0.15 * 50000 + 0.05 * 20000, 2)]
    assert E.subsidy("fenster.tausch", 200, country="DE")[0]["range_eur"] == [0.0, 0.0]
    c35 = rows["estg_35c"]
    assert c35["range_eur"] == [2000.0, 2000.0] and c35["per_year_eur"] == [700.0, 700.0, 600.0]
    assert set(c35["alternative_to"]) == {"kfw_458", "beg_em_huelle"}


def test_subsidy_never_changes_the_price():
    r = E.estimate("heizung.waermepumpe", {}, country="DE")
    out = L.decorate(dict(r), application_date=TODAY)
    assert out["lines_net"] == r["lines_net"] and out["total_net"] == r["total_net"]
    assert out["lines"] == r["lines"]
    assert {s["key"] for s in out["subsidies"]} == {"kfw_458", "estg_35c"}


def test_every_subsidy_names_jobs_that_exist_and_a_source():
    for key, sub in CAT["subsidies"].items():
        assert sub["source"]["url"].startswith("https://"), key
        assert set(sub["jobs"]) <= set(JOBS), key


# ── buyer_vu-04: § 35a per class ───────────────────────────────────────

def _lines(job_key, labour_net):
    return [{"job_key": job_key, "kind": "labor", "net_amount": labour_net, "vat_rate": 19},
            {"job_key": job_key, "kind": "material", "net_amount": 500, "vat_rate": 19}]


def test_35a_class_follows_bmf_anlage_1_per_job():
    assert JOBS["garten.rasenmaehen"]["tax_35a_class"] == "haushaltsnah"
    assert JOBS["garten.winterdienst"]["tax_35a_class"] == "haushaltsnah"
    assert JOBS["reinigung.fenster"]["tax_35a_class"] == "haushaltsnah"
    # New garden work is a Handwerkerleistung (Gartengestaltung, Pflasterarbeiten).
    for key in ("garten.pflaster", "garten.rasen_neu", "garten.zaun", "garten.terrasse_holz"):
        assert L.tax_class(JOBS[key]) == "handwerker", key
    assert JOBS["kfz.service_klein"]["tax_35a_class"] == "none"


def test_quote_credit_caps_per_class():
    garden = tax_rules.quote_credit_35a(_lines("garten.rasenmaehen", 20000))
    assert garden["cap"] == D("4000") and garden["credit"] == D("4000")
    assert garden["labour_gross"] == D("23800.00")   # material never counts
    craft = tax_rules.quote_credit_35a(_lines("maler.innenanstrich", 20000))
    assert craft["cap"] == D("1200") and craft["credit"] == D("1200")
    both = tax_rules.quote_credit_35a(_lines("garten.rasenmaehen", 1000)
                                      + _lines("maler.innenanstrich", 1000))
    assert both["credit"] == D("476.00") and both["cap"] == D("5200")
    line = tax_rules.line_35a(both)
    assert "haushaltsnahe Dienstleistungen" in line and "4.000,00 €" in line
    assert "Handwerkerleistungen" in line and "1.200,00 €" in line
    one = tax_rules.line_35a(garden)
    assert "höchstens 4.000,00 € im Jahr für haushaltsnahe Dienstleistungen" in one
    assert tax_rules.quote_credit_35a(_lines("kfz.service_klein", 1000))["credit"] == 0
    # A line without a job keeps the lower cap.
    loose = tax_rules.quote_credit_35a([{"kind": "labor", "net_amount": 20000, "vat_rate": 19}])
    assert loose["cap"] == D("1200")


# ── market_at-11: cross-sell and note targets ──────────────────────────

def test_note_targets_are_offered_jobs_and_missing_ones_stay_untargeted():
    for key, note in CAT["notes"].items():
        t = note.get("target_job_key")
        if t:
            assert t in JOBS and not JOBS[t].get("hidden"), (key, t)
    # Wave E P09a: the Öltank job exists now, and the note points at it.
    assert "oeltank_nicht_enthalten" in CAT["notes"]
    assert CAT["notes"]["oeltank_nicht_enthalten"]["target_job_key"] == "heizung.oeltank_entsorgen"


def test_a_note_pointing_at_no_job_fails_the_build():
    import links_gold
    jobs = [type("J", (), {"key": "a.b", "hidden": False})()]
    notes = {"x": {"de": "y"}}
    saved = dict(links_gold.NOTE_TARGETS)
    try:
        links_gold.NOTE_TARGETS.clear()
        links_gold.NOTE_TARGETS["x"] = "does.not_exist"
        with pytest.raises(AssertionError, match="not an offered job"):
            links_gold.apply_notes(notes, jobs)
    finally:
        links_gold.NOTE_TARGETS.clear()
        links_gold.NOTE_TARGETS.update(saved)


def test_cross_sell_returned_with_the_estimate():
    r = E.estimate("fenster.tausch", {}, country="AT")
    out = L.decorate(dict(r), lang="en")
    keys = [c["job_key"] for c in out["cross_sell"]]
    assert keys == ["fenster.rolladen", "fenster.insektenschutz"]
    assert all(c["reason"] != c["reason_de"] for c in out["cross_sell"])
    for j in CAT["jobs"]:
        for c in j.get("cross_sell") or []:
            assert c["job_key"] in JOBS and c["job_key"] != j["key"]


def test_therme_wartung_stays_a_valid_key():
    assert "sanitaer.therme_wartung" in JOBS
    assert JOBS["sanitaer.therme_wartung"]["recurrence"]["cadence"] == "yearly"
    assert JOBS["sanitaer.therme_tausch"]["recurrence"]["service_job"] == "sanitaer.therme_wartung"


# ── bundles_upsell-04 / -07 / -12: recurrence ──────────────────────────

QUOTE = {"customer_id": "c-1", "net_total": D("6000.00"),
         "decided_at": datetime(2026, 12, 20, 10, tzinfo=timezone.utc)}


@pytest.mark.parametrize("country", ["AT", "DE"])
def test_an_installation_offers_its_service_contract(country):
    s = recurring_offer.suggest(QUOTE, [{"job_key": "sanitaer.therme_tausch", "answers": {}}],
                                today=TODAY, country=country)
    assert len(s) == 1
    s = s[0]
    visit = E.estimate("sanitaer.therme_wartung", {}, country=country)["lines_net"]
    assert s["job_key"] == "sanitaer.therme_wartung"
    assert s["installed_job_key"] == "sanitaer.therme_tausch"
    assert s["price_single"] == round(visit, 2)
    assert s["price_contract"] == round(visit * 0.85, 2) == s["price_per_visit"]
    assert s["starts_on"] == "2027-12-20" and s["cadence"] == "yearly"


def test_klima_contract_is_ten_percent_below():
    s = recurring_offer.suggest(QUOTE, [{"job_key": "klima.split_montage", "answers": {}}],
                                today=TODAY, country="AT")[0]
    assert s["job_key"] == "klima.wartung"
    assert s["price_contract"] == round(s["price_single"] * 0.9, 2)


def test_interval_comes_from_the_answer():
    rec = JOBS["elektrik.geraetepruefung"]["recurrence"]
    assert recurring_offer.schedule_for(rec, {"geraeteart": "baustelle"}) == ("every_n_months", 3)
    assert recurring_offer.schedule_for(rec, {"geraeteart": "buero"}) == ("every_n_months", 6)
    befund = JOBS["elektrik.e_befund"]["recurrence"]
    assert recurring_offer.schedule_for(befund, {"objekt": "gewerbe"}) == ("every_n_months", 48)
    assert recurring_offer.schedule_for(befund, {"objekt": "wohnung"}) == (None, None)


def test_befund_interval_note_no_longer_says_ten_years_in_germany():
    n = CAT["notes"]["befund_intervall"]
    assert "10 Jahre" not in E.note_text(n, "DE") and "DGUV" in E.note_text(n, "DE")


# ── bundles_upsell-03: packages ────────────────────────────────────────

@pytest.mark.parametrize("country", ["AT", "DE"])
@pytest.mark.parametrize("key", ["mieterwechsel", "bad_teilsanierung", "wohnung_sanieren"])
def test_a_package_is_its_positions_merged(key, country):
    r = P.estimate_package(key, {}, country=country)
    assert r["positions"] and r["total_net"] > 0
    raw = sum(p["lines_net"] for p in r["positions"])
    # The merge only ever takes off (setup per trade, one container) or
    # tops up to one Mindesteinsatz per trade.
    assert r["total_net"] <= raw + 0.05 or r["merge"]["min_callout"]   # cent rounding
    assert all(not p["optional"] for p in r["positions"])
    assert r["total_gross"] == round(r["total_net"] * (1 + r["vat_rate"] / 100), 2)


@pytest.mark.parametrize("country", ["AT", "DE"])
def test_wohnung_sanieren_held_against_the_sourced_kernsanierung_figure(country):
    # infina.at AT 1,000-2,000 EUR/m², clean-invoice DE 1,500-2,500 EUR/m²,
    # both for a wider scope (Fassade, Dach, Fenster, Heizung): the interior
    # package must stay below the reference's lower end, and well above
    # nothing (a flat's interior is a real share of a Kernsanierung).
    r = P.estimate_package("wohnung_sanieren", {}, country=country)
    lo, hi = r["reference"]["per_m2"]
    assert r["reference"]["source"]["url"].startswith("https://")
    assert 0.25 * lo <= r["per_m2_gross"] <= lo, r["per_m2_gross"]


def test_optional_position_only_when_picked():
    a = P.estimate_package("mieterwechsel", {"wohnflaeche": 60}, country="AT")
    b = P.estimate_package("mieterwechsel", {"wohnflaeche": 60}, country="AT",
                           include_optional=["boden.parkett_schleifen"])
    assert [p["job_key"] for p in a["optional_positions"]] == ["boden.parkett_schleifen"]
    assert b["total_net"] > a["total_net"] and not b["optional_positions"]
    with pytest.raises(LookupError):
        P.estimate_package("gibt_es_nicht")


def test_mieterwechsel_uses_silikonfugen():
    jobs = [p["job_key"] for p in CAT["bundles"]["mieterwechsel"]["positions"]]
    assert "fliesen.silikonfugen" in jobs


# ── bundles_upsell-08: version axis ────────────────────────────────────

@pytest.mark.parametrize("key", ["fenster.tausch", "dach.rinne", "maler.wdvs"])
def test_versions_are_real_answers_rising_in_price(key):
    ax = JOBS[key]["version_axis"]
    prices = [E.estimate(key, {ax["question"]: v["value"]}, country="AT")["lines_net"]
              for v in ax["versions"]]
    assert prices == sorted(prices) and len(set(prices)) == 3
    assert [v["name_de"] for v in ax["versions"]] == ["Gut", "Besser", "Best"]


# ── buyer_vu-05: customer questions ────────────────────────────────────

def test_lead_form_opens_with_the_customer_questions():
    f = U.lead_form(JOBS["sanitaer.armatur"], "en", "AT")
    first = f["buyer_questions"][:2]
    assert [q["key"] for q in first] == ["auftraggeber", "baujahr_gebaeude"]
    assert first[0]["maps_to"] == "customer.type"
    assert {o["customer_type"] for o in first[0]["options"]} == {"private", "business"}
    assert all(q["label"] != q["label_de"] for q in first)
    # A job that asks the year itself is not asked twice.
    bad = U.lead_form(JOBS["sanitaer.bad_komplett"], "de", "AT")["buyer_questions"]
    assert [q["key"] for q in bad].count("baujahr") == 1
    assert "baujahr_gebaeude" not in [q["key"] for q in bad]


def test_customer_answers_become_customer_type():
    assert U.customer_from_answers({"auftraggeber": "hausverwaltung", "baujahr_gebaeude": "1968"}) \
        == {"auftraggeber": "hausverwaltung", "type": "business", "selbstnutzer": False,
            "baujahr": 1968}
    assert U.customer_from_answers({"auftraggeber": "eigentuemer_selbst"})["selbstnutzer"] is True
    assert U.customer_from_answers({"auftraggeber": "x", "baujahr_gebaeude": "abc"}) == {}


# ── buyer_vu-07 / -15: VortexUnit export ───────────────────────────────

def test_export_carries_lead_form_total_labour_scope_and_subsidy():
    d = X.gross_bands(application_date=TODAY)
    by = {j["key"]: j for j in d["jobs"]}
    de = by["heizung.waermepumpe"]["countries"]["DE"]
    t = de["typical"]
    assert t["total_gross"] == round(_wp_gross(), 2)
    assert 0 < t["labour_share"] < 1
    assert any(s["key"] == "kfw_458" and s["range_eur"] == [8400.0, 22400.0]
               for s in t["subsidies"])
    assert by["heizung.waermepumpe"]["recurrence"] is None or isinstance(
        by["heizung.waermepumpe"]["recurrence"], dict)
    assert by["sanitaer.therme_wartung"]["recurrence"]["cadence"] == "yearly"
    at = by["maler.wohnung_komplett"]["countries"]["AT"]
    assert at["region_factors"]["AT-9"] == 1.12
    assert at["typical"]["lead_form"]["buyer_questions"][0]["key"] == "auftraggeber"
    scope = at["typical"]["excludes"] + at["typical"]["includes"]
    assert scope and all(x["text_de"] and x["kind"] in {"inkl", "exkl", "vorbereitung", "risiko"}
                         for x in scope)
    assert "bauseits" not in " ".join(x["text_de"] for x in scope)


def test_buyer_words_avoid_pro_jargon():
    for key, n in CAT["notes"].items():
        if n.get("buyer_de"):
            assert "bauseits" not in n["buyer_de"], key
            assert n["buyer_kind"] in {"inkl", "exkl", "vorbereitung", "risiko"}, key


# ── innenausbau-11 / dach_fassade-19: search ───────────────────────────

def _ranked(q):
    hits = [(r, i, j["key"]) for i, j in enumerate(E.jobs())
            if (r := U.search_rank(q, j)) is not None]
    return [k for _r, _i, k in sorted(hits)]


def test_wand_entfernen_finds_the_wall_job_first():
    assert _ranked("Wand entfernen")[0] == "abriss.nichttragende_wand"
    assert _ranked("Wand durchbrechen")[0] == "maurer.durchbruch"


@pytest.mark.parametrize("query,job", [
    ("Photovoltaik", "solar.pv_dach"), ("Rauchfangkehrer", "dach.kaminkehren"),
    ("Schornsteinfeger", "dach.kaminkehren"), ("Vollwärmeschutz", "maler.wdvs"),
    ("Sichtschutzzaun", "garten.sichtschutz"), ("Umzugsfirma", "umzug.wohnung"),
])
def test_words_that_found_nothing_now_find_the_job(query, job):
    assert job in [j["key"] for j in E.jobs(include_hidden=True)
                   if U.search_match(query, U.search_words(j))]


def test_single_word_ranking_unchanged():
    # A one-word query: label start first, the phrase rule does not apply.
    j = {"key": "x.y", "label_de": "Armatur tauschen", "aliases_de_at": ["Boiler tropft"]}
    assert U.search_rank("boiler", j) == 3
    assert U.search_rank("boiler tropft", j) == 1
    assert U.search_rank("armatur", j) == 0


def test_harness_word_rule_fails_only_new_offenders():
    import harness
    import words
    from services.estimator import OFFERED_TRADES

    class J:
        def __init__(self, key, trade=OFFERED_TRADES[0], hidden=False):
            self.key, self.trade, self.hidden = key, trade, hidden

    listed = sorted(harness.WORDS_ALLOW_NO_DE_ALIAS)[0]
    assert harness.job_words([J(listed)]) == [] or all(
        "buyer questions" in p for p in harness.job_words([J(listed)]))
    new = harness.job_words([J("maler.brand_neu")])
    assert any("German customer word" in p for p in new)
    assert any("buyer questions" in p for p in new)
    assert harness.job_words([J("maler.brand_neu", hidden=True)]) == []
    assert words.aliases("abriss.nichttragende_wand")[1]
