"""A quote's document discount is for the quote, not for a Nachtrag."""
import os
import sys
from decimal import ROUND_HALF_UP, Decimal as D

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from services.quote_model import fold_document_discount  # noqa: E402

CENT = D("0.01")


def net(l, keep=D(1)):
    n = (D(str(l["qty"])) * D(str(l["unit_price"]))
         * (1 - D(str(l.get("discount_pct") or 0)) / 100)).quantize(CENT, ROUND_HALF_UP)
    return (n * keep).quantize(CENT, ROUND_HALF_UP)


def test_every_quote_line_keeps_its_amount_to_the_cent():
    for pct in ("3", "7.5", "10", "12.35", "100"):
        keep = 1 - D(pct) / 100
        for own in ("0", "2", "7.5", "33.33"):
            for qty, price in (("1", "10000"), ("1.75", "62"), ("41.04", "1.5"), ("3.333", "1234.56")):
                l = {"description": "Arbeit", "qty": qty, "unit": "h", "unit_price": price,
                     "discount_pct": own}
                got = fold_document_discount([l], pct)[0]
                assert net(got) == net(l, keep), (pct, own, qty, price, got)
                assert D(str(got["discount_pct"])) == D(str(got["discount_pct"])).quantize(CENT)


def test_a_nachtrag_is_left_alone():
    co = {"description": "Nachtrag: Rahmen", "qty": 1, "unit_price": 100, "discount_pct": 5,
          "source_change_order_id": "x"}
    assert fold_document_discount([co], 10) == [co]


def test_two_discounts_that_do_not_fit_the_column_are_said_in_words():
    l = {"description": "Dach", "qty": 1, "unit": "psch", "unit_price": 10000, "discount_pct": "7.5"}
    got = fold_document_discount([l], 3)[0]
    assert got["unit_price"] == D("8972.50") and got["discount_pct"] == 0 and got["qty"] == 1
    assert got["description"] == "Dach (1 psch à € 10.000,00, abzüglich 10,28 % Rabatt)"
    assert l["unit_price"] == 10000  # the input is not changed
