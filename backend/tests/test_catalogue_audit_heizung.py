"""Heizung, Solar and Rauchfangkehrer audit (1 January 2027): the findings
fixed on the existing jobs and the thirty new ones
(tools/catalogue/audit_heizung.py). On the catalogue before the audit these
fail; the translation and section checks are rules that held before and have
to go on holding."""
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "catalogue"))

from services import catalogue_i18n as I18N  # noqa: E402
from services import catalogue_ui as UI  # noqa: E402
from services import estimate_links as LINKS  # noqa: E402
from services import estimator as E  # noqa: E402
from services import recurring_offer as R  # noqa: E402

NEW = {
    # job: countries whose band a page backs
    "rauchfangkehrer.kehrung_tarif": (), "rauchfangkehrer.abnahme": ("DE",),
    "rauchfangkehrer.abgasmessung": ("DE",), "rauchfangkehrer.ausschlagen": (),
    "rauchfangkehrer.kamera": (), "rauchfangkehrer.kessel_reinigen": (),
    "rauchfangkehrer.ofen_reinigen": (), "rauchfangkehrer.feuerstaettenschau": (),
    "rauchfangkehrer.stilllegen": (), "rauchfangkehrer.lueftung_reinigen": (),
    "rauchfangkehrer.stoerung": (),
    "heizung.edelstahlkamin": ("DE",), "heizung.fernwaerme": (),
    "heizung.kessel_tausch": ("DE",), "heizung.fbh_spuelen": ("DE",),
    "heizung.heizungswasser": (), "heizung.pumpe": ("DE",),
    "heizung.heizkoerper_umbau": ("DE",), "heizung.einzelraum": (),
    "heizung.solarthermie_wartung": ("DE",), "heizung.abgasmessung": (),
    "heizung.ofen_reinigen": (), "heizung.lueftung_reinigen": (),
    "heizung.gaspruefung": ("AT", "DE"),
    "solar.wechselrichter": ("DE",), "solar.pv_umbau": ("DE",), "solar.pv_stoerung": (),
    "solar.notstrom": (), "solar.pv_flachdach": ("AT", "DE"), "solar.anlagencheck": ("DE",),
}
ONE_COUNTRY = {"rauchfangkehrer.kehrung_tarif": "AT", "rauchfangkehrer.kessel_reinigen": "DE",
               "rauchfangkehrer.feuerstaettenschau": "DE", "solar.anlagencheck": "DE"}


def est(job, country="AT", **answers):
    answers.setdefault("qty", E.app_open_qty(E.get_job(job)))
    return E.estimate(job, answers, country=country)


def text(r):
    return " | ".join(ln["description"] for ln in r["lines"])


def notes(r):
    return {n["key"] for n in r["notes"]}


def net(r):
    return r["lines_net_before_minimum"]


def options(job, q):
    form = {x["key"]: x for x in E.get_job(job)["guided_form"]}
    return [v for v, _l in form[q]["options"]]


# ── existing jobs: what was wrong ───────────────────────────────────────
@pytest.mark.parametrize("c", ["AT", "DE"])
def test_a_bathroom_radiator_is_no_dearer_to_fit_than_a_flat_one(c):
    flat, bath = est("heizung.heizkoerper", c, hk_typ="typ22"), est("heizung.heizkoerper", c,
                                                                   hk_typ="bad")
    assert net(bath) < net(flat)


def test_old_screed_is_a_line_of_its_own():
    old = est("heizung.fussbodenheizung", fbh_untergrund="rueckbau")
    free = est("heizung.fussbodenheizung")
    assert "Alten Estrich abbrechen" in text(old) and "Estrich abbrechen" not in text(free)
    assert net(old) - net(free) > 3500          # 95 m² of screed and covering
    assert "fbh_trocken_last" in notes(est("heizung.fussbodenheizung", fbh_system="trocken"))
    assert "estrich_folgt" not in notes(est("heizung.fussbodenheizung", fbh_system="trocken"))


