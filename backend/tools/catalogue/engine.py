"""Estimator + band validation harness."""
import math

from schema import (material, COND_UPLIFT, COND_SETUP_ADD, ACCESS_UPLIFT, HOURLY,
                    DISPOSAL_PER_T, BAUSCHUTT_KG_PER_M3, CONTAINER_FEE,
                    VAT_STANDARD, op_qty)
from services.answer_match import by_answer, without_ignored
from services.op_quantity import UNIT_100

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
    deb = [0.0, 0.0]
    dropped, no_disposal, added = set(), set(), set()
    # Wave E P03: ranges an answer scopes to named operations, per op key
    # (`material_uplift_ops`, `uplift_ops`), kept out of the pools above.
    scoped = {"uplift": {}, "material_uplift": {}}
    for q in job.guided_form:
        if q.key not in (answers or {}):
            continue
        given = answers[q.key]
        # Bool answers are keyed "True"/"False" in the tables, as in the
        # JSON; "ja", "false" and 1 read the same — one reader shared with
        # `_variant_effects` (services/answer_match.py, Wave C merge).
        def _get(table, q=q, given=given):
            return by_answer(q.type, table, given)
        # Mirrors the estimator: an uplift the condition/access answer
        # already prices is not added a second time.
        void = any((shared or {}).get(ax) in keys
                   for ax, keys in q.uplift_void_if.items())
        for name, table, ops_table, sink in (() if void else (
                ("uplift", q.uplift, q.uplift_ops, up),
                ("material_uplift", q.material_uplift, q.material_uplift_ops, mat))):
            rng = _get(table)
            if rng:
                ops = _get(ops_table)
                for target in ([scoped[name].setdefault(k, [0.0, 0.0]) for k in ops]
                               if ops else [sink]):
                    target[0] += rng[0]
                    target[1] += rng[1]
        # Wave D (gar-12): the tonnage follows the answer, in its own pool.
        rng = _get(q.debris_uplift)
        if rng:
            deb[0] += rng[0]
            deb[1] += rng[1]
        dropped.update(_get(q.drops) or ())
        no_disposal.update(_get(q.drops_disposal) or ())
        added.update(_get(q.adds) or ())
    # An operation that only an answer adds (`adds`) is out unless that
    # answer was given. Mirrors `_added_operations` in the estimator.
    gated = {k for q in job.guided_form for keys in q.adds.values() for k in keys}
    dropped |= gated - added
    debris = (max(1 + deb[0], 0.0), max(1 + deb[1], 0.0))
    return up, mat, dropped, no_disposal, added, debris, scoped


def _op_range(raw, extra, floor, cap):
    """`estimator._scoped`: an operation's own uplift range, the unclamped
    pool plus what an answer scoped to it, clamped as the pool is."""
    lo, hi = raw
    if extra:
        lo, hi = lo + extra[0], hi + extra[1]
    if cap is not None:
        lo, hi = min(lo, cap), min(hi, cap)
    if floor is not None:
        lo, hi = max(lo, floor), max(hi, floor)
    return lo, hi


def exempt_up(op, extra):
    """`estimator.exempt_up`: 1, or what an answer scoped to the line says."""
    return _op_range((1.0, 1.0), extra if op.answers_apply else None, 0.0, MAX_UPLIFT)


