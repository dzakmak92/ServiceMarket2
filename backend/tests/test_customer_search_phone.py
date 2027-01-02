"""Finding a customer by the phone number as people type it."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services.phone import search_pattern  # noqa: E402

STORED = ["+43 732 500137", "0732 500137", "0043 732/500 137", "+43 (0) 732 500137", "0732500137"]


def hits(q, stored):
    p = search_pattern(q)
    return bool(p and re.search(p, re.sub(r"\D", "", stored)))


@pytest.mark.parametrize("q", ["0732 500137", "0732500137", "+43 732 500137", "0043732500137",
                               "+43 (0)732 5001", "0732", "0732/50", "500137"])
@pytest.mark.parametrize("stored", STORED)
def test_every_spelling_finds_every_spelling(q, stored):
    assert hits(q, stored)


@pytest.mark.parametrize("q", ["0662 500137", "+49 732 99", "00", "0", "", "Gruber", "Linz 4020", "4060"])
def test_no_false_hits(q):
    assert not hits(q, "+43 732 500137")


def test_german_number():
    assert hits("0151 2345678", "+49 151 2345678") and hits("+49 151 234", "0151 2345678")
