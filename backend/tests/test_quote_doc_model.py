"""Wave E P02: the quote document model (no database).

Alternativ- and Bedarfspositionen never change the total; Pauschal prints one
price; Regie says its quantities are estimates; Skonto, Zahlungsplan,
Ausschlüsse and the Förderklausel print when set; § 650m BGB warns only on a
German Verbraucherbauvertrag; the Kleinunternehmer sentence follows the
business's country. The DB side (trigger, accept, duplicate) is in
test_quote_doc_model_db.py.
"""
import sys
from decimal import Decimal as D
from io import BytesIO
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pypdf import PdfReader  # noqa: E402

from services import decisions, quote_model as M  # noqa: E402
from services.quote_pdf import render_quote_pdf, totals_rows  # noqa: E402
from services.tax_rules import quote_credit_35a  # noqa: E402


def _line(**k):
    base = {"description": "Fliesen verlegen", "qty": D("10"), "unit": "m2",
            "unit_price": D("50"), "net_amount": D("500.00"), "vat_rate": D("19"),
            "kind": "labor", "is_optional": False, "is_selected": True}
    base.update(k)
    return base


def _text(quote, pro=None, customer=None) -> str:
    pdf = render_quote_pdf(quote, pro=pro or {"business_name": "Test GmbH", "invoice_country": "AT"},
                           customer=customer or {"name": "Erika"})
    return "\n".join(p.extract_text() for p in PdfReader(BytesIO(pdf)).pages)


# ── which lines count ───────────────────────────────────────────────────

def test_counts_matches_the_old_rule_for_plain_lines():
    assert M.counts({"is_optional": False, "is_selected": True})
    assert not M.counts({"is_optional": True, "is_selected": False})
    assert M.counts({"is_optional": True, "is_selected": True})
    assert M.counts({})  # an estimator line without flags


def test_contingent_and_unchosen_alternatives_never_count():
    assert not M.counts({"contingent": True, "is_selected": True})
    assert not M.counts({"alt_group": "a", "is_selected": False})
    assert M.counts({"alt_group": "a", "is_selected": True})


def test_normalise_alternatives_selects_the_grundposition():
    lines = [{"position": 1, "alt_group": "g", "is_optional": True, "is_selected": True},
             {"position": 2},
             {"position": 3, "alt_group": "g", "is_selected": True, "contingent": True},
             {"position": 4, "alt_group": "lonely"}]
    M.normalise_alternatives(lines)
    assert lines[0]["is_selected"] and not lines[0]["is_optional"]
    assert not lines[2]["is_selected"] and not lines[2]["contingent"]
    assert lines[0]["alt_of"] == 1 and lines[2]["alt_of"] == 1
    assert lines[3]["alt_group"] is None and "alt_of" not in lines[3]
    assert "alt_of" not in lines[1]


def test_choose_alternatives_refuses_a_foreign_line():
    lines = [{"id": "a1", "alt_group": "g"}, {"id": "a2", "alt_group": "g"}, {"id": "x"}]
    assert M.choose_alternatives(lines, {"g": "a2"}) == {"g": "a2"}
    with pytest.raises(ValueError):
        M.choose_alternatives(lines, {"g": "x"})
    with pytest.raises(ValueError):
        M.choose_alternatives(lines, {"nope": "a1"})


# ── Skonto, Zahlungsplan, Förderklausel ─────────────────────────────────

def test_payment_sentence_without_skonto_is_unchanged():
    assert M.payment_sentence({}, 14) == \
        "Zahlung innerhalb von 14 Tagen nach Rechnungserhalt ohne Abzug."
    assert M.payment_sentence({"skonto_pct": D("2"), "skonto_days": 7}, 30) == (
        "Zahlung innerhalb von 7 Tagen nach Rechnungserhalt abzüglich 2 % Skonto, "
        "innerhalb von 30 Tagen ohne Abzug.")
    assert M.payment_sentence({"skonto_pct": D("2.5"), "skonto_days": None}, 14).endswith(
        "ohne Abzug.")


def test_clean_plan_needs_100_percent():
    plan = M.clean_plan(M.PLAN_PRESETS["30_40_30"])
    assert [p["pct"] for p in plan] == [30, 40, 30]
    with pytest.raises(ValueError):
        M.clean_plan([{"pct": 50, "due": "order"}, {"pct": 40, "due": "acceptance"}])
    with pytest.raises(ValueError):
        M.clean_plan([{"pct": 100, "due": "someday"}])
    assert M.clean_plan([]) is None and M.clean_plan(None) is None


