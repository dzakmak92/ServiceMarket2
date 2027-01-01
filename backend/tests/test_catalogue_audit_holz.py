"""Fenster, Glaser, Tischler, Küche and Polster audit, 1 January 2027
(tools/catalogue/audit_holz.py and the corrected jobs of the four trades)."""
import asyncio
import json
import sys
import uuid
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "tools" / "catalogue"))

import audit_holz  # noqa: E402
from services import catalogue_i18n as I  # noqa: E402
from services import catalogue_ui as U  # noqa: E402
from services import estimator as E  # noqa: E402
from services import tax_rules  # noqa: E402

CAT = json.loads((BACKEND / "data" / "estimation_catalogue.json").read_text())
JOBS = {j["key"]: j for j in CAT["jobs"]}
NEW = [j.key for j in audit_holz.JOBS]
TRADES = ("fenster", "tischler", "kueche", "polster")
COUNTRIES = ("AT", "DE")


def est(key, country="DE", **answers):
    return E.estimate(key, answers, country=country)


def net(key, country="DE", **answers):
    return est(key, country, **answers)["lines_net_before_minimum"]


def texts(r):
    return " | ".join(ln["description"] for ln in r["lines"])


def notes(r):
    return [n["key"] for n in r["notes"]]


def question(key, name):
    return next((q for q in JOBS[key]["guided_form"] if q["key"] == name), None)


# ── New jobs ─────────────────────────────────────────────────────────────
def test_the_new_jobs_are_shipped():
    assert len(NEW) == len(set(NEW)) == 33
    assert set(NEW) <= set(JOBS)


@pytest.mark.parametrize("country", COUNTRIES)
@pytest.mark.parametrize("key", NEW)
def test_a_new_job_is_priced_in_both_countries(key, country):
    job = JOBS[key]
    assert E.priced_in(job, country), key
    assert net(key, country) > 0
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
    assert key in [k for _s, _t, keys in U.SECTIONS[job["trade"]] for k in keys]
    have = I.translated_keys()
    shown = [job["label_de"]] + [o["label_de"] for o in job["operations"]]
    for q in job["guided_form"]:
        shown.append(q["label_de"])
        shown += [label for _v, label in q.get("options") or []]
    shown += [q["label_de"] for q in job["buyer_questions"]] + job["photo_requests"]
    shown += [CAT["notes"][n]["de"] for n in job["note_keys"]]
    assert not [s for s in shown if s not in have]


@pytest.mark.parametrize("trade", TRADES)
def test_every_visible_job_of_the_trade_has_a_section(trade):
    placed = [k for _s, _t, keys in U.SECTIONS[trade] for k in keys]
    visible = {j["key"] for j in E.jobs(include_hidden=True)
               if j["trade"] == trade and not j.get("hidden")}
    assert visible <= set(placed) and len(placed) == len(set(placed))


def test_every_answer_of_the_four_trades_can_be_priced():
    for key, job in JOBS.items():
        if job["trade"] not in TRADES:
            continue
        for q in job["guided_form"]:
            values = ([v for v, _ in q["options"]] if q["type"] == "choice" else
                      [True, False] if q["type"] == "bool" else [0, 3])
            for v in values:
                for c in COUNTRIES:
                    assert net(key, c, **{q["key"]: v}) > 0, (key, q["key"], v)


# ── § 35a: work in the workshop is not done in the household ─────────────
def test_workshop_hours_earn_no_credit():
    lines = est("tischler.einbauschrank")["lines"]
    off = [ln for ln in lines if ln.get("offsite")]
    assert off and all(ln["kind"] == "labor" for ln in off)
    assert any(ln["kind"] == "labor" and not ln.get("offsite") for ln in lines)
    for ln in off:
        assert tax_rules.is_offsite("tischler.einbauschrank", ln["rate_key"])
    assert not tax_rules.is_offsite("fenster.tausch", "fenster.tausch.einbau")


def test_upholstery_in_the_workshop_has_no_35a_class():
    for key in ("polster.sofa", "polster.stuhl", "polster.sessel", "polster.auffrischen",
                "polster.kissen", "kueche.planung"):
        assert JOBS[key]["tax_35a_class"] == "none", key
    assert "tax_35a_class" not in JOBS["tischler.innentuer_richten"]   # Handwerkerleistung
    # The same work in the customer's home counts.
    assert JOBS["polster.sofa"]["tax_35a_by_answer"] == {"ps_ort": {"vor_ort": "handwerker"}}


def test_the_quote_and_the_invoice_leave_the_workshop_hours_out(monkeypatch):
    lines = [dict(ln, net_amount=100, vat_rate=19, job_key="tischler.einbauschrank")
             for ln in est("tischler.einbauschrank")["lines"] if ln["kind"] in ("labor", "travel")]
    for ln in lines:
        ln.pop("offsite", None)   # a saved quote line does not hold the flag
    at_home = [ln for ln in lines
               if not tax_rules.is_offsite("tischler.einbauschrank", ln["rate_key"])]
    assert 0 < len(at_home) < len(lines)
    assert tax_rules.quote_credit_35a(lines)["labour_gross"] == 119 * len(at_home)

    from repositories import invoices
    a, b = str(uuid.uuid4()), str(uuid.uuid4())
    shop = next(ln["rate_key"] for ln in lines if ln not in at_home)

    async def fetch(_sql, *_args):
        return [{"id": a, "job_key": "tischler.einbauschrank", "rate_key": shop},
                {"id": b, "job_key": "tischler.einbauschrank", "rate_key": at_home[0]["rate_key"]}]
    monkeypatch.setattr(invoices.pg, "fetch", fetch)
    rows = [{"source_quote_line_id": a}, {"source_quote_line_id": b}]
    asyncio.run(invoices._add_35a_class(rows))
    assert [r.get("tax_35a_class") for r in rows] == ["none", None]


