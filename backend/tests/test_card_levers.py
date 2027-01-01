"""The calculator card's price levers and its band check (catalogue E3, E5).

E3: the card filtered Zustand (condition) and Zugang (access) out of the form,
so every quote went out at the seeded defaults — an empty flat with a lift —
and an occupied Altbau up a narrow stair was ×1.37–1.48 too cheap. The
frontend now renders them (see frontend/src/pages/pro/estimateCardLogic.js
and its .test.mjs, which runs the same check against the JS); this side
checks what the card relies on: every offered job's survey asks them, the
answers it sends reach the price, and each option's effect comes back in the
money the card shows (`lines_net`).

E3 also: maler `moebel` "Voll möbliert" added +15–28 % on top of an occupied
condition that already prices the furniture. It is void there now.

E5: the card held per-piece (`total`) bands against multi-piece totals, so
eight templates opened "über dem Band" untouched. The card now divides by the
quantity for both bases, which is what `tools/catalogue/engine.validate`
checks the bands at.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "catalogue"))

from services import estimate_breakdown, estimator  # noqa: E402

OFFERED = [j["key"] for j in estimator.jobs()]
LEVERS = ("condition", "access")


def _defaults(form, with_qty=True):
    out = {}
    for q in form:
        if q.get("is_quantity") and not with_qty:
            continue
        if q.get("default") is not None:
            out[q["key"]] = q["default"]
    return out


@pytest.mark.parametrize("job_key", OFFERED)
def test_every_offered_job_asks_and_prices_its_levers(job_key):
    job = estimator.get_job(job_key)
    form = estimator.survey(job_key)["form"]
    asked = {q["affects"]: q for q in form if q.get("affects") in LEVERS}
    for lever in LEVERS:
        if estimator.axis_for(job, lever):
            assert lever in asked, f"{job_key}: {lever} axis set but not asked"
    answers = _defaults(form)
    for c in ("AT", "DE"):
        r = estimator.estimate(job_key, answers, country=c)
        bd = estimate_breakdown.build(job_key, answers, r["answers_applied"], form, country=c)
        for lever, q in asked.items():
            assert q["key"] in r["answers_applied"], f"{job_key}: {lever} not applied"
            alts = bd["alternatives"].get(q["key"])
            assert alts and len(alts) == len(q["options"]), f"{job_key}: no alternatives"
            for a in alts:
                assert isinstance(a["lines_net"], float)
            sel = next(a for a in alts if a["selected"])
            assert sel["lines_net"] == pytest.approx(r["lines_net"], abs=0.01)
            assert sel["lines_delta"] == 0


def test_altbau_and_narrow_stair_move_the_painting_price():
    """The reproduction from eng-01: the levers are worth most of the gap."""
    base = {"flaeche": 50, "untergrund": "putz_gestrichen", "moebel": "leer",
            "condition": "renovierung_leer", "access": "eg_oder_lift"}
    lo = estimator.estimate("maler.innenanstrich", base, country="AT")["lines_net"]
    hi = estimator.estimate("maler.innenanstrich",
                            {**base, "condition": "altbau_bewohnt", "access": "enge_treppe"},
                            country="AT")["lines_net"]
    assert 1.37 <= hi / lo <= 1.6


@pytest.mark.parametrize("job_key", [j["key"] for j in estimator.jobs()
                                     if any(q["key"] == "moebel" and q.get("uplift_void_if")
                                            for q in j.get("guided_form") or [])])
def test_furniture_is_not_counted_twice_in_an_occupied_flat(job_key):
    form = estimator.survey(job_key)["form"]
    a = _defaults(form)

    def net(**kw):
        return estimator.estimate(job_key, {**a, **kw}, country="AT")["lines_net"]

    # Empty flat: the furniture answer still costs what it did.
    assert net(condition="renovierung_leer", moebel="voll") > net(condition="renovierung_leer")
    # Occupied: the condition uplift already covers it.
    for cond in ("renovierung_bewohnt", "altbau_bewohnt"):
        assert net(condition=cond, moebel="voll") == pytest.approx(net(condition=cond, moebel="leer"))
        assert net(condition=cond, moebel="teilweise") == pytest.approx(net(condition=cond))
    r = estimator.estimate(job_key, {**a, "condition": "altbau_bewohnt", "moebel": "voll"})
    assert "moebel" not in r["answers_applied"]


def test_the_harness_voids_the_same_uplift():
    """tools/catalogue/engine.py must agree, or the band check drifts."""
    import engine  # noqa: E402
    from alljobs import ALL_JOBS  # noqa: E402
    job = next(j for j in ALL_JOBS if j.key == "maler.innenanstrich")
    for cond, voided in (("renovierung_leer", False), ("altbau_bewohnt", True)):
        plain = engine.estimate(job, 50, condition=cond, answers={"moebel": "leer"})["total"]
        full = engine.estimate(job, 50, condition=cond, answers={"moebel": "voll"})["total"]
        assert (plain == full) is voided


def _band_value(r):
    """The card's rule (frontend/src/pages/pro/estimateCardLogic.js).

    On the work without the Mindesteinsatz top-up (Wave B, E6): that line is
    a per-visit floor, not a price per piece, and the card's band reads the
    same figure (`positionLines().workNet`)."""
    return r["lines_net_before_minimum"] / r["qty"]


# Montage audit: the insect screen is no longer one of them. Its range priced
# the screen with fitting; the job now opens on fitting alone and has no range.
NAMED = ("maler.holzfenster_streichen", "elektrik.rauchmelder", "elektrik.datendose",
         "elektrik.smarthome", "montage.regal",
         "elektrik.e_befund", "elektrik.verteiler_klein")


@pytest.mark.parametrize("job_key", OFFERED)
def test_untouched_default_is_never_over_a_per_piece_band_because_of_the_basis(job_key):
    form = estimator.survey(job_key)["form"]
    for c in ("AT", "DE"):
        r = estimator.estimate(job_key, _defaults(form), country=c)
        if r["market_band"] is None:
            # Wave D: a job priced for one country only (the Zählerschrank).
            continue
        lo, hi = r["market_band"]
        if r["band_basis"] == "total":
            assert _band_value(r) <= hi, (
                f"{job_key} {c}: {_band_value(r):.2f} per piece over {hi}")


@pytest.mark.parametrize("job_key", NAMED)
def test_the_reported_templates_open_inside_or_under(job_key):
    assert job_key in OFFERED
    form = estimator.survey(job_key)["form"]
    for c in ("AT", "DE"):
        r = estimator.estimate(job_key, _defaults(form), country=c)
        if job_key in ("elektrik.e_befund", "elektrik.verteiler_klein"):
            # Since the data fix (int-04) the Befund is one per installation,
            # so there is no multi-piece default left to compare. The same
            # since catalogue Wave C (elek-06) for the Verteiler extension: one
            # job, with the circuits as the quantity of their own position.
            assert r["qty"] == 1
            assert _band_value(r) <= r["market_band"][1]
            continue
        assert r["qty"] > 1, "the report was about multi-piece defaults"
        # All eight used to read "über dem Band" in AT on the whole net. The
        # Wave A data fixes (int-04, elek-06 setup) moved e_befund and
        # verteiler_klein inside on the whole net too, so only the per-piece
        # reading below is asserted.
        assert _band_value(r) <= r["market_band"][1]