def test_650m_warns_only_on_a_german_verbraucherbauvertrag():
    q = {"payment_plan": M.PLAN_PRESETS["40_50_10"], "consumer_building_contract": True}
    # 40 + 50 = 90 % before Abnahme: at the cap, no cap warning, the 5 % note.
    assert [w["code"] for w in M.plan_warnings(q, "DE")] == ["650m_security"]
    over = {**q, "payment_plan": [{"pct": 95, "due": "progress"}, {"pct": 5, "due": "acceptance"}]}
    assert [w["code"] for w in M.plan_warnings(over, "DE")] == ["650m_cap", "650m_security"]
    assert M.plan_warnings(over, "AT") == []
    assert M.plan_warnings({**over, "consumer_building_contract": False}, "DE") == []
    final_only = {**q, "payment_plan": M.PLAN_PRESETS["abnahme"]}
    assert M.plan_warnings(final_only, "DE") == []


def test_plan_rows_add_up_to_the_cent():
    rows = M.plan_rows({"payment_plan": M.PLAN_PRESETS["30_40_30"], "gross_total": D("1000.01")})
    assert sum(r[2] for r in rows) == D("1000.01")


def test_funding_clause_wording():
    assert M.funding_clause({}, "DE") is None
    auf = M.funding_clause({"subject_to_funding": True}, "DE")
    assert "aufschiebenden Bedingung" in auf and "KfW" in auf
    los = M.funding_clause({"subject_to_funding": True, "funding_condition": "aufloesend"}, "AT")
    assert "auflösenden Bedingung" in los and "KfW" not in los


# ── totals ──────────────────────────────────────────────────────────────

def test_subtotal_ignores_alternatives_and_contingent_lines():
    lines = [_line(), _line(alt_group="g", is_selected=False, net_amount=D("900.00")),
             _line(contingent=True, net_amount=D("300.00"))]
    r = totals_rows({"discount_pct": D("10"), "net_total": D("450.00"),
                     "vat_total": D("85.50"), "gross_total": D("535.50")}, lines)
    assert dict(r)["Zwischensumme"] == "500,00 €"


def test_pauschal_and_regie_name_their_totals():
    base = {"net_total": D("500"), "vat_total": D("95"), "gross_total": D("595")}
    assert [k for k, _ in totals_rows({**base, "pricing_mode": "pauschal"}, [])][0] == \
        "Pauschalpreis netto"
    assert totals_rows({**base, "pricing_mode": "regie"}, [])[-1][0] == "Gesamt (geschätzt)"
    assert totals_rows(base, [])[-1][0] == "Gesamtbetrag"


def test_35a_counts_only_what_is_in_the_price():
    plain = quote_credit_35a([_line()], 0)
    more = quote_credit_35a([_line(), _line(contingent=True),
                             _line(alt_group="g", is_selected=False)], 0)
    assert plain == more


# ── the PDF ─────────────────────────────────────────────────────────────

QUOTE = {"quote_number": "AN-2026-0001", "net_total": D("500.00"), "vat_total": D("95.00"),
         "gross_total": D("595.00"), "discount_pct": D("0")}


def test_kleinunternehmer_sentence_follows_the_country():
    q = {**QUOTE, "vat_total": D("0"), "gross_total": D("500.00"), "lines": [_line()]}
    de = _text(q, pro={"business_name": "B", "invoice_country": "DE", "is_kleinunternehmer": True})
    assert "§ 19 UStG" in de and "§ 6 Abs. 1 Z 27" not in de
    at = _text(q, pro={"business_name": "B", "invoice_country": "AT", "is_kleinunternehmer": True})
    assert "§ 6 Abs. 1 Z 27 UStG" in at and "§ 19 UStG" not in at


def test_alternative_and_contingent_sections():
    q = {**QUOTE, "lines": [
        _line(id="l1", description="Wandfliese 30x60", alt_group="g"),
        _line(id="l2", description="Großformat 60x120", alt_group="g", is_selected=False,
              unit_price=D("80"), net_amount=D("800.00")),
        _line(id="l3", description="Untergrund spachteln", contingent=True,
              unit_price=D("12"), net_amount=D("120.00"))]}
    t = _text(q)
    assert "ALTERNATIVPOSITIONEN" in t and "Alternativ zu Pos. 1 (statt Wandfliese 30x60)" in t
    assert "BEDARFSPOSITIONEN" in t and "nur EP" in t
    assert "595,00 €" in t


