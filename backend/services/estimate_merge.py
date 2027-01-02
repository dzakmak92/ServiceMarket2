"""Several estimates, one visit: what a multi-position quote charges once.

Each position is estimated on its own, so each carries what a single visit
costs — its own Anfahrt/Einrichten line, its own Mindesteinsatz, its own
container, its own Notdienst-Anfahrt. Concatenated, a painter's walls and
ceiling in the same room paid the drive twice (eng-08: 151 EUR or 26 % of a
589 EUR quote; four setup lines, 413 of 2,097 EUR, on a five-position quote).

The rules, applied in this order to the positions as the pro left them
(unticked lines already gone):

  1. **Once per quote**: the container (E11) and the Notdienst-Anfahrt (E2).
     The dearest line of each stays, the others go: one van comes out at
     night, whatever number of positions it serves. The skip lines carry how
     full they are (`container_load`, by volume or weight); the loads of all
     positions are added up, so 30 m³ and 20 m³ are five 10 m³ skips and two
     small rubble jobs share one.
  2. **Setup merged per trade** (E7): within one trade the dearest setup line
     stays whole and every further one keeps `SETUP_MERGE_SHARE` (25 %) of
     its hours, at the same hourly rate, with a suffix that says so. The
     quantity moves, never the rate, so the line still prints the real
     Stundensatz and learning still reads the same base rate from it.
  3. **Mindesteinsatz per trade** (E6): the per-position top-ups are dropped
     and one top-up per trade is added where that trade's positions together
     fall below its minimum. A pro who unticked the Mindesteinsatz on any
     position of the trade has said no to it for the trade.

**Ein Termin, ein Betrieb** (Wave E P03, handwerker_klein-03), opt-in per
quote and never the default: when one business does every position in one
visit — a handyman's shelf, TV bracket, silicone joint and lamp — rule 2
merges setup across trades (dearest whole, every further one at 25 %) and
rule 3 keeps one top-up for the whole quote, to the highest minimum of the
trades present. Off, the rules above apply per trade exactly as before. It is
not switched on for anyone: Elektro and Sanitär connection work needs its own
licensed Fachbetrieb (AT GewO/ETG, DE Installateurverzeichnis), and only the
pro knows whether they are that business.

  4. **Ausführungszeit** (Wave E P03, calc_tool-10, maler-20), only when the
     pro picks one: planned work on a Saturday, in the evening, on a Sunday
     or as a rush job. One "Zuschlag" line per trade (one for the quote with
     Ein Termin, ein Betrieb) of `pct` % of that trade's labour lines as
     printed, before any Nachlass, after its last position. Fees, the
     container, the Notdienst-Anfahrt and the Mindesteinsatz are not labour
     and carry none; a Notdienst position is priced out of hours already and
     carries none either. The minimum of rule 3 is the weekday minimum and is
     reached without the surcharge. The % is the pro's: the card suggests the
     catalogue's out-of-hours factor for evening and Sunday and nothing for
     Saturday and rush work, which no source prices as planned work.

`frontend/src/pages/pro/estimateCardLogic.js` (`mergeQuote`) applies the same
rules to the card total, and its test compares the two on real estimates, so
the figure above the button is the figure on the document.
"""
from __future__ import annotations

from typing import Any, Optional

from services import estimator as E

ONCE_PER_QUOTE = (E.ROLE_CONTAINER, E.ROLE_NOTDIENST_FEE)


def line_net(ln: dict) -> float:
    return float(ln["qty"]) * (1 + float(ln.get("waste_factor") or 0)) * float(ln["unit_price"])


