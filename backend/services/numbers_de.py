"""Figures inside sentences a customer reads: "3,5", "€ 1.047,35"."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional


def de_num(v: Any, places: Optional[int] = None) -> str:
    """3.5 → "3,5"; with `places`, always that many: 47.35 → "47,35".
    Without, up to three places, as the quantity columns keep them."""
    d = Decimal(str(v or 0)).quantize(Decimal(1).scaleb(-(3 if places is None else places)), ROUND_HALF_UP)
    s = f"{d:,f}"
    if places is None and "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.replace(",", "X").replace(".", ",").replace("X", ".")