def test_pauschal_prints_no_unit_prices_and_a_split():
    q = {**QUOTE, "pricing_mode": "pauschal",
         "lines": [_line(unit_price=D("37.77"), net_amount=D("377.70")),
                   _line(kind="material", description="Kleber", unit_price=D("12.23"),
                         net_amount=D("122.30"))]}
    t = _text(q)
    assert "37,77" not in t and "Pauschalpreis netto" in t
    assert "Im Pauschalpreis enthalten" in t and "Arbeit 377,70 €" in t
    assert "Pauschalpreis: Die beschriebenen Leistungen" in t


def test_regie_marks_estimates():
    q = {**QUOTE, "pricing_mode": "regie",
         "lines": [_line(unit="h"), _line(kind="material", description="Kleinmaterial")]}
    t = _text(q)
    assert "Abrechnung nach Stundennachweis" in t and "Abrechnung nach Verbrauch" in t
    assert "Abrechnung nach Aufwand" in t and "Gesamt (geschätzt)" in t


def test_conditions_skonto_plan_exclusions_period():
    q = {**QUOTE, "skonto_pct": D("3"), "skonto_days": 10, "exclusions": "Gerüst\nEntsorgung",
         "execution_period": "KW 12–14 2027.", "payment_plan": M.PLAN_PRESETS["30_70"],
         "lines": [_line()]}
    t = _text(q)
    assert "abzüglich 3 % Skonto" in t
    assert "ZAHLUNGSPLAN" in t and "178,50 €" in t and "416,50 €" in t
    assert "NICHT IM ANGEBOT ENTHALTEN" in t and "Gerüst" in t
    assert "Ausführungszeitraum: KW 12–14 2027." in t
    assert "Ausführung nach Terminvereinbarung" not in t


def test_funding_clause_replaces_the_35a_promise():
    pro = {"business_name": "B", "invoice_country": "DE"}
    cust = {"name": "Erika", "type": "private", "country": "DE"}
    q = {**QUOTE, "invoice_country": "DE", "lines": [_line()]}
    assert "35a" in _text(q, pro, cust)
    t = _text({**q, "subject_to_funding": True}, pro, cust)
    assert "Förderklausel" in t and "aufschiebenden Bedingung" in t and "35a" not in t


# ── the agreed document (decision hash) ─────────────────────────────────

def test_quote_document_unchanged_for_quotes_without_the_new_fields():
    q = {"quote_number": "AN-1", "version": 1, "title": "T", "net_total": 1}
    lines = [{"position": 1, "description": "x"}]
    plain = decisions.quote_document(q, lines)
    with_nulls = decisions.quote_document(
        {**q, "pricing_mode": "einheitspreis", "skonto_pct": None, "subject_to_funding": False},
        [{**lines[0], "alt_group": None, "contingent": False}])
    assert plain == with_nulls
    assert "pricing_mode" not in plain and "alt_group" not in plain["lines"][0]
    set_ = decisions.quote_document({**q, "pricing_mode": "pauschal"},
                                    [{**lines[0], "contingent": True}])
    assert set_["pricing_mode"] == "pauschal" and set_["lines"][0]["contingent"] is True


# ── Skonto on the invoice (carried from the accepted quote) ─────────────