def test_a_small_bathroom_pays_for_its_manifold():
    small = net(est("heizung.fussbodenheizung", qty=10)) / 10
    assert small > 2 * net(est("heizung.fussbodenheizung", qty=95)) / 95


def test_a_water_heat_pump_has_its_well_in_germany():
    de, at = est("heizung.waermepumpe", "DE", wp_quelle="wasser"), est(
        "heizung.waermepumpe", "AT", wp_quelle="wasser")
    assert "Brunnenausbau" in text(de) and "wp_wasser_richtwert" in notes(de)
    assert 46000 <= net(de) <= 58200            # BKI Q3/2026: 53,300 and 58,200
    assert "Brunnenausbau" not in text(at)      # no Austrian page
    assert "wp_genehmigung" in notes(at)


def test_a_borehole_answer_counts_only_for_a_borehole():
    air = net(est("heizung.waermepumpe"))
    assert net(est("heizung.waermepumpe", wp_bohrtiefe=300)) == air
    assert net(est("heizung.waermepumpe", wp_kollektor=900)) == air
    form = {q["key"]: q for q in E.get_job("heizung.waermepumpe")["guided_form"]}
    assert all(form[k]["ignored_if"] for k in ("wp_bohrtiefe", "wp_kollektor"))   # hidden
    assert net(est("heizung.waermepumpe", wp_quelle="sole_bohrung", wp_bohrtiefe=300)) > air


@pytest.mark.parametrize("c", ["AT", "DE"])
def test_the_stove_prices_what_the_answer_says(c):
    plain = est("heizung.kaminofen", c)
    assert "Kamin anbohren" not in text(plain)
    assert "Kamin anbohren" in text(est("heizung.kaminofen", c, ko_anschluss="neu"))
    assert "Längeres Rauchrohr" in text(est("heizung.kaminofen", c, ko_rohr="lang"))
    assert "Verbrennungsluft" in text(est("heizung.kaminofen", c, ko_zuluft=True))
    bare = net(est("heizung.kaminofen", c, ko_boden="fest", ko_aufstellort="vorort"))
    assert bare < 620                           # was over 850


def test_the_sweep_asks_what_he_sweeps():
    for v in ("oel", "ofen", "holzkessel"):
        assert net(est("dach.kaminkehren", "DE", ke_feuerstaette=v)) > net(
            est("dach.kaminkehren", "DE"))
    # meister-job.de: wood and pellets 150-250 EUR a year.
    assert 126 <= net(est("dach.kaminkehren", "DE", ke_feuerstaette="holzkessel")) <= 250
    assert not E.get_job("dach.kaminkehren")["market_band_at"]


def test_the_heating_service_covers_gas():
    gas = est("heizung.wartung", "DE", hw_typ="gas")
    assert "Gasbrenner" in text(gas) and 67 <= net(gas) <= 220    # co2online 80-220
    assert "Heizungswasser" in text(est("heizung.wartung", hw_wasser=True))


def test_the_oil_tank_asks_size_and_litres():
    sizes = [net(est("heizung.oeltank_entsorgen", "DE", ot_groesse=v))
             for v in options("heizung.oeltank_entsorgen", "ot_groesse")]
    assert sizes == sorted(sizes) and len(set(sizes)) == 3
    rest = [net(est("heizung.oeltank_entsorgen", "DE", ot_rest=v))
            for v in options("heizung.oeltank_entsorgen", "ot_rest")]
    assert rest == sorted(rest) and len(set(rest)) == 5
    # AwSV is German law.
    assert "oeltank_fachbetrieb_de" in notes(est("heizung.oeltank_entsorgen", "DE",
                                                 ot_typ="erdtank"))
    assert "oeltank_fachbetrieb_de" not in notes(est("heizung.oeltank_entsorgen", "AT",
                                                     ot_typ="erdtank"))


def test_the_pellet_boiler_asks_for_hot_water():
    with_tank, without = (est("heizung.pelletheizung", "DE", pe_warmwasser=v)
                          for v in ("neu", "bestand"))
    assert net(with_tank) - net(without) > 1500
    assert "warmwasser_nicht_enthalten" in notes(without) - notes(with_tank)


