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


def _field(q: Any, name: str):
    return q.get(name) if isinstance(q, dict) else getattr(q, name, None)


def ignored_questions(form, answers: Optional[dict]) -> set:
    """The keys of the questions another answer makes meaningless
    (`Question.ignored_if`, Sanitär audit).

    A wall-hung conversion has its own cistern, so the question about the
    cistern has nothing left to ask; a freestanding bath has no apron. Priced
    next to each other the two answers charged the cistern twice. An ignored
    question prices and notes nothing: as if it had not been on the form.
    `form` is the exported form (dicts) or the generator's questions.
    """
    out: set = set()
    by_key = {_field(q, "key"): q for q in form or []}
    asked = [q for q in form or [] if _field(q, "ignored_if")]
    # Those that hang on a question which can itself be void come last: a
    # void answer voids nothing.
    asked.sort(key=lambda q: any(_field(by_key.get(o), "ignored_if")
                                 for o in _field(q, "ignored_if") if o in by_key))
    for q in asked:
        for other, values in _field(q, "ignored_if").items():
            ctrl = by_key.get(other)
            if ctrl is None or other in out:
                continue
            given = (answers or {}).get(other)
            if given is None:
                given = _field(ctrl, "default")
            if answer_key(_field(ctrl, "type"), given) in {str(v) for v in values}:
                out.add(_field(q, "key"))
    return out


def without_ignored(form, answers: dict) -> dict:
    """`answers` without those of ignored questions; the same object when
    nothing is ignored, so every other job takes its old path."""
    gone = ignored_questions(form, answers) & set(answers)
    return {k: v for k, v in answers.items() if k not in gone} if gone else answers
