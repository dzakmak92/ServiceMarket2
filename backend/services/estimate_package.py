"""Wave E P04 (bundles_upsell-03): price a package of existing jobs.

A package (catalogue `bundles`, written by tools/catalogue/bundles.py) is a
list of positions read from a few inputs (Wohnfläche, Badfläche). Each
position is `estimator.estimate` at that quantity; the merged total applies
the multi-position rules of `estimate_merge` (setup per trade, one
container, one Mindesteinsatz per trade), so the package costs what the same
positions cost on one quote. Optional positions are priced beside the total,
never in it, until the caller includes them.

A position with a number of visits (`visits`, or `visits_from` an input) is
one visit times that number: a year of garden care. Every visit has its own
journey and minimum, so these positions are added up beside the merge and
share nothing with the others. Positions without visits are priced as before.
"""
from __future__ import annotations

from typing import Callable, Optional

from services import estimate_merge, estimator


def bundles() -> dict:
    return estimator.catalogue().get("bundles") or {}


def _qty(pos: dict, inputs: dict) -> float:
    if not pos.get("qty_from"):
        return float(pos["qty"])
    if "-" in pos["qty_from"]:
        a, b = pos["qty_from"].split("-", 1)
        base = float(inputs[a]) - float(inputs[b])
    else:
        base = float(inputs[pos["qty_from"]])
    return round(max(0.0, base * float(pos.get("factor") or 1.0)), 2)


def _visits(pos: dict, inputs: dict) -> Optional[int]:
    """How often the position comes back, or None for one-off work."""
    if pos.get("visits_from"):
        return max(0, round(float(inputs[pos["visits_from"]])))
    return int(pos["visits"]) if pos.get("visits") else None


def inputs_for(bundle: dict, given: Optional[dict]) -> dict:
    """The package's inputs: what was given where it is a positive number,
    else the default. An input marked `zero` takes a 0 as well ("no hedge")."""
    out = {}
    for i in bundle.get("inputs") or []:
        v = estimator.parse_number((given or {}).get(i["key"]))
        given_ok = v is not None and (v > 0 or (v == 0 and i.get("zero")))
        out[i["key"]] = v if given_ok else float(i["default"])
    return out


def estimate_package(key: str, inputs: Optional[dict] = None, *, country: str = "AT",
                     include_optional: Optional[list] = None, vat: Optional[dict] = None,
                     calibration_for: Optional[Callable[[str], Optional[dict]]] = None,
                     **kw) -> dict:
    """Every position of package `key`, and the merged net total of the
    positions in it. `include_optional` names optional positions (by job
    key) to put in the total; `vat` is the business's own VAT ({"rate",
    "treatment"}; absent, the country's standard rate); `calibration_for`
    gives the measured speed for a job key; `kw` goes to
    `estimator.estimate` (rates, hourly, region)."""
    b = bundles().get(key)
    if not b:
        raise LookupError(f"Unknown package: {key}")
    vals = inputs_for(b, inputs)
    picked = set(include_optional or [])
    positions, optional = [], []
    for pos in b["positions"]:
        qty, visits = _qty(pos, vals), _visits(pos, vals)
        if qty <= 0 or visits == 0:
            continue
        r = estimator.estimate(pos["job_key"], {**pos.get("answers", {}), "qty": qty},
                               country=country,
                               **({"calibration": calibration_for(pos["job_key"])}
                                  if calibration_for else {}), **kw)
        row = {"job_key": pos["job_key"], "label_de": r["job"]["label_de"], "qty": qty,
               "unit": r["job"]["unit"], "lines_net": r["lines_net"],
               "optional": bool(pos.get("optional")), "estimate": r}
        if visits:
            row.update(visits=visits, visit_net=r["lines_net"],
                       lines_net=round(r["lines_net"] * visits, 2))
        (optional if pos.get("optional") and pos["job_key"] not in picked
         else positions).append(row)
    merged_in = [{"result": p["estimate"], "lines": [dict(ln) for ln in p["estimate"]["lines"]],
                  "excluded": []} for p in positions if not p.get("visits")]
    report = estimate_merge.merge(merged_in) if merged_in else {
        "setup_cut": 0.0, "dropped": 0.0, "min_callout": []}
    lines = [ln for p in merged_in for ln in p["lines"]]
    for extra in (report.get("extra") or {}).values():
        lines.extend(extra)
    total = round(sum(estimate_merge.line_net(ln) for ln in lines)
                  + sum(p["lines_net"] for p in positions if p.get("visits")), 2)
    unit_qty = vals.get("wohnflaeche") if b.get("unit") == "m2" else None
    own = vat or {"rate": estimator.tax_rules.vat_rate("standard", country),
                  "treatment": "standard"}
    rate = float(own["rate"])

    def _rate(ln: dict) -> float:
        # A job taxed by its own rule (PV at 0 %) keeps it beside the others;
        # a Kleinunternehmer charges nothing on any line.
        special = ln.get("tax_treatment") if own.get("treatment") == "standard" else None
        return estimator.tax_rules.vat_rate(special, country) if special else rate

    # VAT on the sum of each rate, as a document works it out.
    by_rate: dict[float, float] = {}
    for ln, n in [(ln, 1) for ln in lines] + [
            (ln, p["visits"]) for p in positions if p.get("visits")
            for ln in p["estimate"]["lines"]]:
        by_rate[_rate(ln)] = by_rate.get(_rate(ln), 0.0) + estimate_merge.line_net(ln) * n
    # The business's own rate takes what is left, so the parts are the total.
    by_rate[rate] = total - sum(round(v, 2) for r, v in by_rate.items() if r != rate)
    gross = round(total + sum(round(round(net, 2) * r / 100.0, 2)
                              for r, net in by_rate.items()), 2)
    out = {
        "key": key, "label_de": b["label_de"], "country": country, "inputs": vals,
        "positions": [{k: v for k, v in p.items() if k != "estimate"} for p in positions],
        "optional_positions": [{k: v for k, v in p.items() if k != "estimate"} for p in optional],
        "merge": {"setup_cut": report["setup_cut"], "dropped": report["dropped"],
                  "min_callout": report["min_callout"]},
        "total_net": total,
        "total_gross": gross,
        "vat_rate": rate,
        "vat_treatment": own.get("treatment"),
        "per_m2_gross": (round(gross / unit_qty, 2) if unit_qty else None),
        "band": b.get("band"),
        "reference": (b.get("reference") or {}).get(country),
        "reference_scope_de": (b.get("reference") or {}).get("scope_de"),
    }
    return out
