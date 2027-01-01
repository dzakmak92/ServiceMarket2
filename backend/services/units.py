"""Units of measure: the German label a customer reads, and the UN/ECE code an
e-invoice needs.

`unit` is free text on every line. The code paths that create lines default it
to the internal code "pcs", the catalogue writes "Stk", "m2", "lfm", "psch",
and a pro can type anything. The PDFs printed the raw value, so a German
invoice said "pcs" and "m2". Mapping happens at render time — the stored line
stays exactly as issued — and anything not recognised prints as typed.
"""
from __future__ import annotations

# lower-cased spelling -> (German label, UN/ECE Recommendation 20 code)
_UNITS: dict[str, tuple[str, str]] = {}


def _add(label: str, code: str, *spellings: str) -> None:
    for s in spellings:
        _UNITS[s.lower()] = (label, code)


_add("Stk", "H87", "pcs", "pc", "piece", "pieces", "stk", "stk.", "stück", "stueck",
     "unit", "einheit", "ea")
_add("Std.", "HUR", "h", "hr", "hrs", "hour", "hours", "std", "std.", "stunde", "stunden")
_add("Min.", "MIN", "min", "minute", "minuten")
_add("Tag", "DAY", "day", "days", "tag", "tage", "d")
_add("Woche", "WEE", "week", "woche")
_add("Monat", "MON", "month", "monat")
_add("Jahr", "ANN", "year", "jahr")
_add("m²", "MTK", "m2", "m²", "qm", "sqm")
# Rec. 20 "ARE": 100 m². Lines whose price per m² is a few cent.
_add("100 m²", "ARE", "100 m²", "100 m2", "100m2")
_add("m³", "MTQ", "m3", "m³", "cbm")
_add("m", "MTR", "m", "meter")
_add("lfm", "MTR", "lfm", "lfm.", "lm")
_add("km", "KMT", "km")
_add("kg", "KGM", "kg")
_add("t", "TNE", "t", "to")
_add("l", "LTR", "l", "liter", "litre")
_add("pauschal", "LS", "psch", "psch.", "pausch", "pausch.", "pauschal", "flat", "lump")
_add("kWp", "KWT", "kwp")
_add("kWh", "KWH", "kwh")
_add("Satz", "SET", "set", "satz")
_add("Paar", "PR", "pair", "paar")


def label_de(unit: object) -> str:
    """The unit as a German invoice prints it; unknown text unchanged."""
    raw = str(unit or "").strip()
    hit = _UNITS.get(raw.lower())
    return hit[0] if hit else raw


def uncefact_code(unit: object) -> str:
    """UN/ECE Rec. 20 code for an e-invoice. "C62" ("one") is the code the
    EN 16931 guidance names for a count with no better unit, so free text
    like "Eimer" still yields a valid document."""
    hit = _UNITS.get(str(unit or "").strip().lower())
    return hit[1] if hit else "C62"
