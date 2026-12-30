"""Wave D, upsell and recurring: E24 (cov-07/08), E25 (cov-09, gar-21),
E26 (eng-17, svc-18).

No database: pytest or `python tests/test_wave_d_recur.py`. The DB side
(migration 084, accept -> Wartungsvertrag) is tests/test_recurring_offer_db.py.
"""
import sys
from datetime import date, datetime, timezone
from decimal import Decimal as D
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

from repositories.recurring import month_step, visit_dates  # noqa: E402
from routes.estimate_routes import _picked_optional  # noqa: E402
from routes.recurring_routes import CADENCE, ContractIn  # noqa: E402
from services import estimate_merge, estimator as E, recurring_offer, tax_rules  # noqa: E402
from services.quote_pdf import render_quote_pdf  # noqa: E402

OPTIONAL = {"garten.baumfaellung": "wurzelstock",
            "sanitaer.therme_tausch": "hydraulischer_abgleich",
            "heizung.heizkoerper": "hydraulischer_abgleich"}


# ── E24: optional positions ────────────────────────────────────────────

@pytest.mark.parametrize("job_key,op", OPTIONAL.items())
@pytest.mark.parametrize("country", ["AT", "DE"])
def test_optional_position_is_offered_unticked_and_outside_the_price(job_key, op, country):
    r = E.estimate(job_key, {}, country=country)
    opt = [ln for ln in r["optional_lines"] if ln["optional_op"] == op]
    assert len(opt) == 1
    ln = opt[0]
    assert ln["is_optional"] and ln["is_selected"] is False and ln["unit_price"] > 0
    # Not in the priced lines, so not in any total.
    assert all(x["rate_key"] != ln["rate_key"] for x in r["lines"])
    assert abs(r["lines_net"] - E.printed_net(r["lines"])) < 0.02


def test_catalogue_declares_the_options_with_a_structured_source():
    for key, op in OPTIONAL.items():
        job = E.get_job(key)
        o = next(o for o in job["operations"] if o["key"] == op)
        assert o["optional"] and o["uplift_exempt"]
        assert not any(o["debris_kg_per_unit"])
        src = [s for s in job["sources"] if isinstance(s, dict)]
        assert src and set(src[-1]) == {"url", "figure", "unit", "as_of", "vat", "country"}


def test_stump_prices_the_sourced_figure_at_the_catalogue_rate():
    # daibau.at: Baumstumpf entfernen 120-200 EUR/Stk; 2.2-3.7 h at 53.50.
    r = E.estimate("garten.baumfaellung", {"anzahl": 2}, country="AT")
    ln = r["optional_lines"][0]
    assert ln["qty"] == 2 and 120 <= ln["unit_price"] <= 200


def test_abgleich_lands_in_the_net_of_the_gross_source_in_de():
    # clean-invoice.com: Verfahren B 500-1,200 EUR gross = 420-1,008 net.
    for key in ("sanitaer.therme_tausch", "heizung.heizkoerper"):
        ln = E.estimate(key, {}, country="DE")["optional_lines"][0]
        assert ln["qty"] == 1 and 420 <= ln["unit_price"] <= 1008, key


def test_a_quote_gets_only_the_ticked_options_and_the_merge_ignores_them():
    r = E.estimate("sanitaer.therme_tausch", {}, country="AT")
    rk = r["optional_lines"][0]["rate_key"]
    assert _picked_optional(r, []) == []
    picked = _picked_optional(r, [rk], 10)
    assert len(picked) == 1 and picked[0]["is_optional"] and not picked[0]["is_selected"]
    assert picked[0]["discount_pct"] == 10
    parts = [{"result": r, "lines": [dict(x) for x in r["lines"]], "excluded": []}]
    before = estimate_merge.net_of([{"result": r, "lines": [dict(x) for x in r["lines"]],
                                     "excluded": []}])
    lines, _ = estimate_merge.quote_lines(parts)
    assert abs(sum(estimate_merge.line_net(x) for x in lines) - before) < 0.01


def test_options_leave_the_priced_lines_untouched():
    # Default prices did not move (the before/after band record over every
    # offered job is identical): no optional line is among the priced ones.
    for key in OPTIONAL:
        for c in ("AT", "DE"):
            r = E.estimate(key, {}, country=c)
            assert r["lines"] and all(not ln.get("is_optional") for ln in r["lines"])
            opt = {ln["rate_key"] for ln in r["optional_lines"]}
            assert not opt & {ln["rate_key"] for ln in r["lines"]}


def test_all_tiers_is_refused_where_tiers_do_not_differ():
    assert E.survey("maler.innenanstrich")["tiers_differ"] is False
    assert E.survey("fenster.tausch")["tiers_differ"] is True


# ── E25: recurrence and cadence ────────────────────────────────────────

def test_cadence_pattern_takes_yearly_and_every_n_months():
    import re
    for c in ("yearly", "every_n_months", "weekly", "on_demand"):
        assert re.match(CADENCE, c)
    assert not re.match(CADENCE, "biweekly")
    ContractIn(customer_id="x", title="T", cadence="every_n_months", interval_months=6,
               starts_on=date(2027, 1, 1))
    with pytest.raises(Exception):
        ContractIn(customer_id="x", title="T", cadence="every_n_months", interval_months=0,
                   starts_on=date(2027, 1, 1))