def estimate(job, qty, *, country="AT", condition="renovierung_leer",
             access="eg_oder_lift", tier="standard", hourly=None, answers=None):
    order = {"basic": 0, "standard": 1, "premium": 2}
    want = order[tier]
    answers = without_ignored(job.guided_form, answers or {})
    # The rate class, where the job names one (`rate_trade`, Wave B): a
    # Glaser or a mowing round is not priced at the window fitter's or the
    # paving crew's rate. The estimator reads the same field.
    h_lo, h_hi = hourly or HOURLY[country][getattr(job, "rate_trade", "") or job.trade]
    # A job with no condition or access axis carries no uplift for it
    # (Wave C merge; mirrors the estimator — the old default is folded into
    # those jobs' hours by `axes.fold_none_axis_uplift`).
    no_cond = getattr(job, "condition_axis", "gebaeude") == "none"
    no_acc = getattr(job, "access_axis", "gebaeude") == "none"
    cu_lo, cu_hi = (0.0, 0.0) if no_cond else COND_UPLIFT[condition]
    au_lo, au_hi = (0.0, 0.0) if no_acc else ACCESS_UPLIFT[access]
    su_lo, su_hi = (COND_SETUP_ADD[condition]
                    if getattr(job, "messy", True) and not no_cond else (0.0, 0.0))
    vu, vm, dropped, no_disposal, added, (df_lo, df_hi), scoped = _variant(
        job, answers, {"condition": condition, "access": access})
    up_lo = min(1 + cu_lo + au_lo + vu[0], MAX_UPLIFT)
    up_hi = min(1 + cu_hi + au_hi + vu[1], MAX_UPLIFT)
    mf_lo, mf_hi = max(1 + vm[0], 0.0), max(1 + vm[1], 0.0)

    work_lo = work_hi = 0.0
    # Wave C: hours priced at another trade's rate (`Operation.rate_trade`)
    # and their money, kept apart from the job's own rate.
    alt_h = [0.0, 0.0]
    alt_eur = [0.0, 0.0]
    mat_lo = mat_hi = 0.0
    debris_lo = debris_hi = 0.0
    disp_lo = disp_hi = 0.0
    lines = []
    containers = set()
    for op in job.operations:
        if order[op.tier_min] > want or op.key in dropped:
            continue
        # `optional` is out unless an answer adds it (`adds`, Wave C).
        if op.optional and op.key not in added:
            continue
        # A fee that only applies out of hours (the Notdienst-Anfahrt) is not
        # part of the weekday price the bands describe.
        if op.only_if:
            continue
        # Wave C: a position with its own quantity (`qty_from`), from the
        # same `op_qty` the estimator prices with.
        oq = op_qty(job, op, qty, answers)
        if oq <= 0:
            continue
        # Travel and offsite work take the same time whatever the site is like
        # (contract §4): no condition, access or answer uplift.
        s_up = scoped["uplift"].get(op.key)
        s_mat = scoped["material_uplift"].get(op.key)
        o_up = (_op_range((1 + cu_lo + au_lo + vu[0], 1 + cu_hi + au_hi + vu[1]),
                          s_up, None, MAX_UPLIFT) if s_up else (up_lo, up_hi))
        o_mf = (_op_range((1 + vm[0], 1 + vm[1]), s_mat, 0.0, None)
                if s_mat else (mf_lo, mf_hi))
        ul, uh = exempt_up(op, s_up) if op.uplift_exempt else o_up
        hf = (1.0 if op.sourced_hours
              else (getattr(job, "hours_factor", None) or {}).get(country, 1.0))
        wl = oq * op.hours_per_unit[0] * hf * ul
        wh = oq * op.hours_per_unit[1] * hf * uh
        if op.container and op.container in CONTAINER_FEE.get(country, {}) and any(op.debris_kg_per_unit):
            containers.add(op.container)
        mpu = material(op, country)
        ml = oq * mpu[0] * (1 + op.waste_factor) * o_mf[0]
        mh = oq * mpu[1] * (1 + op.waste_factor) * o_mf[1]
        work_lo += wl; work_hi += wh; mat_lo += ml; mat_hi += mh
        if op.rate_trade:
            r = HOURLY[country][op.rate_trade]
            alt_h[0] += wl; alt_h[1] += wh
            alt_eur[0] += wl * r[0]; alt_eur[1] += wh * r[1]
        d_lo, d_hi = ((0.0, 0.0) if op.key in no_disposal
                      else (oq * op.debris_kg_per_unit[0] * df_lo,
                            oq * op.debris_kg_per_unit[1] * df_hi))
        debris_lo += d_lo; debris_hi += d_hi
        rate = DISPOSAL_PER_T[country].get(op.debris_type,
                                           DISPOSAL_PER_T[country]["bauschutt"])
        disp_lo += d_lo / 1000 * rate[0]
        disp_hi += d_hi / 1000 * rate[1]
        lines.append((op, (wl, wh), (ml, mh)))

    hf = (getattr(job, "hours_factor", None) or {}).get(country, 1.0)
    hf = 1.0 if getattr(job, "setup_sourced", False) else hf
    setup = (job.setup_hours[0] * hf + su_lo, job.setup_hours[1] * hf + su_hi)
    hours = (work_lo + setup[0], work_hi + setup[1])
    labour = ((hours[0] - alt_h[0]) * h_lo + alt_eur[0],
              (hours[1] - alt_h[1]) * h_hi + alt_eur[1])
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

def _mid(pair):
    return (float(pair[0]) + float(pair[1])) / 2


def _r2(x):
    return round(float(x), 2)


def _q(oq, op):
    """The quantity as printed (`estimator._qty_places`)."""
    return round(float(oq), 3 if op.unit == UNIT_100 else 2)


