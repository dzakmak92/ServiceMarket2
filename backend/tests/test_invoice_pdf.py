"""Invoice PDF: assert the legally-required content is actually on the page.

Renders a deliberately nasty invoice — three VAT rates, a §13b line, a §35a
split and Abschlag netting — then extracts the text and checks for each
mandatory element. Every case here is one the previous single-rate renderer
got wrong or omitted.
"""
import datetime
import sys
from decimal import Decimal as D
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from services.invoice_pdf import render_invoice_pdf

INVOICE = {
    "invoice_number": "RG-2026-0007", "type": "schluss", "status": "issued",
    "issue_date": datetime.date(2026, 7, 27),
    "service_date_start": datetime.date(2026, 6, 1),
    "service_date_end": datetime.date(2026, 7, 20),
    "due_date": datetime.date(2026, 8, 10),
    "net_total": D("2734.00"), "vat_total": D("349.00"), "gross_total": D("3083.00"),
    "labor_net": D("1660.00"), "material_net": D("1074.00"),
    "prior_payments_gross": D("1200.00"),
    "note": "Vielen Dank für Ihren Auftrag.", "storno_reason": None,
    "legal_notes": ["Steuerschuldnerschaft des Leistungsempfängers gemäß § 13b UStG (Bauleistung)."],
    "pro_snapshot": {
        "business_name": "Weber Malerei GmbH", "business_address": "Hauptstraße 12",
        "business_postal_code": "1010", "business_city": "Wien", "vat_id": "ATU12345678",
        "bank_account_holder": "Weber Malerei GmbH", "bank_iban": "AT611904300234573201",
        "bank_bic": "BKAUATWW", "bank_name": "Bank Austria",
        "invoice_footer": "Gerichtsstand Wien · FN 123456a"},
    "customer_snapshot": {
        "name": "Herr Gruber", "address": "Seestraße 4", "postal_code": "1220",
        "city": "Wien", "country": "AT"},
    "lines": [
        {"description": "Malerarbeiten 60 m²", "qty": D("60"), "unit": "m²",
         "unit_price": D("12.00"), "vat_rate": D("20"), "net_amount": D("720.00"),
         "vat_amount": D("144.00"), "kind": "labor"},
        {"description": "Feinsteinzeug 60x60 (inkl. 15% Verschnitt)", "qty": D("23"),
         "unit": "m²", "unit_price": D("38.00"), "vat_rate": D("20"),
         "net_amount": D("874.00"), "vat_amount": D("174.80"), "kind": "material"},
        {"description": "Fachliteratur Farbmischung", "qty": D("1"), "unit": "Stk",
         "unit_price": D("200.00"), "vat_rate": D("10"), "net_amount": D("200.00"),
         "vat_amount": D("20.00"), "kind": "material"},
        {"description": "Bauleistung an Bauträger", "qty": D("1"), "unit": "Stk",
         "unit_price": D("500.00"), "vat_rate": D("0"), "net_amount": D("500.00"),
         "vat_amount": D("0.00"), "kind": "labor"},
        {"description": "Nachtrag: Estrich ausgleichen", "qty": D("1"), "unit": "Stk",
         "unit_price": D("440.00"), "vat_rate": D("20"), "net_amount": D("440.00"),
         "vat_amount": D("88.00"), "kind": "labor"},
    ],
}

CHECKS = [
    ("invoice type is named",                    lambda t: "Schlussrechnung" in t),
    ("invoice number present",                   lambda t: "RG-2026-0007" in t),
    ("Leistungszeitraum present (§11/§14 UStG)", lambda t: "Leistungszeitraum" in t and "01.06.2026" in t),
    ("supplier UID present",                     lambda t: "ATU12345678" in t),
    ("20% VAT band shown",                       lambda t: "20 % USt" in t),
    ("10% VAT band shown",                       lambda t: "10 % USt" in t),
    ("0% band shown for the §13b line",          lambda t: "0 % USt" in t),
    # This customer is Austrian and private, and § 35a EStG is a German
    # deduction: neither the split nor the claim belongs on the invoice.
    ("no §35a split to an Austrian customer",    lambda t: "Aufteilung der Leistung" not in t),
    ("and no §35a claim to an Austrian customer", lambda t: "35a" not in t),
    ("§13b reverse-charge note present",         lambda t: "13b" in t),
    ("prior Abschläge deducted",                 lambda t: "Abschlagszahlungen" in t),
    ("remaining balance shown",                  lambda t: "Restbetrag" in t),
    ("amount due = 3083 − 1200",                 lambda t: "1.883,00" in t),
    ("IBAN present",                             lambda t: "AT611904300234573201" in t),
    ("GiroCode rendered",                        lambda t: "QR-Code" in t),
]


