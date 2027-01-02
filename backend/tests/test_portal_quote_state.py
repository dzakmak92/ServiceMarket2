"""What the customer link says about a quote without VAT.

Runs under pytest and as a script.
"""
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from repositories.quotes import vat_note  # noqa: E402


def _q(vat, *treatments):
    return {"vat_total": vat, "lines": [{"tax_treatment": t} for t in treatments]}


def test_small_business_note_follows_the_country():
    q = _q(Decimal("0.00"), "kleinunternehmer", "kleinunternehmer")
    assert "§ 6 Abs. 1 Z 27 UStG" in vat_note(q, "AT")
    assert "§ 19 UStG" in vat_note(q, "DE")
    assert vat_note(q, None) == vat_note(q, "AT")


def test_reverse_charge_has_its_own_sentence():
    assert "§ 19 Abs. 1a UStG" in vat_note(_q(0, "reverse_charge_13b"), "AT")


def test_no_note_with_vat_or_without_a_reason():
    assert vat_note(_q(Decimal("20.00"), "standard"), "AT") == ""
    assert vat_note(_q(0, "standard"), "AT") == ""
    assert vat_note({"vat_total": None, "lines": None}, "AT") == ""


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