def lines_net(job, qty, *, country="AT", answers=None):
    """What the positions `services.estimator.estimate` writes come to, net,
    before the Mindesteinsatz top-up — its `lines_net_before_minimum`, on the
    generator's dataclasses, at the weekday rate and the default condition
    and access.

    `estimate` above is the generator's *range* model: cheapest rate times
    fastest hours to dearest rate times slowest, a skip priced for one day of
    hire, fixed fees ignored. That is what `labour_variance` and
    `small_job_premium` describe, and it is not what the app quotes. The app
    prices one line per operation at the MIDDLE of the hours and of the
    regional rate, rounded to the cent, and the market bands are checked on
    the sum of those lines (E10, int-09). This mirrors that arithmetic line by
    line; `tests/test_catalogue_sources.py` holds the two to 0.5 % on every
    job and country (E20).
    """
    answers = dict(answers or {})
    # `derive` (Wave C, mal-07): an answer read off the quantity.
    for q in job.guided_form:
        if "qty_at_least" in (q.derive or {}):
            answers[q.key] = qty >= float(q.derive["qty_at_least"])
    answers = without_ignored(job.guided_form, answers)
    no_cond = getattr(job, "condition_axis", "gebaeude") == "none"
    no_acc = getattr(job, "access_axis", "gebaeude") == "none"
    condition = None if no_cond else "renovierung_leer"
    access = None if no_acc else "eg_oder_lift"
    cu = (0.0, 0.0) if no_cond else COND_UPLIFT[condition]
    au = (0.0, 0.0) if no_acc else ACCESS_UPLIFT[access]
    su = (COND_SETUP_ADD[condition] if getattr(job, "messy", True) and not no_cond
          else (0.0, 0.0))
    # Wave D merge: `debris_uplift` (newbuild, gar-12) scales the tonnage
    # in its own pool, as `estimator._debris_effects` does.
    vu, vm, dropped, no_disposal, added, df, scoped = _variant(
        job, answers, {"condition": condition, "access": access})
    up_lo = min(1 + cu[0] + au[0] + vu[0], MAX_UPLIFT)
    up_hi = min(1 + cu[1] + au[1] + vu[1], MAX_UPLIFT)
    lab_up = (up_lo + up_hi) / 2
    mat_up = (max(1 + vm[0], 0.0) + max(1 + vm[1], 0.0)) / 2
    rates = HOURLY[country]
    rt = getattr(job, "rate_trade", "") or ""
    h_mid = _mid(rates.get(rt) or rates[job.trade])

    hf = (getattr(job, "hours_factor", None) or {}).get(country, 1.0)
    shf = 1.0 if getattr(job, "setup_sourced", False) else hf
    setup = (job.setup_hours[0] * shf + su[0], job.setup_hours[1] * shf + su[1])
    total = _r2(_mid(setup)) * _r2(h_mid)
    disp = [0.0, 0.0]
    containers = {}
    fees = []
    order = {"basic": 0, "standard": 1, "premium": 2}
    for op in job.operations:
        if order[op.tier_min] > order["standard"]:
            continue
        if op.optional and op.key not in added:
            continue
        if op.key in dropped:
            continue
        oq = op_qty(job, op, qty, answers)
        if op.fee_net:
            if op.only_if == "notdienst":
                continue
            fee = op.fee_net.get(country)
            if fee and float(fee[1]) > 0:
                fees.append(_mid(fee))
            if not any(op.hours_per_unit) and not any(op.material_per_unit):
                continue
        elif oq <= 0 or op.only_if == "notdienst":
            continue
        if oq <= 0:
            continue
        own = rates.get(op.rate_trade) if op.rate_trade else None
        rate = _mid(own) if own else h_mid
        # Wave E P03: plus what an answer scoped to this operation alone.
        s_up = scoped["uplift"].get(op.key)
        s_mat = scoped["material_uplift"].get(op.key)
        o_lab = (sum(_op_range((1 + cu[0] + au[0] + vu[0], 1 + cu[1] + au[1] + vu[1]),
                               s_up, None, MAX_UPLIFT)) / 2 if s_up else lab_up)
        o_mat = (sum(_op_range((1 + vm[0], 1 + vm[1]), s_mat, 0.0, None)) / 2
                 if s_mat else mat_up)
        up = _mid(exempt_up(op, s_up)) if op.uplift_exempt else o_lab
        if any(op.hours_per_unit):
            total += _q(oq, op) * _r2(_mid(op.hours_per_unit) * (1.0 if op.sourced_hours else hf) * up * rate)
        if any(op.material_per_unit):
            total += _q(oq, op) * (1 + op.waste_factor) * _r2(_mid(material(op, country)) * o_mat)
        d = ((0.0, 0.0) if op.key in no_disposal
             else (oq * op.debris_kg_per_unit[0] * df[0], oq * op.debris_kg_per_unit[1] * df[1]))
        tpt = DISPOSAL_PER_T[country].get(op.debris_type, DISPOSAL_PER_T[country]["bauschutt"])
        disp[0] += d[0] / 1000 * tpt[0]
        disp[1] += d[1] / 1000 * tpt[1]
        fee = CONTAINER_FEE.get(country, {}).get(op.container) if op.container else None
        if fee and d[1] > 0:
            # The estimator's `container_price`: per container plus the hire
            # days the entry states (none, so 0); one skip per `capacity_m3`
            # of goods measured in m³ (svc-13).
            # By volume or by weight, whichever needs more (`skip_load`).
            price = float(fee["per_container"]) + float(fee.get("days", 0)) * float(fee["per_day"])
            m3, kg = containers.get(op.container, (price, 0.0, 0.0))[1:]
            containers[op.container] = (price, m3 + (qty if op.unit in ("m3", "m³") else 0.0),
                                        kg + (d[0] + d[1]) / 2)
    if disp[1] > 0:
        total += _r2(_mid(disp))
    if containers:
        def _n(size):
            fee, (_, m3, kg) = CONTAINER_FEE[country][size], containers[size]
            load = max((have / fee[f] for have, f in ((m3, "capacity_m3"), (kg, "payload_kg"))
                        if fee.get(f) and have > 0), default=0.0)
            return max(1, math.ceil(round(load, 4) - 1e-6))
        size = max(containers, key=lambda s: containers[s][0] * _n(s))
        total += _n(size) * _r2(containers[size][0])
    total += sum(_r2(f) for f in fees)
    return total