def main() -> int:
    from pypdf import PdfReader
    pdf = render_invoice_pdf(INVOICE)
    text = "\n".join(p.extract_text() for p in PdfReader(BytesIO(pdf)).pages)
    fails = []
    for name, fn in CHECKS:
        ok = fn(text)
        print(("  ok   " if ok else "  FAIL ") + name)
        if not ok:
            fails.append(name)

    # § 35a is gated on who is reading the invoice. `is_35a_eligible` had the
    # rule right and no caller, so the claim went onto every invoice with an
    # hour of labour on it — telling an Austrian household about a German
    # deduction it cannot take, and a German GmbH about one it cannot use.
    print()
    for country, ctype, expected, who in [
        ("DE", "private",  True,  "a German private customer"),
        ("DE", "business", False, "a German business"),
        ("AT", "private",  False, "an Austrian private customer"),
        ("AT", "business", False, "an Austrian business"),
    ]:
        inv = {**INVOICE,
               "customer_snapshot": {**INVOICE["customer_snapshot"],
                                     "country": country, "type": ctype}}
        txt = "\n".join(p.extract_text()
                        for p in PdfReader(BytesIO(render_invoice_pdf(inv))).pages)
        for ok, name in (
            (("35a" in txt) is expected,
             f"§35a {'shown' if expected else 'not shown'} to {who}"),
            (("Aufteilung der Leistung" in txt) is expected,
             f"and the split {'printed' if expected else 'left out'} for {who}"),
        ):
            print(("  ok   " if ok else "  FAIL ") + name)
            if not ok:
                fails.append(name)

    # A malformed IBAN must omit the QR rather than print a dead one that
    # scans to nothing — the customer would believe they had paid.
    bad = {**INVOICE, "pro_snapshot": {**INVOICE["pro_snapshot"], "bank_iban": "AT00INVALID"}}
    t2 = "\n".join(p.extract_text() for p in PdfReader(BytesIO(render_invoice_pdf(bad))).pages)
    ok = "QR-Code" not in t2 and "AT00INVALID" in t2
    print(("  ok   " if ok else "  FAIL ") + "invalid IBAN: QR omitted, bank details still shown")
    if not ok:
        fails.append("invalid IBAN handling")

    # The pytest-style checks below, so the script run covers them too.
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("  ok   " + name)
            except AssertionError as exc:
                print("  FAIL " + name + (f": {exc}" if str(exc) else ""))
                fails.append(name)

    print("\n" + ("ALL PASS" if not fails else f"{len(fails)} FAILURE(S)"))
    return 1 if fails else 0


# ── Document discount: the per-rate rows must add up to the totals ────────
from services.invoice_pdf import totals_rows  # noqa: E402


def _discounted_invoice(sign=1):
    """The case found live as RG-2026-0003: 100 net at 10 %, 600 net at 20 %,
    10 % document discount → net 630, VAT 117, gross 747."""
    s = D(sign)
    lines = [
        {"vat_rate": D("10"), "net_amount": s * D("100.00"), "vat_amount": s * D("10.00")},
        {"vat_rate": D("20"), "net_amount": s * D("600.00"), "vat_amount": s * D("120.00")},
    ]
    inv = {"discount_pct": D("10"), "net_total": s * D("630.00"),
           "vat_total": s * D("117.00"), "gross_total": s * D("747.00")}
    return inv, lines


def test_discount_rows_explain_the_gap():
    inv, lines = _discounted_invoice()
    rows = totals_rows(inv, lines)
    assert rows[0] == ["Zwischensumme", "700,00 €"]
    assert rows[1] == ["Rabatt 10 %", "-70,00 €"]
    assert rows[2] == ["Nettobetrag", "630,00 €"]


def test_vat_per_rate_uses_discounted_bases():
    inv, lines = _discounted_invoice()
    rows = dict(totals_rows(inv, lines))
    assert rows["zzgl. 10 % USt auf 90,00 €"] == "9,00 €"
    assert rows["zzgl. 20 % USt auf 540,00 €"] == "108,00 €"
    # 9 + 108 = 117, the invoice's own VAT total; before the fix the rows
    # said 10 + 120 = 130.
    assert rows["Gesamtbetrag (brutto)"] == "747,00 €"


def test_storno_mirrors_the_discounted_breakdown():
    inv, lines = _discounted_invoice(sign=-1)
    rows = dict(totals_rows(inv, lines))
    assert rows["Rabatt 10 %"] == "70,00 €"
    assert rows["zzgl. 20 % USt auf -540,00 €"] == "-108,00 €"


