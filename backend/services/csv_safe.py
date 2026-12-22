"""CSV cells that a spreadsheet will not run as formulas.

Excel and LibreOffice treat a cell starting with = + - @ (or a tab or
carriage return before one) as a formula. Customer and supplier names come
from forms anyone can fill in — a customer named `=HYPERLINK(...)` turned
the pro's or the accountant's export into a link they might click. Such
cells get a leading apostrophe (OWASP's advice), which the spreadsheet shows
as plain text.

Plain numbers are left alone, so a Storno's "-120,00" still imports as a
number.
"""
from __future__ import annotations

import re
from typing import Any

_TRIGGERS = ("=", "+", "-", "@", "\t", "\r")
_NUMBER = re.compile(r"^[+-]?\d[\d.,]*$")


def cell(v: Any) -> Any:
    if not isinstance(v, str) or not v or not v.startswith(_TRIGGERS):
        return v
    if _NUMBER.match(v):
        return v
    return "'" + v


def row(values) -> list:
    return [cell(v) for v in values]
