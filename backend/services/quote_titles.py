"""Titel grouping for multi-trade quotes (E23, catalogue findings eng-13 / jrn-03).

A quote built from several trades printed as one flat ARBEIT / MATERIAL list:
painting, tiling, WC and socket labour as positions 1-17, their materials as
18-23 on page 2. A Meister writes a Leistungsverzeichnis by Titel — 1
Malerarbeiten, 2 Fliesenarbeiten — with a subtotal per Titel and OZ numbers
(1.1, 1.2, 2.1 …). Every estimator line now carries its catalogue `job_key`
and `trade` (migration 085), and this groups by the trade.

Only a quote with lines of two or more trades is grouped. A single-trade quote
and a quote written by hand (no line knows its trade) render exactly as before.
A line without a trade — a line typed into an estimator quote, or a
pre-085 line the backfill could not attribute — belongs to the Titel of the
line above it (or, at the top, the one below): that is where the pro put it.

`frontend/src/utils/quoteTitles.js` applies the same rule to the quote editor
and the customer portal.
"""
from __future__ import annotations

from typing import Any, Optional

# The heading a Leistungsverzeichnis uses for each Gewerk. The PDF is German
# throughout; the app translates these by trade key (qt_title_<trade>).
TITLE_LABELS_DE = {
    "maler": "Malerarbeiten",
    "fliesen": "Fliesenarbeiten",
    "elektrik": "Elektroarbeiten",
    "sanitaer": "Sanitärarbeiten",
    "garten": "Gartenarbeiten",
    "montage": "Montagearbeiten",
    "reinigung": "Reinigungsarbeiten",
    "boden": "Bodenbelagsarbeiten",
    "fenster": "Fensterarbeiten",
    "dach": "Dacharbeiten",
    "heizung": "Heizungsarbeiten",
    # On the picker since Wave D newbuild (merge).
    "trockenbau": "Trockenbauarbeiten",
    "maurer": "Maurerarbeiten",
    "abriss": "Abbrucharbeiten",
    "tischler": "Tischlerarbeiten",
    "umzug": "Umzugs- und Räumungsarbeiten",
    # On the picker since Wave E (merge).
    "geruest": "Gerüstarbeiten",
    "solar": "Photovoltaikanlage",
    "gutachter": "Gutachterleistungen",
}


def title_label(trade: str) -> str:
    """The Titel heading; a trade without an LV heading prints its name."""
    if trade in TITLE_LABELS_DE:
        return TITLE_LABELS_DE[trade]
    return trade.replace("_", " ").title()


def _trade_of(line: dict) -> Optional[str]:
    t = line.get("trade")
    return str(t) if t else None


def group(lines: list[dict]) -> Optional[list[dict[str, Any]]]:
    """`lines` (in document order) as Titel groups, or None to render flat.

    Returns `[{"n": 1, "trade": "maler", "label": "Malerarbeiten",
    "lines": [...]}, ...]` in order of each trade's first line; the lines of a
    Titel keep their document order. None when fewer than two trades are on
    the quote.
    """
    if not lines:
        return None
    trades = [_trade_of(ln) for ln in lines]
    known = [t for t in trades if t]
    if len(set(known)) < 2:
        return None
    # Fill forward, then the leading gap backward.
    filled: list[Optional[str]] = []
    last: Optional[str] = None
    for t in trades:
        last = t or last
        filled.append(last)
    first = next(t for t in trades if t)
    filled = [t or first for t in filled]

    out: list[dict[str, Any]] = []
    index: dict[str, dict] = {}
    for ln, t in zip(lines, filled):
        g = index.get(t)
        if g is None:
            g = {"n": len(out) + 1, "trade": t, "label": title_label(t), "lines": []}
            index[t] = g
            out.append(g)
        g["lines"].append(ln)
    return out


def oz(title_n: int, i: int) -> str:
    """Ordnungszahl: Titel 2, third position -> "2.3"."""
    return f"{title_n}.{i}"