def test_invoice_skonto_sentence_and_documents():
    import datetime
    from xml.etree import ElementTree as ET

    from services import einvoice
    from services.invoice_pdf import render_invoice_pdf
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_einvoice import NS, _inv  # pure helpers, no side effects

    INVOICE = {**_inv(), "issue_date": datetime.date(2026, 7, 27),
               "due_date": datetime.date(2026, 8, 10), "pro_snapshot": {"business_name": "B"},
               "customer_snapshot": {"name": "Erika"}}

    inv = {"issue_date": datetime.date(2027, 1, 10), "skonto_pct": D("2"), "skonto_days": 10}
    assert M.invoice_skonto_sentence(inv) == "Bei Zahlung bis 20.01.2027 abzüglich 2 % Skonto."
    assert M.invoice_skonto_sentence({"issue_date": datetime.date(2027, 1, 10)}) is None

    t = "\n".join(p.extract_text() for p in PdfReader(BytesIO(
        render_invoice_pdf({**INVOICE, "skonto_pct": D("3"), "skonto_days": 7}))).pages)
    assert "Skonto: 3 % bei Zahlung bis 03.08.2026" in t
    t0 = "\n".join(p.extract_text() for p in PdfReader(BytesIO(render_invoice_pdf(INVOICE))).pages)
    assert "Skonto" not in t0

    note = ET.fromstring(einvoice.build(_inv(), "xrechnung")).find(
        "cac:PaymentTerms/cbc:Note", NS).text
    assert note == "Zahlbar bis 2026-12-15 ohne Abzug."
    note = ET.fromstring(einvoice.build(_inv(skonto_pct=D("2"), skonto_days=10), "xrechnung")).find(
        "cac:PaymentTerms/cbc:Note", NS).text
    assert note == "Zahlbar bis 2026-12-15 ohne Abzug. Bei Zahlung bis 11.12.2026 abzüglich 2 % Skonto."


# ── Aus Kalkulation hinzufügen / Nachtrag (estimate_merge) ──────────────

def _part(job_key, qty, country="AT"):
    from services import estimator as E
    form = E.survey(job_key)["form"]
    q = next(x["key"] for x in form if x.get("is_quantity"))
    r = E.estimate(job_key, {q: str(qty)}, country=country)
    for ln in r["lines"]:
        ln.setdefault("job_key", r["job"]["key"])
        ln.setdefault("trade", r["job"]["trade"])
    return {"result": r, "lines": [dict(ln) for ln in r["lines"]], "excluded": []}


def _stored(lines):
    """Lines as a quote stores them: no line_role column."""
    return [{k: v for k, v in ln.items() if k != "line_role"} for ln in lines]


@pytest.mark.parametrize("first,second", [
    (("elektrik.steckdose", 1), ("elektrik.schalter_tauschen", 1)),   # both under the minimum
    (("elektrik.steckdose", 6), ("elektrik.leuchte_montieren", 2)),
    (("maler.innenanstrich", 40), ("elektrik.steckdose", 1)),         # two trades
])
def test_append_charges_what_one_multi_quote_would(first, second):
    """Appending B to a stored quote of A comes to the same net as one quote
    of A and B: setup once per trade, one Mindesteinsatz per trade."""
    from services import estimate_merge as EM
    from services import estimator as E
    a, b = _part(*first), _part(*second)
    together, _ = EM.quote_lines([_part(*first), _part(*second)])
    stored_a, _ = EM.quote_lines([a])
    out, _ = EM.append_lines(_stored(stored_a), [b], counts=M.counts)
    assert E.printed_net(out) == pytest.approx(E.printed_net(together), abs=0.005)
    assert sum(1 for ln in out if str(ln.get("rate_key")).endswith(".mindesteinsatz")) <= 2


def test_append_keeps_the_drafts_order_and_its_offers():
    from services import estimate_merge as EM
    a = _part("maler.innenanstrich", 30)
    stored, _ = EM.quote_lines([a])
    stored = _stored(stored)
    offer = {"description": "Wurzelstock fräsen", "qty": 1, "unit": "psch",
             "unit_price": 90, "kind": "labor", "is_optional": True, "is_selected": False}
    old = stored + [offer]
    out, _ = EM.append_lines([dict(x) for x in old], [_part("maler.innenanstrich", 10)],
                             counts=M.counts)
    assert [ln["description"] for ln in out[:len(old)]] == [ln["description"] for ln in old]
    assert out[len(old) - 1]["description"] == "Wurzelstock fräsen"
    # The second setup of the trade is cut to its share and says so, once.
    setups = [ln for ln in out if str(ln.get("rate_key")) == "maler.stundensatz"]
    assert len(setups) == 2 and sum(ln["description"].endswith("(weitere Position, 25 %)")
                                    for ln in setups) == 1


