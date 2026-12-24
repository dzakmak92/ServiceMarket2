"""The quote is the price the pro saw, and an optional line is outside it.

ph-01 / acc-01: the calculator showed a figure left over from a failed or
out-of-order request, and "Angebot erstellen" wrote the server's own figure
for the inputs on screen — +30 % offline, ×4 after a race. The calculator
now sends the net it showed (`expected_lines_net`); `price_mismatch` decides
whether the positions still come to it.

dsk-06: the quote editor's "Optional" tick left `is_selected` true, so the
line stayed in the total, printed as an ordinary position and came
pre-ticked on the portal. `quotes.normalise_option` now stores every
business-written optional line deselected.

No database: these are the pure halves of both fixes. The end-to-end check
runs against a local DB in tests/test_calc_price_guard_db.py.
"""
import sys
from decimal import Decimal as D
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from routes.estimate_routes import price_mismatch  # noqa: E402
from repositories.quotes import normalise_option  # noqa: E402
from services import estimator as E  # noqa: E402
from services.quote_pdf import render_quote_pdf, totals_rows  # noqa: E402

JOB = "maler.innenanstrich"


def _qty_key(job):
    form = E.survey(job)["form"]
    return next(q["key"] for q in form if q.get("is_quantity"))


def _lines(m2):
    return E.estimate(JOB, {_qty_key(JOB): m2}, country="AT")["lines"]


def test_no_expectation_no_check():
    assert price_mismatch(None, _lines(40)) is None


def test_the_figure_on_screen_is_accepted_to_the_cent():
    lines = _lines(40)
    shown = round(E.printed_net(lines), 2)
    assert price_mismatch(shown, lines) is None
    # float noise from adding cents on the client is not a new price
    assert price_mismatch(shown + 0.004, lines) is None


def test_a_stale_figure_is_refused_with_both_amounts():
    """The field study: 40 m² on screen (the last answer that arrived),
    55 m² in the field, so the server prices 55."""
    shown = round(E.printed_net(_lines(40)), 2)
    now = _lines(55)
    out = price_mismatch(shown, now)
    assert out is not None
    assert out["code"] == "price_changed"
    assert out["expected"] == shown
    assert out["actual"] == round(E.printed_net(now), 2)
    assert out["actual"] > out["expected"]
    assert "kein Angebot" in out["message"]


def test_one_cent_is_a_different_price():
    lines = _lines(40)
    shown = round(E.printed_net(lines), 2)
    assert price_mismatch(shown - 0.01, lines) is not None


def test_ticked_optional_positions_do_not_count_as_a_new_price():
    """Wave D merge: a ticked "Auf Wunsch" position (recur's optional_on)
    rides along on the quote outside the total, so the figure on screen —
    which never included it — still matches."""
    est = E.estimate("garten.baumfaellung", {}, country="AT")
    assert est["optional_lines"]
    shown = round(E.printed_net(est["lines"]), 2)
    extra = [{**ln, "is_optional": True, "is_selected": False} for ln in est["optional_lines"]]
    assert price_mismatch(shown, est["lines"] + extra) is None
    # A selected optional line is in the total, so it would be a new price.
    chosen = [{**extra[0], "is_selected": True}]
    assert price_mismatch(shown, est["lines"] + chosen) is not None


def test_optional_lines_are_stored_deselected():
    # What the editor sent before the fix: optional, and still selected.
    line = normalise_option({"is_optional": True, "is_selected": True})
    assert line == {"is_optional": True, "is_selected": False}
    assert normalise_option({"is_optional": False, "is_selected": False})["is_selected"] is True
    assert normalise_option({})["is_selected"] is True
    assert normalise_option({"is_optional": None}) == {"is_optional": False, "is_selected": True}


def _quote_with_option():
    """1.000 € of work and a 500 € option, as the trigger totals it once the
    option is deselected: net 1.000, 20 % VAT."""
    lines = [
        {"description": "Malerarbeiten", "qty": D("10"), "unit": "h", "unit_price": D("100"),
         "net_amount": D("1000.00"), "vat_rate": D("20"), "kind": "labor",
         **normalise_option({"is_optional": False})},
        {"description": "Decke zusätzlich", "qty": D("1"), "unit": "psch",
         "unit_price": D("500"), "net_amount": D("500.00"), "vat_rate": D("20"),
         "kind": "labor", **normalise_option({"is_optional": True, "is_selected": True})},
    ]
    return {"quote_number": "AN-2026-0099", "discount_pct": D("0"), "net_total": D("1000.00"),
            "vat_total": D("200.00"), "gross_total": D("1200.00"), "lines": lines}


def test_the_pdf_prints_the_option_outside_the_total():
    from pypdf import PdfReader
    q = _quote_with_option()
    pdf = render_quote_pdf(q, pro={"business_name": "Test GmbH"}, customer={"name": "Erika"})
    text = "\n".join(p.extract_text() for p in PdfReader(BytesIO(pdf)).pages)
    assert "OPTIONAL – NICHT IM GESAMTBETRAG ENTHALTEN" in text
    assert "O1" in text
    assert "1.200,00" in text           # the total is the work alone
    assert "1.800,00" not in text       # not work + option


def test_the_subtotal_leaves_the_option_out():
    q = _quote_with_option()
    q["discount_pct"] = D("10")
    q["net_total"] = D("900.00")
    rows = dict((k, v) for k, v in totals_rows(q, q["lines"]))
    assert rows["Zwischensumme"] == "1.000,00 €"