def test_yearly_visits_once_a_year_and_clamps_29_february():
    c = {"cadence": "yearly", "starts_on": date(2028, 2, 29)}
    assert visit_dates(c, date(2031, 12, 31)) == [
        date(2028, 2, 29), date(2029, 2, 28), date(2030, 2, 28), date(2031, 2, 28)]


def test_every_n_months_uses_its_interval():
    c = {"cadence": "every_n_months", "interval_months": 6, "starts_on": date(2027, 1, 31)}
    assert month_step(c) == 6
    assert visit_dates(c, date(2028, 2, 1)) == [date(2027, 1, 31), date(2027, 7, 31),
                                               date(2028, 1, 31)]
    assert visit_dates({**c, "interval_months": None}, date(2028, 2, 1)) == []


def test_maintenance_jobs_carry_a_recurrence():
    for key, cadence in (("sanitaer.therme_wartung", "yearly"), ("dach.kaminkehren", "yearly"),
                         ("garten.rasenmaehen", "fortnightly"),
                         ("garten.winterdienst", "on_demand"),
                         ("reinigung.fenster", "every_n_months")):
        assert E.get_job(key)["recurrence"]["cadence"] == cadence, key
    assert not E.get_job("maler.innenanstrich").get("recurrence")


QUOTE = {"customer_id": "c-1", "net_total": D("250.00"),
         "decided_at": datetime(2026, 12, 20, 10, tzinfo=timezone.utc)}


def test_suggestion_after_an_accepted_therme_wartung():
    s = recurring_offer.suggest(QUOTE, [{"job_key": "sanitaer.therme_wartung", "answers": {}}],
                                today=date(2026, 12, 24))
    assert len(s) == 1
    s = s[0]
    assert s["cadence"] == "yearly" and s["starts_on"] == "2027-12-20"
    # Wave E P04 (bundles_upsell-07): the contract is the sourced 15 % below
    # the single visit (Brötje 04/2026); the form opens on the contract price.
    assert s["price_single"] == 250.0 and s["price_contract"] == 212.5
    assert s["price_per_visit"] == 212.5 and s["customer_id"] == "c-1"
    assert [f["job_key"] for f in s["follow_ups"]] == ["dach.kaminkehren"]


def test_suggestion_follows_the_quoted_frequency():
    one = recurring_offer.suggest(QUOTE, [{"job_key": "garten.rasenmaehen",
                                           "answers": {"haeufigkeit": "einmalig"}}],
                                  today=date(2026, 12, 24))
    assert one == []
    wk = recurring_offer.suggest(QUOTE, [{"job_key": "garten.rasenmaehen",
                                          "answers": {"haeufigkeit": "woechentlich"}}],
                                 today=date(2026, 12, 24))[0]
    assert wk["cadence"] == "weekly" and "season" not in wk


def test_season_contract_is_the_sourced_example_only():
    s = recurring_offer.suggest(QUOTE, [{"job_key": "garten.rasenmaehen", "answers": {}}],
                                today=date(2026, 12, 24))[0]
    # The season is billed per visit: monthly billing is not drawn up yet.
    assert s["cadence"] == "fortnightly" and s["billing"] == "per_visit"
    assert s["starts_on"] == "2027-04-01" and s["ends_on"] == "2027-09-30"
    season = s["season"]
    assert season["visits"] == 14 and season["total"] == 3500.0
    assert "lokali.at" in season["example_de"] and season["source"]["url"].startswith("https://")
    assert season["monthly"] == round(3500 / season["months"], 2)


def test_mowing_offered_in_august_gets_the_visits_left():
    s = recurring_offer.suggest(QUOTE, [{"job_key": "garten.rasenmaehen", "answers": {}}],
                                today=date(2027, 8, 2))[0]
    assert s["starts_on"] == "2027-08-02" and s["season"]["visits"] == 7
    assert s["ends_on"] <= "2027-10-31"


def test_winterdienst_runs_the_season_without_dates():
    s = recurring_offer.suggest(QUOTE, [{"job_key": "garten.winterdienst", "answers": {}}],
                                today=date(2026, 12, 24))[0]
    assert s["cadence"] == "on_demand" and s["price_per_visit"] is None
    assert (s["starts_on"], s["ends_on"]) == ("2026-12-24", "2027-03-31")


def test_a_per_visit_contract_does_not_say_it_is_billed_monthly():
    # The catalogue sells Winterdienst "monatlich verrechnet"; the contract
    # drawn up from it is billed per visit, and the suggestion says so.
    s = recurring_offer.suggest(QUOTE, [{"job_key": "garten.winterdienst", "answers": {}}],
                                today=date(2026, 12, 24))[0]
    assert s["billing"] == "per_visit"
    assert "monatlich verrechnet" not in s["basis_de"]
    assert "daibau.at" in s["basis_de"] and s["basis_de"].endswith("je Einsatz verrechnet.")
    mow = recurring_offer.suggest(QUOTE, [{"job_key": "garten.rasenmaehen", "answers": {}}],
                                  today=date(2026, 12, 24))[0]
    assert mow["basis_de"].endswith("je Einsatz verrechnet.")   # season sold by the month
    therme = recurring_offer.suggest(QUOTE, [{"job_key": "sanitaer.therme_wartung", "answers": {}}],
                                     today=date(2026, 12, 24))[0]
    assert "Einsatz" not in therme["basis_de"]                   # per visit already: unchanged


