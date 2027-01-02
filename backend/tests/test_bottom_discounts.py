"""The line discounts as one "Rabatt" row on the quote and the invoice."""
from decimal import Decimal as D

from services import invoice_pdf, quote_pdf
from services.quote_model import bottom_discounts


def ln(price, pct=0, qty=1, **kw):
    net = (D(str(price)) * qty * (1 - D(str(pct)) / 100)).quantize(D("0.01"))
    return {"description": "x", "qty": qty, "unit_price": price, "discount_pct": pct,
            "net_amount": net, "vat_amount": (net * D("0.2")).quantize(D("0.01")),
            "vat_rate": 20, "is_selected": True, **kw}


def doc(lines, pct=0):
    keep = 1 - D(str(pct)) / 100
    net = (sum(l["net_amount"] for l in lines) * keep).quantize(D("0.01"))
    vat = (sum(l["vat_amount"] for l in lines) * keep).quantize(D("0.01"))
    return {"discount_pct": pct, "net_total": net, "vat_total": vat, "gross_total": net + vat}


def test_euros_are_one_row_on_both_documents():
    ls = [ln(640, "4.74"), ln(420, "4.68"), ln(50)]
    for rows in (quote_pdf.totals_rows(doc(ls), ls), invoice_pdf.totals_rows(doc(ls), ls)):
        assert rows[:3] == [["Zwischensumme", "1.110,00 €"], ["Rabatt", "-50,00 €"],
                            ["Nettobetrag", "1.060,00 €"]]
    assert all("Rabatt" not in invoice_pdf._position(l, ls) for l in ls)


def test_a_shared_percentage_is_named_only_when_it_is_on_every_line():
    ls = [ln(640, 5), ln(420, 5)]
    assert quote_pdf.totals_rows(doc(ls), ls)[1] == ["Rabatt 5 %", "-53,00 €"]
    ls.append(ln(50))
    assert quote_pdf.totals_rows(doc(ls), ls)[1] == ["Rabatt", "-53,00 €"]


def test_one_position_reduced_keeps_its_note():
    ls = [ln(640, 10), ln(420)]
    assert bottom_discounts(ls)["full"] == {}
    assert quote_pdf.totals_rows(doc(ls), ls)[0][0] == "Nettobetrag"
    assert "abzgl. 10 % Rabatt" in invoice_pdf._position(ls[0], ls)


def test_with_the_quotes_own_discount_both_rows_add_up():
    ls = [ln(640, "4.74"), ln(420, "4.68")]
    for rows in (quote_pdf.totals_rows(doc(ls, 10), ls), invoice_pdf.totals_rows(doc(ls, 10), ls)):
        assert rows[:4] == [["Zwischensumme", "1.060,00 €"], ["Rabatt", "-50,00 €"],
                            ["Rabatt 10 %", "-101,00 €"], ["Nettobetrag", "909,00 €"]]


def test_a_storno_gives_the_discount_back():
    ls = [ln(-640, "4.74"), ln(-420, "4.68")]
    rows = invoice_pdf.totals_rows(doc(ls), ls)
    assert rows[:3] == [["Zwischensumme", "-1.060,00 €"], ["Rabatt", "50,00 €"],
                        ["Nettobetrag", "-1.010,00 €"]]


def test_an_option_not_chosen_is_not_in_it():
    ls = [ln(640, 5), ln(420, 5, is_optional=True, is_selected=False)]
    assert bottom_discounts(ls)["off"] == D("32.00")
    assert id(ls[1]) not in bottom_discounts(ls)["full"]
