"""Wave E P04 (bundles_upsell-03): price a package of existing jobs.

A package (catalogue `bundles`, written by tools/catalogue/bundles.py) is a
list of positions read from a few inputs (Wohnfläche, Badfläche). Each
position is `estimator.estimate` at that quantity; the merged total applies
the multi-position rules of `estimate_merge` (setup per trade, one
container, one Mindesteinsatz per trade), so the package costs what the same
positions cost on one quote. Optional positions are priced beside the total,
never in it, until the caller includes them.
"""
from __future__ import annotations

from typing import Optional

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


def inputs_for(bundle: dict, given: Optional[dict]) -> dict:
    """The package's inputs: what was given where it is a positive number,
    else the default."""
    out = {}
    for i in bundle.get("inputs") or []:
        v = estimator.parse_number((given or {}).get(i["key"]))
        out[i["key"]] = v if v is not None and v > 0 else float(i["default"])
    return out


def estimate_package(key: str, inputs: Optional[dict] = None, *, country: str = "AT",
                     include_optional: Optional[list] = None, **kw) -> dict:
    """Every position of package `key`, and the merged net total of the
    positions in it. `include_optional` names optional positions (by job
    key) to put in the total; `kw` goes to `estimator.estimate` (rates,
    hourly, region)."""
    b = bundles().get(key)
    if not b:
        raise LookupError(f"Unknown package: {key}")
    vals = inputs_for(b, inputs)
    picked = set(include_optional or [])
    positions, optional = [], []
    for pos in b["positions"]:
        qty = _qty(pos, vals)
        if qty <= 0:
            continue
        r = estimator.estimate(pos["job_key"], {**pos.get("answers", {}), "qty": qty},
                               country=country, **kw)
        row = {"job_key": pos["job_key"], "label_de": r["job"]["label_de"], "qty": qty,
               "unit": r["job"]["unit"], "lines_net": r["lines_net"],
               "optional": bool(pos.get("optional")), "estimate": r}
        (optional if pos.get("optional") and pos["job_key"] not in picked
         else positions).append(row)
    merged_in = [{"result": p["estimate"], "lines": [dict(ln) for ln in p["estimate"]["lines"]],
                  "excluded": []} for p in positions]
    report = estimate_merge.merge(merged_in) if merged_in else {
        "setup_cut": 0.0, "dropped": 0.0, "min_callout": []}
    lines = [ln for p in merged_in for ln in p["lines"]]
    for extra in (report.get("extra") or {}).values():
        lines.extend(extra)
    total = round(sum(estimate_merge.line_net(ln) for ln in lines), 2)
    unit_qty = vals.get("wohnflaeche") if b.get("unit") == "m2" else None
    rate = estimator.tax_rules.vat_rate("standard", country)
    out = {
        "key": key, "label_de": b["label_de"], "country": country, "inputs": vals,
        "positions": [{k: v for k, v in p.items() if k != "estimate"} for p in positions],
        "optional_positions": [{k: v for k, v in p.items() if k != "estimate"} for p in optional],
        "merge": {"setup_cut": report["setup_cut"], "dropped": report["dropped"],
                  "min_callout": report["min_callout"]},
        "total_net": total,
        "total_gross": round(total * (1 + rate / 100.0), 2),
        "vat_rate": rate,
        "per_m2_gross": (round(total * (1 + rate / 100.0) / unit_qty, 2) if unit_qty else None),
        "band": b.get("band"),
        "reference": (b.get("reference") or {}).get(country),
        "reference_scope_de": (b.get("reference") or {}).get("scope_de"),
    }
    return out
