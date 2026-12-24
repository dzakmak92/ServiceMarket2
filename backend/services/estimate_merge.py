"""Several estimates, one visit: what a multi-position quote charges once.

Each position is estimated on its own, so each carries what a single visit
costs — its own Anfahrt/Einrichten line, its own Mindesteinsatz, its own
container, its own Notdienst-Anfahrt. Concatenated, a painter's walls and
ceiling in the same room paid the drive twice (eng-08: 151 EUR or 26 % of a
589 EUR quote; four setup lines, 413 of 2,097 EUR, on a five-position quote).

The rules, applied in this order to the positions as the pro left them
(unticked lines already gone):

  1. **Once per quote**: the container (E11) and the Notdienst-Anfahrt (E2).
     The dearest line of each stays, the others go. One skip goes to the site
     and one van comes out at night, whatever number of positions they serve.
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


def _trade(result: dict) -> str:
    job = result.get("job") or {}
    return job.get("rate_trade") or job.get("trade") or ""


# The trade key every position shares when the quote is one visit by one
# business (`one_visit`). Not a trade: nothing is priced or learned under it.
ONE_VISIT = "*"


def merge(positions: list[dict], *, suffix: str = E.SETUP_MERGE_SUFFIX,
          min_label: str = E.MIN_CALLOUT_LABEL, one_visit: bool = False) -> dict[str, Any]:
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

    return {"extra": extra, "setup_cut": round(setup_cut, 2),
            "dropped": round(dropped, 2), "min_callout": tops, "one_visit": bool(one_visit)}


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
