"""E23 (eng-13, jrn-03): a multi-trade quote prints by Titel.

Lines carry the catalogue job and trade they were priced from (migration 085).
A quote with two or more trades prints one Titel per Gewerk with OZ numbers
1.1, 1.2, 2.1 and a subtotal per Titel, then a Zusammenstellung with the
Arbeit / Material sums; totals and VAT are unchanged. Single-trade and
hand-written quotes print exactly as before.
"""
import io
import sys
from datetime import date
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pypdf import PdfReader  # noqa: E402

from services import estimate_merge, estimator, quote_pdf, quote_titles  # noqa: E402


def _ln(desc, trade=None, kind="labor", amt="100.00", **kw):
    return {"description": desc, "trade": trade, "kind": kind, "qty": 1, "unit": "psch",
            "unit_price": D(amt), "net_amount": D(amt), "vat_rate": D("20"), **kw}


def test_single_trade_and_manual_quotes_are_not_grouped():
    assert quote_titles.group([_ln("a", "maler"), _ln("b", "maler")]) is None
    assert quote_titles.group([_ln("a"), _ln("b")]) is None
    assert quote_titles.group([]) is None


def test_groups_by_trade_in_order_of_first_line_and_fills_gaps():
    lines = [_ln("x"), _ln("m1", "maler"), _ln("f1", "fliesen"), _ln("hand"),
             _ln("m2", "maler")]
    g = quote_titles.group(lines)
    assert [t["trade"] for t in g] == ["maler", "fliesen"]
    assert [t["n"] for t in g] == [1, 2]
    # A leading line without a trade joins the first Titel, a later one the
    # Titel of the line above it.
    assert [ln["description"] for ln in g[0]["lines"]] == ["x", "m1", "m2"]
    assert [ln["description"] for ln in g[1]["lines"]] == ["f1", "hand"]
    assert g[0]["label"] == "Malerarbeiten" and g[1]["label"] == "Fliesenarbeiten"
    assert quote_titles.oz(2, 3) == "2.3"


def test_every_offered_trade_has_a_titel_heading():
    for t in estimator.OFFERED_TRADES:
        assert quote_titles.TITLE_LABELS_DE.get(t), t


def test_merge_top_up_line_keeps_its_trade():
    """The Mindesteinsatz the merge adds lands under its trade's Titel."""
    parts = []
    for key in ("elektrik.aussensteckdose", "maler.heizkoerper_lackieren"):
        r = estimator.estimate(key, {}, country="AT")
        parts.append({"result": r, "lines": [dict(l, trade=r["job"]["trade"])
                                             for l in r["lines"]], "excluded": []})
    lines, report = estimate_merge.quote_lines(parts)
    for top in [ln for ln in lines if ln.get("line_role") == estimator.ROLE_MIN_CALLOUT]:
        assert top.get("trade") in ("elektrik", "maler")


def _pdf_text(quote):
    pdf = quote_pdf.render_quote_pdf(quote, pro={"business_name": "Test GmbH",
                                                 "invoice_country": "AT"},
                                     customer={"name": "Kunde"})
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages)


def _quote(lines):
    net = sum((l["net_amount"] for l in lines), D("0"))
    vat = (net * D("0.2")).quantize(D("0.01"))
    return {"quote_number": "AN-1", "created_at": date(2026, 12, 1), "lines": lines,
            "net_total": net, "vat_total": vat, "gross_total": net + vat,
            "discount_pct": 0, "tier": "standard"}


def test_pdf_prints_titel_oz_subtotals_and_zusammenstellung():
    lines = [_ln("Wand streichen", "maler", amt="300.00"),
             _ln("Wandfarbe", "maler", kind="material", amt="50.00"),
             _ln("Fliesen verlegen", "fliesen", amt="400.00"),
             _ln("Fliesenkleber", "fliesen", kind="material", amt="25.00")]
    text = _pdf_text(_quote(lines))
    assert "MALERARBEITEN" in text and "FLIESENARBEITEN" in text
    for oz in ("1.1", "1.2", "2.1", "2.2"):
        assert oz in text
    assert "Summe Titel 1 Malerarbeiten" in text and "350,00 €" in text
    assert "Summe Titel 2 Fliesenarbeiten" in text and "425,00 €" in text
    assert "ZUSAMMENSTELLUNG" in text
    assert "davon Arbeit" in text and "700,00 €" in text
    assert "davon Material" in text and "75,00 €" in text
    # Totals as before, from the stored figures.
    assert "Nettobetrag" in text and "775,00 €" in text and "930,00 €" in text
    assert "Summe Arbeit" not in text


def test_pdf_single_trade_keeps_kind_grouping():
    lines = [_ln("Wand streichen", "maler", amt="300.00"),
             _ln("Wandfarbe", "maler", kind="material", amt="50.00")]
    text = _pdf_text(_quote(lines))
    assert "Summe Arbeit" in text and "Summe Material" in text
    assert "ZUSAMMENSTELLUNG" not in text and "Titel" not in text