def test_the_chimney_repair_prices_head_and_soot():
    base = est("heizung.kamin_sanieren", "DE")
    assert net(est("heizung.kamin_sanieren", "DE", ks_kopf="sanieren")) - net(base) >= 500
    assert net(est("heizung.kamin_sanieren", "DE", ks_versottet=True)) - net(base) >= 590


@pytest.mark.parametrize("c,total", [("AT", 4550), ("DE", 4550)])
def test_the_pv_fixed_costs_are_named_and_cost_the_same(c, total):
    lines = {ln["description"]: ln["qty"] * ln["unit_price"] for ln in
             est("solar.pv_dach", c, qty=10)["lines"]}
    fixed = sum(v for k, v in lines.items() if k.startswith(("AC-", "Planung")))
    assert fixed == pytest.approx(total, abs=1)
    assert not any("Fixkosten" in k for k in lines)


def test_the_meter_cabinet_and_backup_power_are_lines():
    assert "Zählerschrank erneuern" in text(est("solar.pv_dach", pv_zaehler=True))
    assert "Umschaltbox" in text(est("solar.pv_dach", pv_notstrom=True))


def test_pv_cleaning_asks_how_to_reach_the_modules():
    pole, roof = (net(est("solar.pv_reinigung", "DE", pr_zugang=v)) for v in ("stange", "dach"))
    assert pole < roof
    assert "pv_reinigung_buehne" in notes(est("solar.pv_reinigung", "DE", pr_zugang="buehne"))


# ── the new jobs ────────────────────────────────────────────────────────
@pytest.mark.parametrize("key", sorted(NEW))
def test_a_new_job_is_complete(key):
    job = E.get_job(key)
    assert job, f"{key} missing"
    assert {c for c in ("AT", "DE") if job[f"market_band_{c.lower()}"]} == set(NEW[key])
    assert job["guided_form"] and 2 <= len(job["buyer_questions"]) <= 4
    assert 1 <= len(job["photo_requests"]) <= 3 and job["note_keys"]
    for c in ("AT", "DE"):
        if ONE_COUNTRY.get(key, c) == c:
            assert job[f"aliases_de_{c.lower()}"], (key, c)
    # Without a page the confidence is low: no range is made up.
    for c in ("AT", "DE"):
        if c not in NEW[key]:
            assert (job.get("confidence_by_country") or {}).get(c, job["confidence"]) == "low"
    for s in job["sources"]:
        assert s["url"].startswith("http") and s["figure"] and s["unit"] and s["as_of"]
        assert s["vat"] in {"net", "gross", "unknown"} and s["country"] in {"AT", "DE", "AT+DE"}
    # The labour counts under § 35a EStG.
    assert LINKS.tax_class(job, {}) == "handwerker"


def test_the_new_jobs_are_on_the_pickers_they_belong_to():
    at, de = ({j["key"] for j in E.jobs(country=c)} for c in ("AT", "DE"))
    offered = {k for k in NEW if not k.startswith("rauchfangkehrer.")}
    assert offered - {"solar.anlagencheck"} <= at and offered <= de
    # The sweep's trade is not on offer yet.
    assert not {k for k in NEW if k.startswith("rauchfangkehrer.")} & (at | de)


@pytest.mark.parametrize("c", ["AT", "DE"])
@pytest.mark.parametrize("key", sorted(NEW))
def test_a_new_job_opens_inside_its_band(key, c):
    if c in NEW[key]:
        assert E.band_check(key, c)["ok"], E.band_check(key, c)
    for r in E.band_checks(key, c):
        assert r["ok"], r


