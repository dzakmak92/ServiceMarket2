"""EÜR income is netted per payment by the invoice it pays (no database).

The year's overall net/gross ratio was applied to every euro received, so a
20 % invoice paid in a year that also billed 10 % work was netted at neither
rate, and issuing or cancelling an unrelated invoice moved last month's
income. See repositories/tax.py income_from_payments.
"""
from __future__ import annotations

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from repositories.tax import income_from_payments  # noqa: E402

Y0, Y1 = date(2026, 1, 1), date(2027, 1, 1)


def pay(inv, amount, due_net, due_gross, on=date(2026, 5, 1)):
    return {"invoice_id": inv, "amount": Decimal(str(amount)), "paid_on": on,
            "due_net": Decimal(str(due_net)), "due_gross": Decimal(str(due_gross))}


def test_each_payment_netted_by_its_own_invoice():
    # 1.000 net at 20 % paid in full; another invoice at 10 % in the same
    # year must not change it. The old ratio gave 1.034,48 here.
    g, n = income_from_payments([pay("a", 1200, 1000, 1200)], Y0, Y1)
    assert (g, n) == (Decimal("1200"), Decimal("1000.00"))


def test_part_payments_add_up_to_the_invoice_net_to_the_cent():
    # 100 at 20 % + 33,33 at 10 %: gross 156,66, net 133,33. Two halves
    # rounded separately would give 133,34.
    p = [pay("m", "78.33", "133.33", "156.66"), pay("m", "78.33", "133.33", "156.66")]
    g, n = income_from_payments(p, Y0, Y1)
    assert g == Decimal("156.66") and n == Decimal("133.33")


def test_schluss_is_netted_on_its_restbetrag():
    # Abschlag 300 + 60 paid; Schluss 1.000 net / 1.200 gross deducts it and
    # asks for 840 of which 700 net.
    p = [pay("ab", 360, 300, 360), pay("sl", 840, 700, 840)]
    g, n = income_from_payments(p, Y0, Y1)
    assert g == Decimal("1200") and n == Decimal("1000.00")


def test_kleinunternehmer_and_reverse_charge_have_no_vat_in_them():
    g, n = income_from_payments([pay("k", 450, 450, 450)], Y0, Y1)
    assert g == n == Decimal("450")


def test_refund_takes_back_what_was_counted():
    p = [pay("c", 1200, 1000, 1200, date(2026, 3, 1)),
         pay("c", -1200, 1000, 1200, date(2026, 4, 1))]
    assert income_from_payments(p, Y0, Y1) == (Decimal("0"), Decimal("0.00"))


def test_refund_in_the_next_year_is_that_year_s_negative_income():
    p = [pay("c", 1200, 1000, 1200, date(2026, 12, 20)),
         pay("c", -600, 1000, 1200, date(2027, 1, 10))]
    assert income_from_payments(p, Y0, Y1) == (Decimal("1200"), Decimal("1000.00"))
    assert income_from_payments(p, Y1, date(2028, 1, 1)) == (Decimal("-600"), Decimal("-500.00"))


def test_earlier_years_payments_set_the_running_total_only():
    # 78,33 paid last year, 78,33 this year: this year gets the remainder of
    # the invoice's net, so the two years together equal 133,33.
    p = [pay("m", "78.33", "133.33", "156.66", date(2025, 12, 30)),
         pay("m", "78.33", "133.33", "156.66", date(2026, 1, 5))]
    _, last = income_from_payments(p, date(2025, 1, 1), Y0)
    _, this = income_from_payments(p, Y0, Y1)
    assert last + this == Decimal("133.33")