def test_append_does_not_cut_an_already_merged_setup_again():
    from services import estimate_merge as EM
    stored, _ = EM.quote_lines([_part("maler.innenanstrich", 30), _part("maler.innenanstrich", 20)])
    stored = _stored(stored)
    cut = [ln for ln in stored if ln["description"].endswith("(weitere Position, 25 %)")]
    out, _ = EM.append_lines([dict(x) for x in stored], [_part("maler.innenanstrich", 10)],
                             counts=M.counts)
    again = [ln for ln in out if ln["description"].endswith("25 %) (weitere Position, 25 %)")]
    assert cut and not again


def test_same_site_drops_setup_minimum_and_callout():
    from services import estimate_merge as EM
    lines, _ = EM.quote_lines([_part("elektrik.steckdose", 1)])
    roles = {ln.get("line_role") for ln in lines}
    assert {"setup", "min_callout"} <= roles
    kept, cut = EM.drop_same_site(lines)
    assert not {ln.get("line_role") for ln in kept} & {"setup", "min_callout", "notdienst_anfahrt"}
    assert cut > 0 and all(ln in lines for ln in kept)


# ── Regie: invoice from the time log ────────────────────────────────────

def _inv_line(**k):
    base = {"kind": "labor", "description": "Arbeitszeit", "qty": 8, "unit": "h",
            "unit_price": D("65"), "source_quote_line_id": "x"}
    base.update(k)
    return base


def test_regie_one_rate_becomes_one_line_of_logged_hours():
    lines = [_inv_line(), _inv_line(description="Einrichten", qty=1),
             _inv_line(kind="material", description="Kleinmaterial", qty=1, unit="psch")]
    out = M.regie_invoice_lines(lines, 11.5, "03.–05.02.2027")
    hours = [ln for ln in out if ln["kind"] == "labor"]
    assert len(hours) == 1 and hours[0]["qty"] == 11.5
    assert hours[0]["description"] == "Arbeitszeit laut Stundennachweis (03.–05.02.2027)"
    assert [ln["position"] for ln in out] == [1, 2]
    assert out[1]["description"] == "Kleinmaterial"


def test_regie_two_rates_scale_to_the_logged_total():
    lines = [_inv_line(qty=6, unit_price=D("75")), _inv_line(qty=4, unit_price=D("55"))]
    out = M.regie_invoice_lines(lines, 12.33)
    assert sum(D(str(ln["qty"])) for ln in out) == D("12.33")
    assert all("laut Stundennachweis" in ln["description"] for ln in out)


def test_regie_without_hours_or_hour_lines_is_unchanged():
    lines = [_inv_line()]
    assert M.regie_invoice_lines(lines, 0) == lines
    mat = [_inv_line(kind="material", unit="psch")]
    assert M.regie_invoice_lines(mat, 5) == mat
    # A Nachtrag's hours are what the customer approved, not an estimate.
    co = [_inv_line(source_change_order_id="c1")]
    assert M.regie_invoice_lines(co, 5) == co


def test_funding_suggested_only_for_a_german_heat_pump():
    wp = [{"job_key": "heizung.waermepumpe", "trade": "heizung"}]
    assert M.funding_suggested({}, wp, "DE")
    assert not M.funding_suggested({}, wp, "AT")
    assert not M.funding_suggested({"subject_to_funding": True}, wp, "DE")
    assert not M.funding_suggested({}, [{"job_key": "heizung.heizkoerper", "trade": "heizung"}], "DE")


def test_a_quote_without_the_new_fields_prints_as_before():
    """Every Wave E field at its stored default (what migration 088 gives an
    existing quote) prints exactly the text of a quote that has none of them."""
    plain = {**QUOTE, "lines": [_line(id="a"), _line(id="b", is_optional=True, is_selected=False)]}
    defaults = {**plain, "pricing_mode": "einheitspreis", "skonto_pct": None, "skonto_days": None,
                "payment_plan": None, "execution_period": None, "exclusions": None,
                "consumer_building_contract": False, "subject_to_funding": False,
                "funding_condition": None,
                "lines": [{**ln, "alt_group": None, "alt_of": None, "contingent": False,
                           "estimated": False} for ln in plain["lines"]]}
    assert _text(plain) == _text(defaults)
    t = _text(plain)
    for gone in ("ALTERNATIV", "BEDARFS", "ZAHLUNGSPLAN", "Skonto", "Förderklausel",
                 "Pauschal", "Ausführungszeitraum", "NICHT IM ANGEBOT"):
        assert gone not in t
    assert "nach Rechnungserhalt ohne Abzug." in " ".join(t.split())
