"""Das Aufmaß einer Position: Räume mit Länge, Breite, Höhe und Öffnungen.

Wave E P01 (calc_tool-03). Eine Position im Rechner hatte nur eine Menge, und
die Leisten- und Fugenmeter rechnet der Katalog aus ihr unter der Annahme
eines einzigen quadratischen Raums (`qty_from = "sqrt:4"`): 60 m² Boden
ergeben 31,0 lfm Sockelleiste, drei Räume zu je 20 m² aber 53,7 lfm. Das
Aufmaß sammelt die Räume, rechnet daraus die Menge der Position (Boden,
Decke, Wand netto oder Umfang) und den Umfang für die Leisten und Fugen, und
wird als Aufmaßblatt an das Angebot angehängt.

Die Rechnung steht zweimal, hier und in
`frontend/src/pages/pro/estimateCardLogic.js` (`aufmassTotals`); der Test
dort vergleicht beide auf denselben Eingaben, damit die Menge, die die Karte
schreibt, die Menge ist, die das Aufmaßblatt druckt.

Abzug von Öffnungen (VOB/C, Einzelgröße, "über" wird abgezogen, "bis" wird
übermessen), nach https://www.bauprofessor.de/aufmassregeln-nach-vob-c/
(Stand 27.09.2023, gelesen 24.12.2026):
  DIN 18363 Maler- und Lackierarbeiten, DIN 18366 Tapezierarbeiten:
      Öffnungen und Nischen über 2,50 m² abziehen, bis 2,50 m² übermessen.
  DIN 18352 Fliesen- und Plattenarbeiten:
      Aussparungen über 0,1 m² abziehen, bis 0,1 m² übermessen.
Für die anderen Gewerke nennt die Seite keine Grenze; dort zieht das Aufmaß
jede Öffnung ab, und der Betrieb kann die Grenze selbst setzen.

Reine Arithmetik, ohne Importe aus der App.
"""
from __future__ import annotations

import math
from typing import Any, Optional

# Abzugsgrenze je Gewerk in m² (Quelle oben).
DEDUCT_OVER = {"maler": 2.5, "fliesen": 0.1}

BASES = ("boden", "decke", "wand", "umfang")
BASIS_UNIT = {"boden": "m2", "decke": "m2", "wand": "m2", "umfang": "lfm"}
OPENING_KINDS = ("tuer", "fenster", "sonstige")


def threshold_for(trade: Optional[str]) -> float:
    """Die Abzugsgrenze des Gewerks, 0 (jede Öffnung abziehen) ohne Quelle."""
    return DEDUCT_OVER.get(trade or "", 0.0)


def _num(v: Any) -> float:
    if v is None or isinstance(v, bool):
        return 0.0
    try:
        x = float(str(v).replace(",", ".")) if isinstance(v, str) else float(v)
    except (TypeError, ValueError):
        return 0.0
    return x if math.isfinite(x) and x > 0 else 0.0


def round_to(x: float, places: int) -> float:
    """Kaufmännisch gerundet, wie `roundTo` im Rechner (gleiches Ergebnis in
    JavaScript und Python, auch bei ,5)."""
    f = 10 ** places
    return math.floor(x * f + 0.5 + 1e-9) / f


def row_totals(row: dict, threshold: float) -> dict:
    """Ein Raum: Boden, Umfang, Wand brutto, Abzug, Wand netto, Kante."""
    l, b, h = _num(row.get("l")), _num(row.get("b")), _num(row.get("h"))
    area = _num(row.get("area"))
    square = False
    if l and b:
        floor = l * b
        perim = 2 * (l + b)
    elif area:
        # Nur die Fläche bekannt: als quadratischer Raum gerechnet, wie der
        # Katalog es ohne Aufmaß tut (sqrt:4) — aber je Raum.
        floor = area
        perim = 4 * math.sqrt(area)
        square = True
    else:
        floor = perim = 0.0
    wall = perim * h
    deducted = 0.0
    doors = 0.0
    for op in row.get("openings") or []:
        ob, oh = _num(op.get("b")), _num(op.get("h"))
        n = int(_num(op.get("n")) or 1)
        if ob * oh > threshold:
            deducted += n * ob * oh
        if (op.get("kind") or "") == "tuer":
            doors += n * ob
    return {"floor": floor, "perimeter": perim, "edge": max(perim - doors, 0.0),
            "wall_gross": wall, "deducted": min(deducted, wall),
            "wall_net": max(wall - deducted, 0.0), "square": square}


def totals(aufmass: dict, trade: Optional[str] = None) -> dict:
    """Die Summen des Aufmaßes und die Menge, die es der Position gibt.

    `aufmass` ist `{"basis", "threshold", "rows": [...]}`. Ohne eigene
    Grenze gilt die des Gewerks. Gerundet wird die Summe, nicht jeder Raum:
    m² auf 0,01, Meter auf 0,1 (wie `op_quantity` die Kante rundet).
    """
    basis = aufmass.get("basis") if aufmass.get("basis") in BASES else "boden"
    thr = aufmass.get("threshold")
    thr = threshold_for(trade) if thr is None else max(_num(thr), 0.0)
    rows = [row_totals(r, thr) for r in aufmass.get("rows") or []]
    s = {k: sum(r[k] for r in rows) for k in
         ("floor", "perimeter", "edge", "wall_gross", "deducted", "wall_net")}
    out = {
        "basis": basis, "threshold": thr, "rows": rows,
        "floor": round_to(s["floor"], 2), "ceiling": round_to(s["floor"], 2),
        "perimeter": round_to(s["perimeter"], 1), "edge": round_to(s["edge"], 1),
        "wall_gross": round_to(s["wall_gross"], 2), "deducted": round_to(s["deducted"], 2),
        "wall_net": round_to(s["wall_net"], 2),
    }
    out["qty"] = {"boden": out["floor"], "decke": out["ceiling"],
                  "wand": out["wall_net"], "umfang": out["edge"]}[basis]
    out["unit"] = BASIS_UNIT[basis]
    return out
