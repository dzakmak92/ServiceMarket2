"""Estimator + band validation harness."""
from schema import (COND_UPLIFT, COND_SETUP_ADD, ACCESS_UPLIFT, HOURLY,
                    DISPOSAL_PER_T, BAUSCHUTT_KG_PER_M3, CONTAINER_FEE)

MAX_UPLIFT = 3.0   # keep in step with services/estimator.py


def _variant(job, answers, shared=None):
    """The additive effect of the answered form. Mirrors `_variant_effects`.

    Both files have to agree or the band check stops describing what the app
    quotes — that is the whole reason this module exists as a separate copy of
    the same arithmetic. `validate` passes no answers, so the bands are checked
    where every question sits at its default and contributes nothing.
    """
    up = [0.0, 0.0]
    mat = [0.0, 0.0]
    dropped, no_disposal, added = set(), set(), set()
    for q in job.guided_form:
        if q.key not in (answers or {}):
            continue
        given = answers[q.key]
        # Bool answers are keyed "True"/"False" in the tables, as in the
        # JSON; both spellings are tried, exactly as `_variant_effects` does.
        def _get(table):
            hit = table.get(given)
            return hit if hit is not None else table.get(str(given))
        # Mirrors the estimator: an uplift the condition/access answer
        # already prices is not added a second time.
        void = any((shared or {}).get(ax) in keys
                   for ax, keys in q.uplift_void_if.items())
        for table, sink in (() if void else ((q.uplift, up), (q.material_uplift, mat))):
            rng = _get(table)
            if rng:
                sink[0] += rng[0]
                sink[1] += rng[1]
        dropped.update(_get(q.drops) or ())
        no_disposal.update(_get(q.drops_disposal) or ())
        added.update(_get(q.adds) or ())
    # An operation that only an answer adds (`adds`) is out unless that
    # answer was given. Mirrors `_added_operations` in the estimator.
    gated = {k for q in job.guided_form for keys in q.adds.values() for k in keys}
    dropped |= gated - added
    return up, mat, dropped, no_disposal


def op_qty(job, op, qty, answers=None):
    """The quantity an operation is priced at. Mirrors `estimator.op_qty`:
    1 for a `per_job` operation, times the number answer named by
    `qty_from` (its default when unanswered)."""
    n = 1.0 if op.per_job else qty
    if op.qty_from:
        q = next(x for x in job.guided_form if x.key == op.qty_from)
        v = (answers or {}).get(op.qty_from)
        try:
            v = float(v)
        except (TypeError, ValueError):
            v = None
        if v is None or v < 0:
            v = float(q.default)
        n *= v
    return n