def test_no_discount_prints_no_discount_rows():
    inv, lines = _discounted_invoice()
    inv = {**inv, "discount_pct": D("0"), "net_total": D("700.00"),
           "vat_total": D("130.00"), "gross_total": D("830.00")}
    rows = totals_rows(inv, lines)
    assert rows[0] == ["Nettobetrag", "700,00 €"]
    assert ["zzgl. 10 % USt auf 100,00 €", "10,00 €"] in rows


def test_rates_print_without_trailing_zeros():
    # numeric(5,2) columns arrive as Decimal("10.00"); the row must read 10%.
    inv, lines = _discounted_invoice()
    lines = [{**l, "vat_rate": D(str(l["vat_rate"])) + D("0.00")} for l in lines]
    rows = dict(totals_rows({**inv, "discount_pct": D("10.00")}, lines))
    assert "Rabatt 10 %" in rows
    assert "zzgl. 10 % USt auf 90,00 €" in rows


def test_quantities_print_in_german_format():
    from services.invoice_pdf import _qty
    assert _qty(D("10.000")) == "10"
    assert _qty(D("1.000")) == "1"
    assert _qty(D("2.500")) == "2,50"
    assert _qty(D("1250")) == "1.250"
    # "7.500 h" read as seven thousand five hundred hours.
    assert _qty(D("7.500")) == "7,50"
    assert _qty(D("0.125")) == "0,125"


def test_units_print_in_german():
    from services.units import label_de, uncefact_code
    assert label_de("pcs") == "Stk" and label_de("h") == "Std."
    assert label_de("m2") == "m²" and label_de("psch") == "pauschal"
    assert label_de("Eimer") == "Eimer"
    assert uncefact_code("h") == "HUR" and uncefact_code("Eimer") == "C62"


def test_rendered_lines_use_german_units_and_wrap():
    inv = {**INVOICE, "lines": [
        {"description": "Malerarbeiten " + "sehr lange Beschreibung " * 8,
         "qty": D("7.500"), "unit": "h", "unit_price": D("60.00"),
         "discount_pct": D("10"), "vat_rate": D("20"), "net_amount": D("405.00"),
         "vat_amount": D("81.00"), "kind": "labor"},
        {"description": "Anfahrt", "qty": D("1"), "unit": "pcs",
         "unit_price": D("35.00"), "vat_rate": D("20"), "net_amount": D("35.00"),
         "vat_amount": D("7.00"), "kind": "travel"}]}
    t = _text(inv)
    assert "7,50" in t and "Std." in t and "7.500" not in t
    assert "Stk" in t and "pcs" not in t
    assert "abzgl. 10 % Rabatt" in t


def test_latin_extended_names_survive():
    inv = {**INVOICE, "customer_snapshot": {**INVOICE["customer_snapshot"],
                                            "name": "Dragan Kovačević"}}
    assert "Kovačević" in _text(inv)


def test_line_discount_is_named_on_the_position():
    from services.invoice_pdf import _position
    assert _position({"description": "Malerarbeiten", "discount_pct": D("15.00")}) \
        == "Malerarbeiten\nabzgl. 15 % Rabatt"
    assert _position({"description": "Farbe", "discount_pct": D("0")}) == "Farbe"



def _text(inv):
    from pypdf import PdfReader
    return "\n".join(p.extract_text() for p in PdfReader(BytesIO(render_invoice_pdf(inv))).pages)


def test_retention_notice_only_for_german_households():
    """§ 14 Abs. 4 Nr. 9 UStG: a DE invoice to a private recipient for work
    on a property must say the recipient has to keep it for two years."""
    for country, ctype, expected in [("DE", "private", True), ("DE", "business", False),
                                     ("AT", "private", False)]:
        inv = {**INVOICE, "invoice_country": country, "type": "standard",
               "customer_snapshot": {**INVOICE["customer_snapshot"], "type": ctype}}
        txt = _text(inv)
        assert ("aufzubewahren" in txt) is expected, (country, ctype)
    storno = {**INVOICE, "invoice_country": "DE", "type": "storno",
              "customer_snapshot": {**INVOICE["customer_snapshot"], "type": "private"}}
    assert "aufzubewahren" not in _text(storno)


def test_both_tax_numbers_print_when_both_are_set():
    pro = {**INVOICE["pro_snapshot"], "vat_id": "DE123456789", "tax_number": "12/345/67890"}
    txt = _text({**INVOICE, "invoice_country": "DE", "pro_snapshot": pro})
    assert "USt-IdNr.: DE123456789" in txt and "Steuernummer: 12/345/67890" in txt