# ── Corrected jobs ───────────────────────────────────────────────────────
@pytest.mark.parametrize("country", COUNTRIES)
def test_wardrobe_standard_moves_the_whole_price(country):
    # clean-invoice: 700-1,000 / 1,200-2,000 / 2,000-3,500 per metre
    base = net("tischler.einbauschrank", country)
    assert 0.50 < net("tischler.einbauschrank", country, te_ausfuehrung="basic") / base < 0.65
    assert 1.55 < net("tischler.einbauschrank", country, te_ausfuehrung="premium") / base < 1.80
    for q in ("te_schiebe", "te_laden", "te_led"):
        assert net("tischler.einbauschrank", country, **{q: 2}) > base


@pytest.mark.parametrize("country", COUNTRIES)
def test_interior_door_without_an_old_one_is_cheaper(country):
    assert net("tischler.innentuer", country, ti_alttuer=False) < net("tischler.innentuer", country)
    assert "Alte Tür" not in texts(est("tischler.innentuer", country, ti_alttuer=False))


def test_emergency_pane_is_made_safe_first_and_fitted_on_a_weekday():
    night = est("glaser.scheibe", "AT", emergency=True)
    assert "Notverglasung" in texts(night) and "Zweite Anfahrt" in texts(night)
    assert "scheibe_werktag" in notes(night)
    assert "Notverglasung" not in texts(est("glaser.scheibe", "AT"))


@pytest.mark.parametrize("country", COUNTRIES)
def test_shutter_for_a_door_costs_30_to_50_percent_more(country):
    ratio = (net("fenster.rolladen", country, groesse="tuer")
             / net("fenster.rolladen", country))
    assert 1.30 <= ratio <= 1.50


def test_maintenance_counts_the_windows_that_need_parts():
    for q in ("fw_dichtung", "fw_beschlag"):
        assert question("fenster.wartung", q)["type"] == "number"
        one, two = net("fenster.wartung", **{q: 1}), net("fenster.wartung", **{q: 2})
        assert two > one > net("fenster.wartung")


def test_insulated_garage_door_and_resistance_class_are_asked():
    assert net("garagentor.tausch", gt_daemmung=True) > net("garagentor.tausch")
    assert "tor_breite_aufmass" in notes(est("garagentor.tausch", gt_breite="ueber_3m"))
    assert "tuer_rc_aufpreis" in notes(est("haustuer.tausch", ht_klasse="rc2"))


def test_old_door_is_disposed_of_once():
    for key in ("fenster.hebeschiebetuer", "fenster.sicherheitstuer"):
        rows = [ln for ln in est(key)["lines"] if "ntsorg" in ln["description"]]
        assert len(rows) == 1, (key, rows)


def test_outside_blinds_ask_for_the_ladder_and_doors_for_no_floor():
    for key in ("fenster.raffstore", "fenster.rolladen", "fenster.markise_bespannen"):
        assert (JOBS[key]["condition_axis"], JOBS[key]["access_axis"]) == ("umfeld", "hoehe"), key
    for key in ("haustuer.tausch", "garagentor.tausch", "garagentor.service"):
        assert JOBS[key]["access_axis"] == "none", key


@pytest.mark.parametrize("key,answer", [("fenster.rolladen", "ro_grund"),
                                        ("fenster.raffstore", "rs_grund"),
                                        ("fenster.markise", "befestigung")])
def test_insulated_wall_says_what_is_not_included(key, answer):
    assert "wdvs_konsolen" in notes(est(key, **{answer: "wdvs"}))
    assert "wdvs_konsolen" not in notes(est(key))


def test_grants_follow_the_sources():
    text = json.dumps(CAT["subsidies"], ensure_ascii=False)
    assert "fenster.raffstore" in text and "fenster.hebeschiebetuer" in text
    assert "foerderung_sonnenschutz_wien" in notes(est("fenster.raffstore", "AT"))
    assert "foerderung_sonnenschutz_wien" not in notes(est("fenster.raffstore", "DE"))
    # LGBl. für Wien 56/2025: no grant for security doors since 1.1.2026.
    assert "foerderung_sicherheitstuer" not in CAT["notes"]


@pytest.mark.parametrize("country", COUNTRIES)
def test_sofa_asks_for_cover_padding_and_place(country):
    base = net("polster.sofa", country)
    assert net("polster.sofa", country, ps_bezug="leder") > base
    assert net("polster.sofa", country, ps_fuellung=True) > base
    assert net("polster.sofa", country, ps_ort="vor_ort") < base
