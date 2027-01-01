"""The quantity one operation is priced at — the one implementation.

Catalogue Wave C gave three job families a second quantity on an operation,
each under its own name: elektrik `per_job` and `qty_from` (metres per
socket), Fliesen/Boden `qty_rule` (skirting from the floor area, the
Kantenprofil in the metres given) and Sanitär `qty_from` ("once" per bathroom,
the metres to the nearest pipe). They are one idea, so they are one field,
`Operation.qty_from`, read by this module and by nothing else: the estimator
(`services/estimator.py`), the generator's harness (`tools/catalogue/engine.py`),
its disposal economics, the note-claims check and the export all call
`op_qty` here, so the app and the validation cannot price an operation at two
different quantities.

`qty_from` values:

  ""              the job's quantity (every operation without the field)
  "once"          one per job, however large the job: a pressure test on a
                  riser priced per lfm, the gateway of a smart-home retrofit
  "sqrt:<k>"      k x the square root of the job's quantity, to 0.1 — a room's
                  edge in lfm from its floor area (k = 4 for a square room)
  "<key>"         the answer to the job's number question `<key>`, as an
                  absolute quantity: the m² of waterproofing, the floors a
                  riser crosses
  "each:<key>"    the job's quantity times that answer: the metres of cable
                  *per socket* on a job priced per socket
  "<rule>/100"    the job's quantity ("/100") or any rule above, in hundreds:
                  a line counted per 100 m². Mowing costs about 6 cent a m²;
                  rounded to the cent per m² it printed up to a quarter wrong

An unanswered, blank, unreadable or negative answer falls back to the
question's default — the answer every market band was checked at — and a
missing default is 0. The result is never negative.

Pure arithmetic with no imports from the app, so that the generator under
`tools/catalogue/` can load it without loading the estimator.
"""
from __future__ import annotations

import math
from typing import Any, Callable, Optional

ONCE = "once"
SQRT = "sqrt:"
EACH = "each:"
PER_100 = "/100"
UNIT_100 = "100 m²"


def split_hundred(rule: Optional[str]) -> tuple[str, bool]:
    """(the rule without "/100", whether it had it)."""
    rule = rule or ""
    return (rule[:-len(PER_100)], True) if rule.endswith(PER_100) else (rule, False)


def _float(val: Any) -> Optional[float]:
    if isinstance(val, bool) or val is None:
        return None
    try:
        v = float(val)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def source_question(rule: Optional[str]) -> Optional[str]:
    """The number question a `qty_from` value reads, or None."""
    rule, _ = split_hundred(rule)
    if not rule or rule == ONCE or rule.startswith(SQRT):
        return None
    return rule[len(EACH):] if rule.startswith(EACH) else rule


def op_qty(rule: Optional[str], qty: float, answer: Any = None, default: Any = None,
           parse: Callable[[Any], Optional[float]] = _float) -> float:
    """The quantity an operation with `qty_from = rule` is priced at.

    `answer` and `default` are the given answer and the default of the
    question the rule names (`source_question`); `parse` turns a posted answer
    into a number (the estimator passes its German-aware `parse_number`).
    """
    rule, hundred = split_hundred(rule)
    if hundred:
        return op_qty(rule, qty, answer, default, parse) / 100
    if not rule:
        return qty
    if rule == ONCE:
        return 1.0
    if rule.startswith(SQRT):
        return round(float(rule[len(SQRT):]) * max(qty, 0.0) ** 0.5, 1)
    v = parse(answer)
    if v is None or v < 0:
        v = parse(default)
    v = max(v or 0.0, 0.0)
    return qty * v if rule.startswith(EACH) else v


def rule_problem(rule: Optional[str], question: Any) -> Optional[str]:
    """Why `rule` cannot be priced on this job, or None.

    `question` is the job's question `source_question(rule)` names (None when
    the job has none, or when the rule names no question). One rule for every
    family: the source is a number question that is not the job's own
    quantity, with a numeric default of 0 or more. A default of 0 means the
    position is not in the band price until a number is given (the tiler's
    Kantenprofil, Bohrungen); a positive one means it is (the metres to a
    wallbox). What is ruled out is a source with no numeric default — an
    operation priced at nothing until somebody types a figure the band was
    never checked at.
    """
    rule, _ = split_hundred(rule)
    if not rule or rule == ONCE:
        return None
    if rule.startswith(SQRT):
        k = _float(rule[len(SQRT):])
        return None if k is not None and k > 0 else f"bad factor in {rule!r}"
    key = source_question(rule)
    get = (question.get if isinstance(question, dict)
           else (lambda a, d=None: getattr(question, a, d)))
    if question is None or get("type") != "number":
        return f"qty_from {rule!r}: {key!r} is not a number question of the job"
    if get("affects") == "qty":
        return (f"qty_from {rule!r}: {key!r} is the job's quantity; a second "
                f"quantity must be its own question (affects='variant')")
    d = _float(get("default"))
    if d is None or d < 0:
        return f"qty_from {rule!r}: {key!r} has no numeric default of 0 or more"
    return None