def test_basis_text_for_per_visit_billing():
    b = recurring_offer.basis_per_visit
    assert b("", {"billing": "monthly"}) == ""
    assert b("Jährlich (Quelle 2026)", {}) == "Jährlich (Quelle 2026)"
    assert b("Saison, quartalsweise verrechnet (Quelle)", {}) == \
        "Saison (Quelle). Dieser Vertrag wird je Einsatz verrechnet."
    assert b("Monatliche Pauschale je Wohneinheit (Quelle)", {"billing": "monthly"}) == \
        "Monatliche Pauschale je Wohneinheit (Quelle). Dieser Vertrag wird je Einsatz verrechnet."


def test_rauchmelder_installation_offers_the_priced_yearly_check():
    # Wave E P10 (handwerker_klein-11): the check is its own job now, priced
    # from its quote; the installation starts it a year later.
    s = recurring_offer.suggest(QUOTE, [{"job_key": "elektrik.rauchmelder", "answers": {}}],
                                today=date(2026, 12, 24))[0]
    assert s["cadence"] == "yearly" and s["price_per_visit"] is not None
    assert s["price_per_visit"] > 0


def test_a_late_offer_starts_on_the_next_date_to_come():
    old = {**QUOTE, "decided_at": datetime(2024, 3, 1, tzinfo=timezone.utc)}
    s = recurring_offer.suggest(old, [{"job_key": "sanitaer.therme_wartung", "answers": {}}],
                                today=date(2026, 12, 24))[0]
    assert s["starts_on"] == "2027-03-01"


# ── E26: § 35a ─────────────────────────────────────────────────────────

LINES = [
    {"description": "Montage", "qty": D("10"), "unit": "h", "unit_price": D("80"),
     "net_amount": D("800.00"), "vat_rate": D("19"), "kind": "labor"},
    {"description": "Heizkörper", "qty": D("1"), "unit": "Stk", "unit_price": D("400"),
     "net_amount": D("400.00"), "vat_rate": D("19"), "kind": "material"},
    {"description": "Hydraulischer Abgleich (Verfahren B, raumweise)", "qty": D("1"),
     "unit": "psch", "unit_price": D("700"), "net_amount": D("700.00"), "vat_rate": D("19"),
     "kind": "labor", "is_optional": True, "is_selected": False},
]


def test_credit_is_20_percent_of_labour_gross_without_unpicked_options():
    c = tax_rules.quote_credit_35a(LINES)
    assert c["labour_gross"] == D("952.00") and c["credit"] == D("190.40")
    picked = [dict(LINES[2], is_selected=True)] + LINES[:2]
    assert tax_rules.quote_credit_35a(picked)["credit"] == D("357.00")
    big = [dict(LINES[0], net_amount=D("10000"))]
    assert tax_rules.quote_credit_35a(big)["credit"] == D("1200")


def test_shown_only_de_to_private():
    assert tax_rules.show_35a_on_quote("DE", {"name": "Erika", "type": "private"})
    assert not tax_rules.show_35a_on_quote("AT", {"name": "Erika", "type": "private"})
    assert not tax_rules.show_35a_on_quote("DE", {"name": "GmbH", "type": "business"})
    assert not tax_rules.show_35a_on_quote("DE", {"name": "Erika", "country": "AT"})
    assert not tax_rules.show_35a_on_quote("DE", {})


def _pdf_text(country, customer):
    from pypdf import PdfReader
    pdf = render_quote_pdf(
        {"quote_number": "AN-2026-0042", "discount_pct": D("0"), "net_total": D("1200.00"),
         "vat_total": D("228.00"), "gross_total": D("1428.00"), "lines": LINES},
        pro={"business_name": "Test GmbH", "invoice_country": country}, customer=customer)
    return "\n".join(p.extract_text() for p in PdfReader(BytesIO(pdf)).pages)


def test_quote_pdf_prints_the_35a_line_and_the_optional_block():
    text = _pdf_text("DE", {"name": "Erika Muster", "type": "private", "country": "DE"})
    flat = " ".join(text.split())
    assert "Steuerermäßigung nach § 35a EStG: ca. 190,40 €" in flat
    assert "Auf Wunsch zusätzlich beauftragbar, zusammen 700,00 € netto" in flat
    assert "Hydraulischer Abgleich" in flat


def test_quote_pdf_has_no_35a_line_for_at_or_b2b():
    assert "35a" not in _pdf_text("AT", {"name": "Erika", "type": "private"})
    assert "35a" not in _pdf_text("DE", {"name": "Muster GmbH", "type": "business"})


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