def share_qty(qty: float) -> float:
    """`qty` x 25 %, to the three decimals `quote_lines.qty` stores, half up.

    Integer arithmetic on thousandths, so the card (JavaScript) and this
    produce the same figure on every input rather than differing on ties.
    """
    n = int(round(float(qty) * 1000))
    return ((n + 2) // 4) / 1000


def _share_skips(keep: dict, found: list[dict]) -> float:
    """Set `keep` to the number of skips all container lines fill together and
    return what that added. A quantity the pro typed is never lowered."""
    load = sum(float(ln.get("container_load") or 0) for ln in found)
    typed = [float(ln["qty"]) for ln in found if ln.get("qty_source") == "pro"]
    n = max([E.skips_for(load), *typed]) if typed else E.skips_for(load)
    before = line_net(keep)
    if n <= float(keep["qty"]):
        return 0.0
    keep["qty"] = n
    keep["unit"] = "Stk"
    keep["container_load"] = round(load, 4)
    return line_net(keep) - before


def _trade(result: dict) -> str:
    job = result.get("job") or {}
    return job.get("rate_trade") or job.get("trade") or ""


# Wave E P03 (rule 4): the surcharge line's label per Ausführungszeit slot,
# and the words after its %. German; catalogue_i18n translates them.
WORK_TIME_LABELS = {
    "samstag": "Zuschlag Samstagsarbeit",
    "abend": "Zuschlag Abendarbeit",
    "sonntag": "Zuschlag Sonn- und Feiertagsarbeit",
    "eil": "Eilzuschlag",
}
WORK_TIME_ON = "auf die Arbeitsleistung"
ROLE_WORK_TIME = "work_time"
# Not labour by the hour, so never surcharged (rule 4).
_NOT_LABOUR = (E.ROLE_MIN_CALLOUT, E.ROLE_CONTAINER, E.ROLE_NOTDIENST_FEE, E.ROLE_FEE)


def work_time_cents(base_cents: int, pct: float) -> int:
    """`pct` % of `base_cents`, in whole cents, half up. Integer arithmetic
    on hundredths of a per cent, so the card (`workTimeCents`) agrees."""
    return (int(base_cents) * int(round(float(pct) * 100)) + 5000) // 10000


def _pct_text(pct: float, lang: str) -> str:
    txt = f"{float(pct):g}"
    return txt if lang == "en" else txt.replace(".", ",")


# The trade key every position shares when the quote is one visit by one
# business (`one_visit`). Not a trade: nothing is priced or learned under it.
ONE_VISIT = "*"


def merge(positions: list[dict], *, suffix: str = E.SETUP_MERGE_SUFFIX,
          min_label: str = E.MIN_CALLOUT_LABEL, one_visit: bool = False,
          work_time: Optional[dict] = None, lang: str = "de") -> dict[str, Any]:
    """Apply the three rules to `positions` and return what changed.

    `positions` is a list of `{"result": estimate, "lines": [...],
    "excluded": [...]}`: `lines` are the position's lines as they will be
    written (excluded ones already removed) and are modified in place;
    `excluded` is the rate keys the pro unticked. `suffix` and `min_label` are
    the strings in the document's language.

    Returns `{"extra": {position_index: [lines]}, "setup_cut": eur,
    "dropped": eur, "min_callout": [{trade, amount, floor}]}`. The extra
    lines belong after the last position of their trade.

    `one_visit` ("Ein Termin, ein Betrieb", opt-in): rules 2 and 3 treat the
    quote as one trade. The top-up keeps the rate key and Titel of the trade
    whose minimum is the highest, so it still reads as that trade's floor and
    is never learned (`estimator.never_learned`).

    `work_time` (`{"slot", "pct"}`, rule 4) adds the Ausführungszeit
    surcharge; the report's `work_time` lists it per trade.
    """
    group_of = (lambda r: ONE_VISIT) if one_visit else _trade
    # 1. once per quote
    dropped = 0.0
    for role in ONCE_PER_QUOTE:
        found = [(i, ln) for i, p in enumerate(positions)
                 for ln in p["lines"] if ln.get("line_role") == role]
        if len(found) < 2:
            continue
        keep = max(found, key=lambda t: line_net(t[1]))  # first wins a tie
        for i, ln in found:
            if ln is keep[1]:
                continue
            dropped += line_net(ln)
            positions[i]["lines"] = [x for x in positions[i]["lines"] if x is not ln]
        if role == E.ROLE_CONTAINER:
            dropped -= _share_skips(keep[1], [ln for _, ln in found])

    # 2. setup per trade
    setup_cut = 0.0
    by_trade: dict[str, list[dict]] = {}
    for p in positions:
        for ln in p["lines"]:
            if ln.get("line_role") == E.ROLE_SETUP:
                by_trade.setdefault(group_of(p["result"]), []).append(ln)
    for group in by_trade.values():
        if len(group) < 2:
            continue
        keep = max(group, key=line_net)
        for ln in group:
            if ln is keep:
                continue
            before = line_net(ln)
            ln["qty"] = share_qty(ln["qty"])
            ln["description"] = f"{ln['description']}{suffix}"
            if "description_de" in ln:
                ln["description_de"] = f"{ln['description_de']}{E.SETUP_MERGE_SUFFIX}"
            ln["setup_merged"] = True
            setup_cut += before - line_net(ln)

    # 3. Mindesteinsatz per trade
    trades: dict[str, dict] = {}
    for i, p in enumerate(positions):
        r = p["result"]
        t = trades.setdefault(group_of(r), {"floor": None, "refused": False,
                                            "last": i, "key": None, "net": 0.0,
                                            "at": i})
        t["last"] = i
        key = f"{_trade(r)}.mindesteinsatz"
        if t["key"] is None:
            t["key"] = key
        if key in set(p.get("excluded") or ()):
            t["refused"] = True
        p["lines"] = [ln for ln in p["lines"]
                      if ln.get("line_role") != E.ROLE_MIN_CALLOUT]
        # As printed, to the cent: the top-up then makes the document come
        # to the minimum exactly.
        t["net"] += E.printed_net(p["lines"])
        floor = r.get("min_callout_net")
        if floor is not None:
            if t["floor"] is None or float(floor) > t["floor"]:
                # The trade whose minimum this is names the top-up (one
                # visit); per trade it is the same trade either way.
                t["key"], t["at"] = key, i
            t["floor"] = max(t["floor"] or 0.0, float(floor))

    extra: dict[int, list[dict]] = {}
    tops = []
    for trade, t in trades.items():
        if t["refused"] or t["floor"] is None:
            continue
        if t["net"] >= t["floor"] - 0.005:
            continue
        amount = round(t["floor"] - t["net"], 2)
        extra.setdefault(t["last"], []).append({
            "kind": "other", "description": min_label, "description_de": E.MIN_CALLOUT_LABEL,
            "qty": 1, "unit": "psch", "unit_price": round(amount, 2),
            "waste_factor": 0.0, "is_optional": False, "is_selected": True,
            "uplift": 1.0, "rate_key": t["key"], "rate_source": "catalogue",
            "line_role": E.ROLE_MIN_CALLOUT,
            # Under the Titel of the trade it tops up (E23, migration 085).
            "trade": (positions[t["at"] if one_visit else t["last"]]["result"]
                      .get("job") or {}).get("trade"),
        })
        tops.append({"trade": trade if not one_visit else t["key"].rpartition(".")[0],
                     "amount": round(amount, 2), "floor": round(t["floor"], 2)})

    # 4. Ausführungszeit (Wave E P03): pct % of each trade's labour.
    surcharges = []
    slot = (work_time or {}).get("slot")
    pct = float((work_time or {}).get("pct") or 0)
    if slot in WORK_TIME_LABELS and pct > 0:
        from services import catalogue_i18n  # the merge itself stays import-light
        label = (f"{catalogue_i18n.translate(WORK_TIME_LABELS[slot], lang)} "
                 f"({_pct_text(pct, lang)} % {catalogue_i18n.translate(WORK_TIME_ON, lang)})")
        groups: dict[str, dict] = {}
        for i, p in enumerate(positions):
            g = groups.setdefault(group_of(p["result"]), {"base": 0, "last": i})
            g["last"] = i
            if float(p["result"].get("notdienst_factor") or 1.0) > 1.0:
                continue
            g["base"] += sum(E.printed_cents(ln) for ln in p["lines"]
                             if ln.get("kind") == "labor"
                             and ln.get("line_role") not in _NOT_LABOUR)
        for g in groups.values():
            cents = work_time_cents(g["base"], pct)
            if cents <= 0:
                continue
            trade = (positions[g["last"]]["result"].get("job") or {}).get("trade")
            extra.setdefault(g["last"], []).append({
                "kind": "labor", "description": label,
                "description_de": f"{WORK_TIME_LABELS[slot]} ({_pct_text(pct, 'de')} % "
                                  f"{WORK_TIME_ON})",
                "qty": 1, "unit": "psch", "unit_price": cents / 100,
                "waste_factor": 0.0, "is_optional": False, "is_selected": True,
                "uplift": 1.0, "rate_key": None, "rate_source": "catalogue",
                "line_role": ROLE_WORK_TIME, "trade": trade,
            })
            surcharges.append({"trade": trade, "slot": slot, "pct": pct,
                               "base": g["base"] / 100, "amount": cents / 100})

    return {"extra": extra, "setup_cut": round(setup_cut, 2),
            "dropped": round(dropped, 2), "min_callout": tops, "one_visit": bool(one_visit),
            "work_time": surcharges}


def quote_lines(positions: list[dict], **kw) -> tuple[list[dict], dict]:
    """The merged document lines in order, and the merge report."""
    report = merge(positions, **kw)
    out: list[dict] = []
    for i, p in enumerate(positions):
        out.extend(p["lines"])
        out.extend(report["extra"].get(i, []))
    return out, report


def net_of(positions: list[dict]) -> Optional[float]:
    """The pre-discount net of merged positions (for tests and reports)."""
    lines, _ = quote_lines(positions)
    return round(sum(line_net(ln) for ln in lines), 2)


# Wave E P02 (calc_tool-17, calc_tool-13) ─────────────────────────────────
# "Aus Kalkulation hinzufügen": positions priced on the estimate screen are
# appended to a draft that already has lines, and the three rules above run
# over the old and the new lines together, so the drive the draft already
# charges is not charged again. "Auf derselben Baustelle" for a Nachtrag: the
# crew is on site, so the setup, the Mindesteinsatz and the Notdienst-Anfahrt
# are not charged at all.

SAME_SITE_DROP = (E.ROLE_SETUP, E.ROLE_MIN_CALLOUT, E.ROLE_NOTDIENST_FEE)


def drop_same_site(lines: list[dict]) -> tuple[list[dict], float]:
    """The lines without what a visit to a site the crew is already on does
    not cost, and the net dropped (to the cent, as printed)."""
    keep = [ln for ln in lines if ln.get("line_role") not in SAME_SITE_DROP]
    gone = [ln for ln in lines if ln.get("line_role") in SAME_SITE_DROP]
    return keep, round(E.printed_net(gone), 2)


def same_site_lines(parts: list[dict], **kw) -> tuple[list[dict], float]:
    """A Nachtrag's lines on a site the crew is already on, and the net that
    saves against the full merge. `parts` as for `merge` (not yet merged;
    left untouched), `kw` as for `quote_lines`.

    Without an Ausführungszeit this is `drop_same_site` on the merged lines.
    With one (Wave E P03, rule 4), the surcharge is a share of the labour
    actually done, so the positions are merged again without the setup, the
    Mindesteinsatz and the Notdienst-Anfahrt; otherwise the Nachtrag would
    carry a Samstag surcharge on a setup it does not charge."""
    def copy(drop=()):
        return [{**p, "lines": [dict(ln) for ln in p["lines"]
                                if ln.get("line_role") not in drop]} for p in parts]
    full, _ = quote_lines(copy(), **kw)
    if not (kw.get("work_time") or {}).get("pct"):
        return drop_same_site(full)
    lines, _ = quote_lines(copy(SAME_SITE_DROP), **kw)
    lines, _ = drop_same_site(lines)
    return lines, round(E.printed_net(full) - E.printed_net(lines), 2)


# Nachlass per position ───────────────────────────────────────────────────
# `quote_lines.discount_pct` has two decimals and is the only place a line
# keeps its Nachlass. An amount in EUR is spread over the position's lines as
# percentages that come to exactly that amount; the calculator does the same
# (estimateCardLogic.applyNachlass), so its total is the document's.

def _hundredths(pct) -> int:
    return min(max(int(round(float(pct or 0) * 100)), 0), 10000)


def discounted_cents(ln: dict, d: int) -> int:
    """A line's net in cents after `d` hundredths of a percent, half up: what
    the generated `net_amount` column stores."""
    q = int(round(float(ln["qty"]) * 1000))
    w = int(round((1 + float(ln.get("waste_factor") or 0)) * 10000))
    c = int(round(float(ln["unit_price"]) * 100))
    p = q * w * c * (10000 - d)
    half = 5 * 10 ** 10
    return (1 if p >= 0 else -1) * ((abs(p) + half) // (2 * half))


def nachlass_steps(lines: list[dict], pct=0, eur=0) -> list[int]:
    """Hundredths of a percent per line: `pct` off every line, then `eur` off
    what is left. All lines get the same rate; a few are moved by hundredths
    until the cents are right."""
    d = _hundredths(pct)
    off = int(round(float(eur or 0) * 100))
    steps = [d] * len(lines)
    if off <= 0 or not lines:
        return steps
    gross = [discounted_cents(ln, 0) for ln in lines]
    whole = sum(gross)
    target = sum(discounted_cents(ln, d) for ln in lines) - off
    if whole <= 0 or target <= 0:
        return [10000] * len(lines)
    steps = [min(max((2 * (whole - target) * 10000 + whole) // (2 * whole), 0), 10000)] * len(lines)
    net = [discounted_cents(ln, steps[0]) for ln in lines]
    for i in sorted(range(len(lines)), key=lambda i: -gross[i]):
        diff = target - sum(net)
        if diff == 0:
            break
        if gross[i] <= 0:
            continue
        move = (abs(diff) * 10000) // gross[i]
        if not move:
            continue
        steps[i] = min(max(steps[i] - (move if diff > 0 else -move), 0), 10000)
        net[i] = discounted_cents(lines[i], steps[i])
    diff = target - sum(net)
    if diff:
        # Large lines move by several cents a step: two of them together.
        moves = [[(k, discounted_cents(ln, steps[i] + k) - net[i]) for k in range(-12, 13)
                  if 0 <= steps[i] + k <= 10000] for i, ln in enumerate(lines)]
        best = None
        for i in range(len(lines)):
            for j in range(i + 1, len(lines)):
                for a, da in moves[i]:
                    for b, db in moves[j]:
                        if da + db == diff and (best is None or abs(a) + abs(b) < best[0]):
                            best = (abs(a) + abs(b), i, a, j, b)
        if best:
            _, i, a, j, b = best
            steps[i] += a
            steps[j] += b
    return steps


def apply_nachlass(lines: list[dict], discounts: list[tuple]) -> None:
    """Writes each position's Nachlass on its lines. `lines` are the merged
    document lines; `_pos` says which position wrote one. The Mindesteinsatz
    and the Ausführungszeit belong to no position and carry none."""
    for i, (pct, eur) in enumerate(discounts):
        own = [ln for ln in lines if ln.get("_pos") == i]
        for ln, d in zip(own, nachlass_steps(own, pct, eur)):
            if d:
                ln["discount_pct"] = d / 100
    for ln in lines:
        ln.pop("_pos", None)


def net_after(lines: list[dict]) -> float:
    """What the lines come to after their Nachlass, to the cent."""
    return sum(discounted_cents(ln, _hundredths(ln.get("discount_pct"))) for ln in lines) / 100


def line_rate_trade(ln: dict) -> str:
    """The rate trade a stored line belongs to: from its catalogue job
    (migration 085 stamps job_key), else from a trade-wide rate key
    (`<trade>.stundensatz` / `.mindesteinsatz` / `.entsorgung`), else its
    trade column."""
    job = E.get_job(ln.get("job_key") or "") if ln.get("job_key") else None
    if job:
        return E.rate_trade(job)
    rk = str(ln.get("rate_key") or "")
    for tail in (".stundensatz", ".mindesteinsatz", ".entsorgung"):
        if rk.endswith(tail):
            return rk[: -len(tail)]
    return str(ln.get("trade") or "")


def stored_role(ln: dict, suffixes: tuple[str, ...] = (E.SETUP_MERGE_SUFFIX,)) -> str | None:
    """The merge role of a line read back from a quote (quote_lines has no
    line_role column; the rate keys say it). A setup line that was already
    cut to its 25 % share is no longer a setup line for the rules: cutting it
    again would charge 6.25 %."""
    rk = str(ln.get("rate_key") or "")
    if rk.endswith(".stundensatz") and E.norm_unit(ln.get("unit")) == "h":
        desc = str(ln.get("description") or "")
        return None if any(desc.endswith(s) for s in suffixes) else E.ROLE_SETUP
    if rk.endswith(".mindesteinsatz"):
        return E.ROLE_MIN_CALLOUT
    if rk.startswith("container."):
        return E.ROLE_CONTAINER
    if rk.endswith(".notdienst_anfahrt"):
        return E.ROLE_NOTDIENST_FEE
    return None


def append_lines(existing: list[dict], parts: list[dict], *,
                 counts=lambda ln: True, suffix: str = E.SETUP_MERGE_SUFFIX,
                 min_label: str = E.MIN_CALLOUT_LABEL) -> tuple[list[dict], dict]:
    """`existing` (a draft's lines, in order) followed by the new positions
    `parts` (as for `merge`, not yet merged), with the three rules applied
    across both.

    The draft's lines that count towards its total become one pseudo
    position per rate trade; a trade whose lines carry a Mindesteinsatz
    top-up keeps the minimum that top-up met (its lines with it come to the
    floor exactly). Lines that are not in the total (options, alternatives
    not chosen, Bedarfspositionen) take no part and keep their place. The
    existing lines keep their order, the new ones follow, and a top-up goes
    after the last line of its trade.
    """
    sfx = tuple({suffix, E.SETUP_MERGE_SUFFIX})
    pseudo: dict[str, dict] = {}
    for ln in existing:
        if not counts(ln):
            continue
        rt = line_rate_trade(ln)
        p = pseudo.setdefault(rt, {"result": {"job": {"trade": rt, "rate_trade": rt}},
                                   "lines": [], "excluded": []})
        role = stored_role(ln, sfx)
        if role:
            ln["line_role"] = role
        p["lines"].append(ln)
    for rt, p in pseudo.items():
        if any(ln.get("line_role") == E.ROLE_MIN_CALLOUT for ln in p["lines"]):
            p["result"]["min_callout_net"] = E.printed_net(p["lines"])
    olds = list(pseudo.values())
    positions = olds + parts
    report = merge(positions, suffix=suffix, min_label=min_label)
    kept = {id(ln) for p in positions for ln in p["lines"]}
    out = [ln for ln in existing if id(ln) in kept or not counts(ln)]
    for p in parts:
        out.extend(p["lines"])
    for i, extra in sorted(report["extra"].items()):
        for top in extra:
            rt = _trade(positions[i]["result"])
            at = max((k for k, ln in enumerate(out) if line_rate_trade(ln) == rt
                      and counts(ln)), default=len(out) - 1)
            out.insert(at + 1, top)
    return out, report