@pytest.mark.parametrize("c", ["AT", "DE"])
@pytest.mark.parametrize("key", sorted(NEW))
def test_every_answer_of_a_new_job_does_something(key, c):
    """An answer moves the price or prints a note, unless its question is void
    or it is another name for the default."""
    same = {("heizung.gaspruefung", "gp_anlass"), ("rauchfangkehrer.abnahme", "ab_anlass"),
            ("rauchfangkehrer.abnahme", "ab_brennstoff"), ("solar.wechselrichter", "wr_grund"),
            ("solar.notstrom", "no_erdung"),
            ("solar.anlagencheck", "pc_anlass"), ("rauchfangkehrer.kamera", "ka_grund"),
            ("solar.pv_stoerung", "ps_zeichen"), ("rauchfangkehrer.kehrung_tarif", "kt_land")}
    base = est(key, c)
    for q in E.get_job(key)["guided_form"]:
        if q.get("ignored_if") or q["affects"] in ("condition", "access"):
            continue
        vals = ([v for v, _l in q["options"]] if q["type"] == "choice" else
                [True, False] if q["type"] == "bool" else [(q["default"] or 0) + 3])
        for v in (v for v in vals if v != q["default"]):
            r = E.estimate(key, {"qty": E.app_open_qty(E.get_job(key)), q["key"]: v}, country=c)
            if (key, q["key"]) not in same:
                assert (net(r), notes(r)) != (net(base), notes(base)), (key, q["key"], v)


def test_the_yearly_tariff_is_vienna_2026():
    key = "rauchfangkehrer.kehrung_tarif"
    # 39.96 + 13.41 + 10 m x 3.11 gross, 20 % USt.
    assert net(est(key)) == pytest.approx((39.96 + 13.41 + 31.10) / 1.2, abs=0.05)
    wide = est(key, kt_fang="gross_zentral", kt_meter=12, kt_einheiten=2)
    assert net(wide) == pytest.approx((39.96 + 2 * 13.41 + 12 * 5.60) / 1.2, abs=0.1)
    assert "kehrtarif_anderes_land" in notes(est(key, kt_land="anderes"))
    # A business's own hourly rate does not move an official tariff.
    dear = E.estimate(key, {"qty": 1}, country="AT", hourly=(95, 95))
    assert dear["lines_net_before_minimum"] == net(est(key))


def test_the_official_inspection_is_the_kueo_fee():
    key = "rauchfangkehrer.feuerstaettenschau"
    # 42watt: house with a gas boiler, 27.7 Arbeitswerte x 1.40 = 46.15 gross.
    assert net(est(key, "DE")) * 1.19 == pytest.approx(46.15, abs=0.05)
    assert "fss_hoheitlich" in notes(est(key, "DE"))


def test_the_camera_and_the_burning_out_are_the_vienna_tariff():
    assert net(est("rauchfangkehrer.kamera")) == pytest.approx((142.01 + 31.1) / 1.2, rel=0.01)
    assert net(est("rauchfangkehrer.ausschlagen")) == pytest.approx((314 + 30.6) / 1.2, rel=0.01)


@pytest.mark.parametrize("new,old", [
    ("heizung.gaspruefung", "sanitaer.gaspruefung"), ("solar.wechselrichter", "elektrik.wechselrichter"),
    ("solar.notstrom", "elektrik.notstrom"), ("solar.anlagencheck", "elektrik.pv_check")])
def test_a_twin_asks_and_prices_the_same_work(new, old):
    a, b = E.get_job(new), E.get_job(old)
    assert a["guided_form"] == b["guided_form"] and a["operations"] == b["operations"]
    if new.startswith("solar."):
        assert net(est(new, "DE")) == net(est(old, "DE"))


def test_a_larger_floor_costs_more_to_flush():
    a, b = (net(est("heizung.fbh_spuelen", "DE", qty=q)) for q in (60, 140))
    assert a < b and 4.2 <= b / 140 <= 10


def test_boiler_sizes_follow_bki():
    for v in options("heizung.kessel_tausch", "kc_kessel"):
        rows = E.band_checks("heizung.kessel_tausch", "DE")
        assert all(r["ok"] for r in rows), v
    assert "gas_gmodg_de" in notes(est("heizung.kessel_tausch", "DE"))
    assert "gas_gmodg_de" not in notes(est("heizung.kessel_tausch", "AT"))


