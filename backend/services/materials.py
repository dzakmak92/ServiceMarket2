"""What to buy for a calculated job: the material list (Materialliste).

The estimator prices material in EUR per unit of an operation; it cannot say
"two sacks of tile adhesive". The recipes in `data/materials/<trade>.json` can:
per operation, which material, how much of it per unit, and the packs it is
sold in. This module multiplies them with the quantities the estimate already
worked out, so both always speak about the same job, and rounds up to packs.

It never touches a price of the quote. Shop prices on the list are a guide
(Richtpreis) for the business's own purchase and are not for the customer.

A file:

  {"trade": "fliesen",
   "items": {"<item key>": {
       "name": "Flexkleber C2TE",       a kind of product, never a brand
       "unit": "kg",                    what the consumption is counted in
       "packs": [{"size": 25, "label": "Sack", "gross": 18.99, "shops": 5}],
                                        size in `unit`; `gross` (EUR incl. 19 %
                                        German VAT, the median of `shops`) only
                                        where it was looked up
       "as_of": "2027-01",              with a `gross`
       "search": "Flexkleber C2TE"}},   the words to find an article with
   "jobs": {"<job key>": {
       "lines": [{
           "op": "verlegen",            the operation; the line exists only
                                        while the estimate has that operation
           "item": "<item key>",
           "per": 4.0,                  amount per unit of the operation
           "waste": 0.1,                on top, as a share
           "qty_from": "once",          instead of the operation's quantity:
                                        the rules of services/op_quantity.py
           "only": {"<question>": ["a"]},   only for these answers (all keys)
           "factor": {"<question>": {"a": 1.3}},  amount x factor
           "supply": "betrieb",         betrieb | kunde (the customer brings
                                        it) | offen (needed, not in the price)
           "basis": "datenblatt",       datenblatt | norm | rechnung | schaetzung
           "src": "https://...",        for datenblatt and norm
           "why": "3-5 kg/m² bei 8 mm Zahnung"}],
       "no_item": {"<op>": "reason"},   a priced operation without a line
       "none": "reason"}}}              a job that needs no material at all
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from services import answer_match, estimator, op_quantity

DATA = Path(__file__).resolve().parent.parent / "data" / "materials"
SUPPLY = ("betrieb", "kunde", "offen")
BASIS = ("datenblatt", "norm", "rechnung", "schaetzung")
# The shop prices are German, gross; the list is net in both countries.
PRICE_VAT = 1.19
# Counted things are bought whole; the rest is shown to a sensible step.
WHOLE_UNITS = {"Stk", "Paar", "Set"}


@lru_cache(maxsize=1)
def recipes() -> tuple[dict, dict]:
    """(items by key, recipe by job key) of every trade file."""
    items: dict[str, dict] = {}
    jobs: dict[str, dict] = {}
    for path in sorted(DATA.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        items.update(data["items"])
        jobs.update(data["jobs"])
    return items, jobs


def has_list(job_key: str) -> bool:
    return bool((recipes()[1].get(job_key) or {}).get("lines"))


def _answer(question: Optional[dict], answers: dict) -> Any:
    """The answer that counts: the default while a question is unanswered."""
    if question is None:
        return None
    given = answers.get(question["key"])
    return question.get("default") if given is None or given == "" else given


def _ignored(question: dict, form: dict, answers: dict) -> bool:
    return any(answer_match.by_answer(form[k].get("type"), {a: True for a in vals},
                                      _answer(form[k], answers))
               for k, vals in (question.get("ignored_if") or {}).items() if k in form)


def _matches(line: dict, form: dict, answers: dict) -> bool:
    for key, wanted in (line.get("only") or {}).items():
        q = form.get(key)
        if q is None or _ignored(q, form, answers):
            return False
        if not answer_match.by_answer(q.get("type"), {str(a): True for a in wanted},
                                      _answer(q, answers)):
            return False
    return True


def _factor(line: dict, form: dict, answers: dict) -> float:
    out = 1.0
    for key, table in (line.get("factor") or {}).items():
        q = form.get(key)
        if q is None or _ignored(q, form, answers):
            continue
        f = answer_match.by_answer(q.get("type"), table, _answer(q, answers))
        if f is not None:
            out *= float(f)
    return out


def _quantity(line: dict, base: float, form: dict, answers: dict) -> float:
    rule = line.get("qty_from")
    if not rule:
        return base
    q = form.get(op_quantity.source_question(rule) or "") or {}
    return op_quantity.op_qty(rule, base, answers.get(q.get("key")), q.get("default"),
                              parse=estimator.parse_number)


def _round(amount: float, unit: str) -> float:
    # 1e-6: 12 x 0.1 must not become a thirteenth piece.
    if unit in WHOLE_UNITS:
        return float(math.ceil(amount - 1e-6))
    step = 0.1 if amount >= 1 else 0.01
    return round(math.ceil(amount / step - 1e-6) * step, 2)


def pack_up(amount: float, packs: list[dict]) -> list[dict]:
    """Packs that cover `amount`: whole large ones first, then the smallest
    that covers the rest. Small ones give way to the next larger when they
    add up to it, or when three or more of them come to 60 % of it: nobody
    buys four 5 kg bags beside a 25 kg sack."""
    sizes = sorted(packs, key=lambda p: p["size"], reverse=True)
    if not sizes or amount <= 1e-9:
        return []
    counts: dict[int, int] = {}
    rest = amount
    for i, p in enumerate(sizes):
        last = i == len(sizes) - 1
        n = math.ceil(rest / p["size"] - 1e-6) if last else math.floor(rest / p["size"] + 1e-6)
        if n:
            counts[i] = n
            rest = max(rest - n * p["size"], 0.0)
        if rest <= 1e-6 * max(amount, 1):
            break
    # Carry: small packs that add up to a larger one become it.
    for i in range(len(sizes) - 1, 0, -1):
        n = counts.get(i, 0)
        share = n * sizes[i]["size"] / sizes[i - 1]["size"]
        if share >= 1 - 1e-9 or (n >= 3 and share >= 0.6):
            counts[i - 1] = counts.get(i - 1, 0) + 1
            counts.pop(i)
    return [{**sizes[i], "count": counts[i]} for i in sorted(counts)]


def _net(gross: Optional[float]) -> Optional[float]:
    return round(float(gross) / PRICE_VAT, 2) if gross else None


def raw_lines(est: dict) -> list[dict]:
    """The recipe of one estimate, unrounded: item, amount, supply, basis.

    `est` is an estimate or its stored snapshot: `job` (or `job_key`), `qty`,
    `lines` and `answers_echo` (or `answers`).
    """
    job_key = est.get("job_key") or est["job"]["key"]
    job = estimator.get_job(job_key)
    items, jobs = recipes()
    recipe = jobs.get(job_key)
    if job is None or not recipe:
        return []
    answers = est.get("answers_echo") or est.get("answers") or {}
    form = {q["key"]: q for q in job.get("guided_form") or []}
    done: dict[str, float] = {}
    for ln in est.get("lines") or []:
        rk = str(ln.get("rate_key") or "")
        if rk.startswith(job_key + "."):
            op = rk[len(job_key) + 1:].removesuffix(".material")
            done[op] = max(done.get(op, 0.0), float(ln.get("qty") or 0))
    out = []
    for line in recipe.get("lines") or []:
        op = line.get("op")
        if op and op not in done:
            continue
        if not _matches(line, form, answers):
            continue
        base = done[op] if op else float(est.get("qty") or 0)
        amount = (_quantity(line, base, form, answers) * float(line["per"])
                  * _factor(line, form, answers) * (1 + float(line.get("waste") or 0)))
        if amount > 0:
            out.append({"item": line["item"], "amount": amount,
                        "supply": line.get("supply") or "betrieb",
                        "basis": line.get("basis") or "schaetzung", "why": line.get("why") or "",
                        "job_key": job_key})
    return out


def material_list(estimates: list[dict]) -> dict:
    """One shopping list for all positions of a job.

    The same material from two positions is added up before it is rounded to
    packs: two half buckets are one bucket. What the customer brings stays
    apart from what the business buys.
    """
    items = recipes()[0]
    merged: dict[tuple, dict] = {}
    covered, missing = [], []
    for est in estimates:
        job_key = est.get("job_key") or est["job"]["key"]
        recipe = recipes()[1].get(job_key)
        (covered if recipe else missing).append(job_key)
        for ln in raw_lines(est):
            it = items[ln["item"]]
            # By name: two trades in one project buy the same silicone.
            row = merged.setdefault((ln["supply"], it["name"], it["unit"]), {
                "item": ln["item"], "amount": 0.0, "bases": set(), "why": [], "jobs": []})
            row["amount"] += ln["amount"]
            row["bases"].add(ln["basis"])
            for field, val in (("why", ln["why"]), ("jobs", ln["job_key"])):
                if val and val not in row[field]:
                    row[field].append(val)
    rows = []
    for (supply, name, unit), row in merged.items():
        it = items[row["item"]]
        amount = _round(row["amount"], unit)
        packs, cost = [], 0.0
        for p in pack_up(row["amount"], it.get("packs") or []):
            net = _net(p.get("gross"))
            packs.append({"count": p["count"], "size": p["size"], "label": p["label"], "net": net})
            cost = None if cost is None or net is None else cost + net * p["count"]
        rows.append({
            "id": f"{supply}:{row['item']}", "item": row["item"], "name": name, "unit": unit, "amount": amount, "packs": packs,
            "cost_net": round(cost, 2) if packs and cost is not None else None,
            "price_as_of": it.get("as_of"), "search": it.get("search") or name,
            "supply": supply, "estimated": "schaetzung" in row["bases"],
            "why": row["why"], "jobs": row["jobs"]})
    rows.sort(key=lambda r: SUPPLY.index(r["supply"]))
    own = [r["cost_net"] for r in rows if r["supply"] == "betrieb"]
    return {"lines": rows, "missing": missing, "covered": covered,
            "cost_net": round(sum(c for c in own if c is not None), 2),
            "unpriced": sum(c is None for c in own)}


def as_job_materials(rows: list[dict]) -> list[dict]:
    """Rows of a list as `job_materials` positions: one per pack size, the
    quantity in packs and the guide price per pack; without packs the plain
    amount. Names are stable, so a second transfer can tell what is there."""
    out = []
    for r in rows:
        if not r["packs"]:
            out.append({"name": r["name"][:200], "qty": r["amount"], "unit": r["unit"],
                        "planned_cost": 0.0})
        for p in r["packs"]:
            size = f"{p['size']:g}".replace(".", ",")
            out.append({"name": f"{r['name']}, {size} {r['unit']}"[:200], "qty": p["count"],
                        "unit": p["label"], "planned_cost": p["net"] or 0.0})
    return out