def estimate(job, qty, *, country="AT", condition="renovierung_leer",
             access="eg_oder_lift", tier="standard", hourly=None, answers=None):
    order = {"basic": 0, "standard": 1, "premium": 2}
    want = order[tier]
    # The rate class, where the job names one (`rate_trade`, Wave B): a
    # Glaser or a mowing round is not priced at the window fitter's or the
    # paving crew's rate. The estimator reads the same field.
    h_lo, h_hi = hourly or HOURLY[country][getattr(job, "rate_trade", "") or job.trade]
    cu_lo, cu_hi = COND_UPLIFT[condition]
    au_lo, au_hi = ACCESS_UPLIFT[access]
    su_lo, su_hi = COND_SETUP_ADD[condition] if getattr(job, "messy", True) else (0.0, 0.0)
    vu, vm, dropped, no_disposal = _variant(
        job, answers, {"condition": condition, "access": access})
    gated = {k for q in job.guided_form for keys in q.adds.values() for k in keys}
    up_lo = min(1 + cu_lo + au_lo + vu[0], MAX_UPLIFT)
    up_hi = min(1 + cu_hi + au_hi + vu[1], MAX_UPLIFT)
    mf_lo, mf_hi = max(1 + vm[0], 0.0), max(1 + vm[1], 0.0)

    work_lo = work_hi = 0.0
    mat_lo = mat_hi = 0.0
    debris_lo = debris_hi = 0.0
    disp_lo = disp_hi = 0.0
    lines = []
    containers = set()
    for op in job.operations:
        # An `optional` operation an answer can add (`adds`) is governed by
        # that answer: `_variant` drops it unless the answer was given.
        if order[op.tier_min] > want or op.key in dropped or (
                op.optional and op.key not in gated):
            continue
        # A fee that only applies out of hours (the Notdienst-Anfahrt) is not
        # part of the weekday price the bands describe.
        if op.only_if:
            continue
        # Travel and offsite work take the same time whatever the site is like
        # (contract §4): no condition, access or answer uplift.
        ul, uh = (1.0, 1.0) if op.uplift_exempt else (up_lo, up_hi)
        oq = op_qty(job, op, qty, answers)
        wl = oq * op.hours_per_unit[0] * ul
        wh = oq * op.hours_per_unit[1] * uh
        if op.container and op.container in CONTAINER_FEE.get(country, {}) and any(op.debris_kg_per_unit):
            containers.add(op.container)
        ml = oq * op.material_per_unit[0] * (1 + op.waste_factor) * mf_lo
        mh = oq * op.material_per_unit[1] * (1 + op.waste_factor) * mf_hi
        work_lo += wl; work_hi += wh; mat_lo += ml; mat_hi += mh
        d_lo, d_hi = ((0.0, 0.0) if op.key in no_disposal
                      else (oq * op.debris_kg_per_unit[0],
                            oq * op.debris_kg_per_unit[1]))
        debris_lo += d_lo; debris_hi += d_hi
        rate = DISPOSAL_PER_T[country].get(op.debris_type,
                                           DISPOSAL_PER_T[country]["bauschutt"])
        disp_lo += d_lo / 1000 * rate[0]
        disp_hi += d_hi / 1000 * rate[1]
        lines.append((op, (wl, wh), (ml, mh)))

    setup = (job.setup_hours[0] + su_lo, job.setup_hours[1] + su_hi)
    hours = (work_lo + setup[0], work_hi + setup[1])
    labour = (hours[0] * h_lo, hours[1] * h_hi)
    # One skip per quote, however many operations fill it (contract §3). The
    # rent is counted for one day: the KAEV day rate is 2.21 EUR, so the
    # number of days barely moves a band.
    for c in sorted(containers):
        fee = CONTAINER_FEE[country][c]
        disp_lo += fee["per_container"] + fee["per_day"]
        disp_hi += fee["per_container"] + fee["per_day"]
    disposal = (disp_lo, disp_hi)
    total = (labour[0] + mat_lo + disposal[0], labour[1] + mat_hi + disposal[1])
    return {"job": job, "qty": qty, "hours": hours, "setup": setup,
            "labour": labour, "material": (mat_lo, mat_hi),
            "debris_kg": (debris_lo, debris_hi), "disposal": disposal,
            "total": total, "per_unit": (total[0]/qty, total[1]/qty), "lines": lines}

def validate(job, *, country="AT", condition="renovierung_leer"):
    """Does this job land inside its published market band at typical size?"""
    band = job.market_band_at if country == "AT" else job.market_band_de
    if not band:
        return None
    lo_q, hi_q = job.typical_size
    # A "total" band is quoted per piece — one window, one WC — so it must be
    # checked at qty 1. Checking at mid-size would compare a four-window job
    # against a one-window band and fail every time.
    mid_q = 1.0 if job.band_basis == "total" else (lo_q + hi_q) / 2
    if job.band_basis == "per_unit":
        # Published per-unit rates are averages over typical, larger jobs where
        # the contractor's setup is already amortised. Check there.
        mid_q = hi_q
    r = estimate(job, mid_q, country=country, condition=condition)
    pu = r["per_unit"]
    # Overlap is too weak a test: a range of 5..18 "overlaps" a band of 7..12
    # while being wrong at both ends. The MIDPOINT must sit inside the band —
    # that is the number a pro would actually quote.
    mid = (pu[0] + pu[1]) / 2
    overlap = band[0] <= mid <= band[1]
    return {"job": job.key, "country": country, "qty": mid_q, "mid": mid,
            "estimate": pu, "band": band, "ok": overlap,
            "hours": r["hours"], "total": r["total"]}
