"""Exported CSV cells never start a spreadsheet formula."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services.csv_safe import cell, row  # noqa: E402


def test_formula_triggers_are_neutralised():
    for v in ('=HYPERLINK("http://x","y")', "+43 660 123", "@SUM(A1)", "-cmd", "\t=1", "\r=1"):
        assert cell(v).startswith("'"), v


def test_numbers_and_plain_text_pass_through():
    assert cell("-12,50") == "-12,50"       # a Storno amount stays a number
    assert cell("+5") == "+5"
    assert cell("Müller GmbH") == "Müller GmbH"
    assert row([None, 5, "", "=1"]) == [None, 5, "", "'=1"]