def _schluss_with_abschlaege():
    from services.invoice_pdf import deduction_rows
    inv = {
        "type": "schluss", "gross_total": D("2900.00"), "discount_pct": D("0"),
        "prior_payments_gross": D("1190.00"),
        "prior_abschlaege": [
            {"invoice_number": "RG-2026-0018", "issue_date": "2026-11-02",
             "net": "600.00", "vat": "90.00", "gross": "690.00",
             "rates": [{"vat_rate": "10.00", "net": "300.00", "vat": "30.00"},
                       {"vat_rate": "20.00", "net": "300.00", "vat": "60.00"}]},
            {"invoice_number": "RG-2026-0019", "issue_date": "2026-11-20",
             "net": "434.78", "vat": "65.22", "gross": "500.00",
             "rates": [{"vat_rate": "10.00", "net": "217.39", "vat": "21.74"},
                       {"vat_rate": "20.00", "net": "217.39", "vat": "43.48"}]},
        ],
        "lines": [
            {"vat_rate": D("20"), "net_amount": D("1000.00"), "vat_amount": D("200.00")},
            {"vat_rate": D("10"), "net_amount": D("1000.00"), "vat_amount": D("100.00")},
            {"vat_rate": D("20"), "net_amount": D("500.00"), "vat_amount": D("100.00")},
        ],
    }
    return deduction_rows(inv)


def test_schluss_deducts_each_abschlag_with_its_vat():
    rows = _schluss_with_abschlaege()
    text = "\n".join(" | ".join(r) for r in rows)
    # Each Abschlag by number and date, with its own net and tax per rate.
    assert "abzüglich Abschlagsrechnung RG-2026-0018 vom 02.11.2026 | -690,00 €" in text
    assert "abzüglich Abschlagsrechnung RG-2026-0019 vom 20.11.2026 | -500,00 €" in text
    assert "darin netto 217,39 € zzgl. 20 % USt 43,48 €" in text
    # What is left, per rate, adds up to the amount payable.
    assert "verbleibende 20 % USt auf 982,61 € | 196,52 €" in text
    assert "verbleibende 10 % USt auf 482,61 € | 48,26 €" in text
    assert "Restbetrag netto | 1.465,22 €" in text
    assert rows[-1] == ["Restbetrag (zahlbar)", "1.710,00 €"]
    assert D("1465.22") + D("196.52") + D("48.26") == D("1710.00")


def test_schluss_without_stored_split_keeps_the_lump_line():
    from services.invoice_pdf import deduction_rows
    rows = deduction_rows({"gross_total": D("3083.00"), "prior_payments_gross": D("1200.00")})
    assert rows == [["abzüglich bisheriger Abschlagszahlungen", "-1.200,00 €"],
                    ["Restbetrag", "1.883,00 €"]]


if __name__ == "__main__":
    raise SystemExit(main())


# ── § 35a: gross labour, "other" outside the claim, only with a recipient ──
def _pdf_text(inv):
    from pypdf import PdfReader
    return "\n".join(p.extract_text() for p in PdfReader(BytesIO(render_invoice_pdf(inv))).pages)


def _de_household(**extra):
    return {**INVOICE, "type": "standard", "prior_payments_gross": D("0"),
            "invoice_country": "DE",
            "customer_snapshot": {**INVOICE["customer_snapshot"], "country": "DE",
                                  "type": "private"},
            "lines": [
                {"description": "Arbeit", "qty": D("1"), "unit": "h", "unit_price": D("100"),
                 "vat_rate": D("19"), "net_amount": D("100.00"), "vat_amount": D("19.00"),
                 "kind": "labor"},
                {"description": "Anfahrt", "qty": D("1"), "unit": "pauschal",
                 "unit_price": D("20"), "vat_rate": D("19"), "net_amount": D("20.00"),
                 "vat_amount": D("3.80"), "kind": "travel"},
                {"description": "Fliesen", "qty": D("1"), "unit": "m²", "unit_price": D("50"),
                 "vat_rate": D("19"), "net_amount": D("50.00"), "vat_amount": D("9.50"),
                 "kind": "material"},
                {"description": "Entsorgung", "qty": D("1"), "unit": "pauschal",
                 "unit_price": D("10"), "vat_rate": D("19"), "net_amount": D("10.00"),
                 "vat_amount": D("1.90"), "kind": "other"},
            ], **extra}


def test_35a_split_is_gross_and_other_sits_with_material():
    from services.tax_rules import split_35a
    s = split_35a(_de_household()["lines"])
    assert s["deductible_gross"] == D("142.80")       # (100 + 20) × 1.19
    assert s["deductible_vat"] == D("22.80")
    assert s["other_gross"] == D("71.40")             # material + other, × 1.19
    t = _pdf_text(_de_household())
    assert "142,80" in t and "71,40" in t and "35a" in t


def test_35a_needs_a_recipient():
    t = _pdf_text(_de_household(customer_snapshot={}))
    assert "35a" not in t and "Aufteilung der Leistung" not in t


def test_35a_not_on_a_storno():
    t = _pdf_text(_de_household(type="storno"))
    assert "35a" not in t
