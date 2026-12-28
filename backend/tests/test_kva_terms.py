"""Verbindlich / unverbindlich on calculator quotes (catalogue E4: eng-02, cov-05).

§ 5 Abs. 2 KSchG: a Kostenvoranschlag the contract rests on counts as
guaranteed unless the opposite is stated expressly. Calculator quotes stated
nothing except on site-visit templates, so the rest went out binding. They now
carry an explicit choice, unverbindlich by default, and the PDF and the
customer's page print the clause for the pro's country.
"""
import sys
from datetime import date
from decimal import Decimal as D
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services import kva_terms  # noqa: E402


def test_nothing_stated_stays_nothing_stated():
    assert kva_terms.clause("AT", None) is None
    assert kva_terms.clause("DE", None) is None


def test_austria_cites_kschg_and_abgb():
    non = kva_terms.clause("AT", False)
    assert non["label"] == "Unverbindlicher Kostenvoranschlag" and not non["binding"]
    assert "keine Gewähr" in non["text"]
    assert "§ 5 Abs. 2 KSchG" in non["text"] and "§ 1170a Abs. 2 ABGB" in non["text"]
    yes = kva_terms.clause("AT", True)
    assert yes["label"] == "Verbindlicher Kostenvoranschlag" and yes["binding"]
    assert "§ 1170a Abs. 1 ABGB" in yes["text"]


def test_germany_cites_649_bgb():
    non = kva_terms.clause("DE", False)
    assert "§ 649 Abs. 2 BGB" in non["text"] and "unverzüglich" in non["text"]
    assert "KSchG" not in non["text"] and "ABGB" not in non["text"]
    assert "§ 649 Abs. 1 BGB" in kva_terms.clause("de", True)["text"]


def test_unknown_country_follows_the_estimator_default_of_austria():
    assert kva_terms.clause(None, False)["text"] == kva_terms.AT_NONBINDING


def test_a_site_visit_is_never_binding():
    c = kva_terms.clause("AT", True, site_visit=True)
    assert not c["binding"]
    assert c["text"].endswith(kva_terms.SITE_VISIT)
    # Old site-visit quotes (no flag) keep a non-binding statement.
    assert not kva_terms.clause("DE", None, site_visit=True)["binding"]


def test_calculator_quotes_default_to_unverbindlich():
    from routes.estimate_routes import EstimateToQuoteIn, MultiQuoteIn, _validity
    assert MultiQuoteIn(positions=[{"job_key": "maler.decke"}]).kva_binding is False
    assert EstimateToQuoteIn(job_key="maler.decke").kva_binding is False
    v = _validity(False)
    assert v["kva_binding"] is False and v["valid_until"] > date.today()
    assert _validity(False, True)["kva_binding"] is True
    assert _validity(True, True)["kva_binding"] is False


def test_the_pdf_prints_the_clause_for_the_pros_country():
    from pypdf import PdfReader

    from services.quote_pdf import render_quote_pdf

    def text(quote, country):
        base = {"quote_number": "AN-1", "discount_pct": D("0"), "net_total": D("100"),
                "vat_total": D("20"), "gross_total": D("120"),
                "lines": [{"description": "Malerarbeiten", "qty": D("1"), "unit": "h",
                           "unit_price": D("100"), "net_amount": D("100"),
                           "vat_rate": D("20"), "kind": "labor"}]}
        pdf = render_quote_pdf({**base, **quote}, pro={"business_name": "T",
                                                      "invoice_country": country},
                               customer={"name": "E"})
        return " ".join("\n".join(p.extract_text() for p in PdfReader(BytesIO(pdf)).pages).split())

    at = text({"kva_binding": False}, "AT")
    assert "Unverbindlicher Kostenvoranschlag" in at and "§ 5 Abs. 2 KSchG" in at
    de = text({"kva_binding": True}, "DE")
    assert "Verbindlicher Kostenvoranschlag" in de and "§ 649 Abs. 1 BGB" in de
    legacy = text({}, "AT")
    assert "Kostenvoranschlag" not in legacy and "KSchG" not in legacy