# ── contracts, subsidies, words ─────────────────────────────────────────
def test_an_installation_starts_a_service_the_same_trade_sells():
    for key in ("heizung.kaminofen", "heizung.pelletheizung", "heizung.solarthermie",
                "heizung.kessel_tausch", "solar.pv_dach", "solar.pv_flachdach",
                "solar.speicher_nachruesten"):
        job = E.get_job(key)
        svc = E.get_job(job["recurrence"]["service_job"])
        assert svc["trade"] == job["trade"], key


def test_a_pellet_boiler_is_serviced_as_one():
    rec = E.get_job("heizung.pelletheizung")["recurrence"]
    assert rec["answers"] == {"hw_typ": "pellet"}
    pellet = R.service_price("heizung.wartung", "DE", None, rec["answers"])
    assert pellet > R.service_price("heizung.wartung", "DE")


@pytest.mark.parametrize("job", ["heizung.pelletheizung", "heizung.fernwaerme",
                                 "heizung.waermepumpe"])
def test_the_austrian_boiler_subsidy_is_applied_for_first(job):
    row = next(r for r in E.subsidy(job, 30000, country="AT", application_date=date(2027, 1, 5))
               if r["key"] == "at_kesseltausch")
    assert row["apply_before_start"] and not row["register_first"]


def test_all_four_languages():
    def words(job):
        yield job["label_de"]
        for q in job["guided_form"]:
            yield q["label_de"]
            yield from (o[1] for o in q["options"])
        for q in job["buyer_questions"]:
            yield q["label_de"]
            yield from (o[1] for o in q.get("options") or [])
        yield from (o["label_de"] for o in job["operations"])
        yield from job["photo_requests"]
        yield from (x["reason_de"] for x in job.get("cross_sell") or [])
        if job.get("setup_label_de"):
            yield job["setup_label_de"]
        for k in job["note_keys"]:
            yield E.catalogue()["notes"][k]["de"]
    have = I18N.translated_keys()
    missing = {(k, w) for k in NEW for w in words(E.get_job(k)) if w not in have}
    assert not missing


def test_every_job_of_the_three_trades_has_a_section():
    for trade in ("heizung", "solar", "rauchfangkehrer"):
        placed = [k for _k, _n, keys in UI.SECTIONS[trade] for k in keys]
        have = {j["key"] for j in E.catalogue()["jobs"]
                if j["trade"] == trade and not j.get("hidden")}
        assert set(placed) >= have and len(placed) == len(set(placed)), trade
        assert all(len(keys) <= 7 for _k, _n, keys in UI.SECTIONS[trade])


@pytest.mark.parametrize("query,job", [
    ("Fußbodenheizung spülen", "heizung.fbh_spuelen"), ("Heizungspumpe", "heizung.pumpe"),
    ("Edelstahlkamin", "heizung.edelstahlkamin"), ("Fernwärme", "heizung.fernwaerme"),
    ("PV Flachdach", "solar.pv_flachdach"), ("Photovoltaik Störung", "solar.pv_stoerung"),
    ("Kaminofen reinigen", "heizung.ofen_reinigen")])
def test_customer_words_find_the_job(query, job):
    trade = job.split(".")[0]
    hits = sorted((r, i, j["key"]) for i, j in enumerate(E.jobs())
                  if j["trade"] == trade and (r := UI.search_rank(query, j)) is not None)
    assert hits and hits[0][2] == job, hits[:3]


def test_a_return_valve_is_not_changed_on_a_filled_system():
    form = {q["key"]: q for q in E.get_job("heizung.thermostatventile")["guided_form"]}
    assert form["tv_verschraubung"]["ignored_if"] == {"tv_umfang": ["kopf"]}
    heads = est("heizung.thermostatventile", tv_umfang="kopf")
    assert net(est("heizung.thermostatventile", tv_umfang="kopf", tv_verschraubung=True)) == net(heads)


def test_balancing_names_one_method():
    for v in ("a", "b"):
        assert "(Verfahren A)" not in text(est("heizung.hydraulischer_abgleich", "DE", ha_verfahren=v))