def app_open_qty(job):
    """The quantity the app opens a job with (`estimator.app_open_qty`)."""
    return 1.0 if job.band_basis == "total" else _mid(job.typical_size)


def band_answer(job, answers):
    """`estimator.band_answer`: the (question key, answer) whose
    `band_by_answer` entry the answers select, or None (Wave E P03)."""
    table = getattr(job, "band_by_answer", None) or {}
    if not table or not answers:
        return None
    answers = without_ignored(job.guided_form, answers)
    form = {q.key: q for q in job.guided_form}
    for qk, rows in table.items():
        if qk not in answers or qk not in form:
            continue
        for stored in rows:
            if by_answer(form[qk].type, {stored: True}, answers[qk]):
                return qk, stored
    return None


def band_net(job, country, answers=None):
    """The job's market band in `country`, net (E18): a band recorded as gross
    (`JobType.band_vat`) is divided by the country's standard rate from the
    app's tax table (`services.tax_rules.RATES`, AT 20 %, DE 19 %), because
    every figure it is compared with is net. With `answers`, the band an
    answer selects (`band_by_answer`, Wave E P03)."""
    band = job.market_band_at if country == "AT" else job.market_band_de
    picked = band_answer(job, answers)
    if picked:
        band = (job.band_by_answer[picked[0]][picked[1]] or {}).get(country)
    if not band:
        return None
    if (getattr(job, "band_vat", None) or {}).get(country) == "gross":
        f = VAT_STANDARD[country]
        return (round(band[0] / f, 2), round(band[1] / f, 2))
    return tuple(band)


def band_check(job, country="AT", answers=None):
    """`services.estimator.band_check` on the generator's dataclasses: the
    positions at the size the app opens with, per unit of the quantity axis,
    against the net band. None when the job has no band in `country`. With
    `answers`, at those answers and against the band they select."""
    band = band_net(job, country, answers)
    if not band:
        return None
    qty = app_open_qty(job)
    value = lines_net(job, qty, country=country, answers=answers) / qty
    out = {"job": job.key, "country": country, "qty": qty, "value": round(value, 2),
           "band": list(band), "ok": band[0] <= value <= band[1]}
    if answers:
        out["answers"] = dict(answers)
    return out


def band_checks(job, country="AT"):
    """`estimator.band_checks`: the default check plus one per
    `band_by_answer` entry with that answer given (Wave E P03)."""
    out = [r for r in [band_check(job, country)] if r]
    form = {q.key: q for q in job.guided_form}
    for qk, rows in (getattr(job, "band_by_answer", None) or {}).items():
        for stored in rows:
            given = stored
            if form[qk].type == "bool" and not isinstance(stored, bool):
                given = {"True": True, "False": False}.get(str(stored), stored)
            r = band_check(job, country, {qk: given})
            if r:
                out.append(r)
    return out


def validate(job, *, country="AT"):
    """Does this job land inside its market band, measured the way the app
    measures it? (E20)

    This used to check the midpoint of the range model at the TOP of the
    typical size, with the rate band's ends and no fixed fees, while the app
    checked the lines it writes at the size it opens with. The two agreed on
    every band only by coincidence; now this is `band_check`.
    """
    return band_check(job, country)
