"""Which row of an answer-keyed table an answer selects.

The catalogue keys every per-answer table by the answer's string — `uplift`,
`material_uplift`, `drops`, `drops_disposal`, `adds` and `note_if` — so a yes/no
question's rows are "True" and "False" (JSON keys are strings). The calculator
card posts JSON true/false, but `/api/estimate` takes any value: a stored
draft, a hand-built request or a caller that speaks German can send "ja",
"nein", "false" or 1. Before the Wave C merge only Fenster's answer gate read
those as yes/no; the tables matched `str(answer)`, so "false" was no row at
all and "ja" was not "True" — a customer's "nein" to a supplied part left the
part in, and their "ja" to an uplift left it out.

One reader for all of them: the estimator, the generator's harness
(`tools/catalogue/engine.py`) and the note check (`note_claims.py`) import
this module, so the three cannot read the same answer three ways.

Only a `bool` question is normalised. A choice question whose options are
literally "ja"/"nein" (elektrik's `neutral`, sanitär's `aufbauhoehe`) keeps
its own keys, and an answer that is no recognised yes/no matches no row, as
before: an unreadable answer must not pick a side.
"""
from typing import Any, Optional

YES = frozenset({"true", "yes", "y", "ja", "1", "on"})
NO = frozenset({"false", "no", "n", "nein", "0", "off"})


def answer_key(qtype: Optional[str], given: Any) -> str:
    """The string key `given` is looked up under for a question of `qtype`."""
    if qtype == "bool":
        if isinstance(given, bool):
            return str(given)
        if isinstance(given, (int, float)) and given in (0, 1):
            return str(bool(given))
        if isinstance(given, str):
            low = given.strip().lower()
            if low in YES:
                return "True"
            if low in NO:
                return "False"
    return str(given)


def by_answer(qtype: Optional[str], table: Optional[dict], given: Any):
    """The row of an answer-keyed table for `given`, or None.

    The raw answer is tried first, then its `answer_key` — the exported
    JSON's spelling ("True") and, for a yes/no, the generator's (the tables in
    `tools/catalogue` are keyed by the Python value, True)."""
    if not table:
        return None
    try:
        hit = table.get(given)
    except TypeError:          # an unhashable answer (a list) matches no row
        hit = None
    if hit is not None:
        return hit
    key = answer_key(qtype, given)
    hit = table.get(key)
    if hit is None and qtype == "bool" and key in ("True", "False"):
        hit = table.get(key == "True")
    return hit
