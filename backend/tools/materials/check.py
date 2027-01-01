"""Check the material recipes in data/materials/ against the catalogue.

  python tools/materials/check.py fliesen [boden ...]    check trades
  python tools/materials/check.py                        check every file
  python tools/materials/check.py --show fliesen.boden [--qty 12] [-a question=answer ...] [--country DE]

ERROR lines are defects and set the exit code. REVIEW lines are figures to look
at: the shop cost of an operation's material against what the catalogue
charges for it, and amounts that jump between answers.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from services import estimator as E  # noqa: E402
from services import materials as M  # noqa: E402
from services import op_quantity as Q  # noqa: E402

UNITS = {"kg", "l", "m2", "lfm", "Stk", "m3", "Paar", "Set", "t"}
ITEM_KEYS = {"name", "unit", "packs", "as_of", "search"}
LINE_KEYS = {"op", "item", "per", "waste", "qty_from", "only", "factor", "supply", "basis", "src",
             "why"}
# A list names a kind of product. Not complete; the reviewer reads the names.
BRANDS = re.compile(r"\b(knauf|rigips|sopro|mapei|pci|uzin|wakol|caparol|brillux|alpina|sika|hilti|"
                    r"fischer|geberit|grohe|hansgrohe|viega|sakret|baumit|ardex|schomburg|soudal|"
                    r"tesa|busch.?jaeger|gira|jung|hager|abb|siemens|legrand|velux|roto|isover|"
                    r"rockwool|ursa|weber|ceresit|remmers|osmo|bosch|makita|tork|vileda|kärcher|"
                    r"prefa|bramac|wienerberger|wago|wilo|grundfos|kermi|purmo)\b", re.I)


def country_of(job):
    return [c for c in ("AT", "DE") if E.priced_in(job, c)]


def variants(job):
    """The default form, then every single answer changed on its own."""
    yield {}, "default"
    for q in job.get("guided_form") or []:
        if q["type"] == "choice":
            vals = [o[0] for o in q["options"]]
        elif q["type"] == "bool":
            vals = [True, False]
        else:
            d = float(q.get("default") or 0)
            vals = [d * 2 if d else 2]
        for v in vals:
            if v != q.get("default"):
                yield {q["key"]: v}, f"{q['key']}={v}"


def known_answers(q):
    return ({o[0] for o in q["options"]} if q["type"] == "choice"
            else {"True", "False"} if q["type"] == "bool" else set())


def check_file(trade):
    err, rev = [], []
    path = M.DATA / f"{trade}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    items, jobs = data.get("items") or {}, data.get("jobs") or {}
    if data.get("trade") != trade or set(data) != {"trade", "items", "jobs"}:
        err.append("file: needs exactly trade, items, jobs")
    names = {}
    for k, it in items.items():
        if not k.startswith(trade + "."):
            err.append(f"item {k}: key must start with {trade}.")
        if set(it) - ITEM_KEYS or not it.get("name") or it.get("unit") not in UNITS:
            err.append(f"item {k}: bad fields or unit {it.get('unit')!r}")
            continue
        if len(it["name"]) > 80 or BRANDS.search(it["name"]) or BRANDS.search(it.get("search", "")):
            err.append(f"item {k}: name too long or a brand: {it['name']}")
        if names.setdefault(it["name"], k) != k:
            err.append(f"item {k}: same name as {names[it['name']]}")
        sizes = [p.get("size") for p in it.get("packs") or []]
        if len(set(sizes)) != len(sizes):
            err.append(f"item {k}: a pack size twice")
        for p in it.get("packs") or []:
            if set(p) - {"size", "label", "gross", "shops"} or not p.get("size", 0) > 0 or not p.get("label"):
                err.append(f"item {k}: bad pack {p}")
            if "gross" in p and (not p["gross"] > 0 or p.get("shops", 0) < 3 or not it.get("as_of")):
                err.append(f"item {k}: a price needs shops >= 3 and as_of")
    used = set()
    todo = [j for j in E.catalogue()["jobs"] if j["trade"] == trade and not j.get("hidden")]
    for extra in set(jobs) - {j["key"] for j in todo}:
        err.append(f"{extra}: not a job of {trade}")
    for job in todo:
        key, rec = job["key"], jobs.get(job["key"])
        if rec is None:
            err.append(f"{key}: no recipe")
            continue
        if set(rec) - {"lines", "no_item", "none"} or bool(rec.get("lines")) == bool(rec.get("none")):
            err.append(f"{key}: needs lines or none, not both")
        form = {q["key"]: q for q in job.get("guided_form") or []}
        ops = {o["key"]: o for o in job["operations"]}
        with_line = set()
        for n, ln in enumerate(rec.get("lines") or []):
            at = f"{key} line {n} ({ln.get('item')})"
            if set(ln) - LINE_KEYS:
                err.append(f"{at}: unknown fields {set(ln) - LINE_KEYS}")
            if ln.get("item") not in items:
                err.append(f"{at}: unknown item")
            used.add(ln.get("item"))
            if ln.get("op") and ln["op"] not in ops:
                err.append(f"{at}: unknown op {ln['op']}")
            with_line.add(ln.get("op"))
            if not isinstance(ln.get("per"), (int, float)) or not ln["per"] > 0:
                err.append(f"{at}: per must be > 0")
            if not 0 <= ln.get("waste", 0) <= 0.5:
                err.append(f"{at}: waste outside 0-0.5")
            if ln.get("supply", "betrieb") not in M.SUPPLY or ln.get("basis") not in M.BASIS:
                err.append(f"{at}: bad supply or basis")
            if ln.get("basis") in ("datenblatt", "norm") and not str(ln.get("src", "")).startswith("http"):
                err.append(f"{at}: {ln['basis']} needs src")
            if not ln.get("why") or len(ln["why"]) > 140:
                err.append(f"{at}: why missing or over 140 characters")
            rule = ln.get("qty_from")
            bad = Q.rule_problem(rule, form.get(Q.source_question(rule) or ""))
            if bad:
                err.append(f"{at}: {bad}")
            for field in ("only", "factor"):
                for qk, table in (ln.get(field) or {}).items():
                    if qk not in form:
                        err.append(f"{at}: {field}: no question {qk}")
                    elif {str(a) for a in table} - known_answers(form[qk]):
                        err.append(f"{at}: {field}: {qk} has no {({str(a) for a in table} - known_answers(form[qk]))}")
        for ok, o in ops.items():
            if any(o["material_per_unit"]) and ok not in with_line and ok not in (rec.get("no_item") or {}) \
                    and not rec.get("none"):
                err.append(f"{key}: op {ok} ({o['label_de']}) is priced with material but has no line")
        for ok in rec.get("no_item") or {}:
            if ok not in ops:
                err.append(f"{key}: no_item names no op {ok}")
    for k in set(items) - used:
        err.append(f"item {k}: not used")
    if err:
        return err, rev

    for job in todo:
        rec = jobs[job["key"]]
        for c in country_of(job):
            base = {}
            for answers, name in variants(job):
                est = E.estimate(job["key"], answers, country=c)
                got = M.material_list([est])
                amounts = {(r["supply"], r["item"]): r["amount"] for r in got["lines"]}
                if name == "default":
                    base = amounts
                    if rec.get("lines") and not amounts:
                        rev.append(f"{job['key']} {c}: empty list at the default form")
                    rev += ratio(job, rec, items, est, c)
                else:
                    for k, v in amounts.items():
                        if k in base and base[k] > 0 and not 0.2 <= v / base[k] <= 5:
                            rev.append(f"{job['key']} {c} {name}: {k[1]} {base[k]} -> {v}")
    return err, rev


def unit_net(item):
    """EUR net per unit, from the largest priced pack."""
    priced = [p for p in item.get("packs") or [] if p.get("gross")]
    if not priced:
        return None
    p = max(priced, key=lambda p: p["size"])
    return p["gross"] / M.PRICE_VAT / p["size"]


def ratio(job, rec, items, est, country):
    """Shop cost of each operation's material against the catalogue's line."""
    out = []
    form = {q["key"]: q for q in job.get("guided_form") or []}
    for ln in est["lines"]:
        if ln["kind"] != "material" or not str(ln.get("rate_key", "")).startswith(job["key"] + "."):
            continue
        op = ln["rate_key"][len(job["key"]) + 1:].removesuffix(".material")
        cost = 0.0
        for r in rec.get("lines") or []:
            if r.get("op") != op or r.get("supply", "betrieb") != "betrieb" or not M._matches(r, form, {}):
                continue
            net = unit_net(items[r["item"]])
            if net is None:
                cost = None
                break
            cost += (M._quantity(r, ln["qty"], form, {}) * r["per"] * M._factor(r, form, {})
                     * (1 + r.get("waste", 0)) * net)
        line = ln["qty"] * ln["unit_price"]
        if cost is not None and line > 0 and not 0.4 <= cost / line <= 1.5:
            out.append(f"{job['key']} {country} op {op}: shop cost {cost:.0f} vs catalogue {line:.0f} "
                       f"EUR ({cost / line:.2f})")
    return out


def show(args):
    answers = dict(a.split("=", 1) for a in args.answer)
    if args.qty:
        answers["qty"] = args.qty
    est = E.estimate(args.show, answers, country=args.country)
    got = M.material_list([est])
    print(f"{args.show} qty {est['qty']} {est['job']['unit']}, material in the estimate "
          f"{est['material']} EUR net, shop cost {got['cost_net']} ({got['unpriced']} without a price)")
    for r in got["lines"]:
        packs = " + ".join(f"{p['count']} x {p['size']:g} {r['unit']} {p['label']}"
                           + (f" à {p['net']}" if p["net"] else "") for p in r["packs"])
        print(f"  [{r['supply']}] {r['name']}: {r['amount']:g} {r['unit']}  {packs}"
              f"{'  (Schätzwert)' if r['estimated'] else ''}  {'; '.join(r['why'])}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("trades", nargs="*")
    ap.add_argument("--show")
    ap.add_argument("--qty", type=float)
    ap.add_argument("-a", "--answer", action="append", default=[])
    ap.add_argument("--country", default="AT")
    args = ap.parse_args()
    if args.show:
        return show(args)
    failed = False
    for trade in args.trades or sorted(p.stem for p in M.DATA.glob("*.json")):
        err, rev = check_file(trade)
        failed |= bool(err)
        print(f"{trade}: {len(err)} errors, {len(rev)} to review")
        for line in err:
            print("  ERROR ", line)
        for line in rev:
            print("  REVIEW", line)
    sys.exit(failed)


if __name__ == "__main__":
    main()
