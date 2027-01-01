"""E1 and E2: a learned rate belongs to one job, and Notdienst is an uplift.

E1. Rate keys were `{trade}.{op}`, shared by 104 of the 149 jobs with
different units and sizes. One accepted Badsanierung priced the next WC swap at
3,790.63 instead of 425.83; one pool made a patio 11x dearer; one
Grundreinigung per m² priced a Hausbetreuung visit at 14 EUR. Keys are now
`{job_key}.{op}`; only `{trade}.stundensatz` and `{trade}.entsorgung` are
shared, on purpose, and a rate in a different unit from its line is refused.

E2. A night call-out was priced at the Notdienst rate with an uplift of 1 on
the setup line, so accepting one taught 142.50 EUR/h as the weekday rate
(Türöffnung x3.06 afterwards), and on the pro's own rates the night cost the
same as the day while the note still promised surcharges.

These run the real `repositories.rates.learn_from_quote` against the fake
connection from test_base_rate_learning (no database) and feed what it
learned back into the estimator. Runs under pytest and as a script.
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from repositories import rates  # noqa: E402
from services import estimator as E  # noqa: E402
from test_base_rate_learning import FakeCon, close  # noqa: E402

TRADE_WIDE = (".stundensatz", ".entsorgung")


def learned_from(est, scale=1.0, quote_id="q1", con=None):
    """What accepting `est` teaches, with every price scaled by `scale`."""
    con = con or FakeCon([])
    lines = [dict(ln) for ln in est["lines"]]
    for ln in lines:
        ln["unit_price"] = round(ln["unit_price"] * scale, 2)
    con.quote_lines = lines
    asyncio.run(rates.learn_from_quote(con, "pro", quote_id))
    return con


def all_jobs():
    return E.jobs(include_hidden=True)


# ── E1: job-scoped keys ─────────────────────────────────────────────────

def test_no_rate_key_is_shared_between_jobs_except_the_trade_wide_two():
    owner = {}
    for job in all_jobs():
        est = E.estimate(job["key"], {}, country="AT")
        for ln in est["lines"]:
            k = ln["rate_key"]
            if k.endswith(TRADE_WIDE) and k.count(".") == 1:
                continue
            # The Mindesteinsatz (per trade) and the container (per size) are
            # shared by design and never learned (Wave B), so they cannot
            # carry one job's price into another.
            if E.never_learned(k) and not k.startswith(job["key"] + "."):
                continue
            assert k.startswith(job["key"] + "."), (job["key"], k)
            assert owner.setdefault(k, job["key"]) == job["key"], (k, owner[k], job["key"])


def test_every_rate_key_has_one_unit():
    units = {}
    for job in all_jobs():
        for ln in E.estimate(job["key"], {}, country="AT")["lines"]:
            u = E.norm_unit(ln["unit"])
            assert units.setdefault(ln["rate_key"], u) == u, ln["rate_key"]
            if E.never_learned(ln["rate_key"]):
                continue   # not in the index: nothing is learned under it
            assert E.norm_unit(E.rate_key_index()[ln["rate_key"]]["unit"]) == u


def test_learning_from_any_job_never_reprices_another():
    """Every job learned at twice the catalogue price, all at once; every
    other job must still price exactly as cold. The trade-wide hourly and
    disposal rates are left out: sharing those is the point of them."""
    learned = {}
    by_job = {}
    for job in all_jobs():
        con = learned_from(E.estimate(job["key"], {}, country="AT"), scale=2.0,
                           quote_id=job["key"])
        mine = {k: v for k, v in con.rates.items()
                if not (k.endswith(TRADE_WIDE) and k.count(".") == 1)}
        by_job[job["key"]] = mine
        learned.update(mine)
    assert len(learned) > 400
    moved = []
    for job in all_jobs():
        others = {k: v for k, v in learned.items() if k not in by_job[job["key"]]}
        cold = E.estimate(job["key"], {}, country="AT")["lines_net"]
        warm = E.estimate(job["key"], {}, country="AT", rates=others)
        if abs(warm["lines_net"] - cold) > 0.01 or warm["rates_applied"]:
            moved.append((job["key"], cold, warm["lines_net"]))
    assert not moved, moved[:5]


def test_the_reviewers_cases():
    def after(a, b, a_answers=None, b_answers=None):
        rc = learned_from(E.estimate(a, a_answers or {}, country="AT")).rates
        cold = E.estimate(b, b_answers or {}, country="AT")["lines_net"]
        warm = E.estimate(b, b_answers or {}, country="AT", rates=rc)["lines_net"]
        return cold, warm

    for a, b, aa, ba in [
        ("sanitaer.bad_komplett", "sanitaer.wc_tauschen", None, None),     # was 425.83 -> 3,790.63
        ("sanitaer.bad_komplett", "sanitaer.armatur", None, None),         # was 199.98 -> 3,698.10
        ("sanitaer.therme_tausch", "sanitaer.boiler", None, None),         # was x2.47
        ("garten.pool", "garten.pflaster", None, None),                    # was x11.06
        ("garten.pool", "garten.beet_anlegen", None, None),                # was x13.88
        ("reinigung.grundreinigung", "reinigung.hausbetreuung", {"flaeche": 95}, None),
        ("reinigung.grundreinigung", "reinigung.unterhalt_buero", {"flaeche": 95},
         {"flaeche": 240}),
        ("maler.tuer_lackieren", "maler.spachteln_q3", None, None),        # was x3.20
    ]:
        cold, warm = after(a, b, aa, ba)
        assert close(warm, cold, tol=0.0005), (a, b, cold, warm)


def test_the_same_job_still_learns():
    est = E.estimate("sanitaer.wc_tauschen", {}, country="AT")
    learned = learned_from(est, scale=1.2).rates
    assert "sanitaer.wc_tauschen.montage" in learned
    warm = E.estimate("sanitaer.wc_tauschen", {}, country="AT", rates=learned)
    # Every line but disposal. Wave B folds the WC's 2-5 EUR of disposal into
    # the setup (catalogue FOLD_DISPOSAL), so there may be no disposal line.
    priced = [ln for ln in warm["lines"] if ln["kind"] != "disposal"]
    assert warm["rates_applied"] == len(priced)
    assert close(warm["lines_net"], est["lines_net"] * 1.2, tol=0.02)


def test_a_rate_in_another_unit_is_refused():
    est = E.estimate("reinigung.hausbetreuung", {}, country="AT")
    key = next(ln["rate_key"] for ln in est["lines"] if ln["unit"] == "Stk")
    wrong = E.estimate("reinigung.hausbetreuung", {}, country="AT",
                       rates={key: {"amount": 3.18, "unit": "m2"}})
    assert wrong["lines_net"] == est["lines_net"]
    assert wrong["rates_refused"] == [key] and wrong["rates_applied"] == 0
    right = E.estimate("reinigung.hausbetreuung", {}, country="AT",
                       rates={key: {"amount": 50.0, "unit": "Stk"}})
    assert right["rates_applied"] == 1 and right["rates_refused"] == []
    # Spelling is not a different unit.
    m2 = E.estimate("reinigung.grundreinigung", {}, country="AT")
    k2 = next(ln["rate_key"] for ln in m2["lines"] if ln["unit"] == "m2")
    ok = E.estimate("reinigung.grundreinigung", {}, country="AT",
                    rates={k2: {"amount": 3.0, "unit": "m²"}})
    assert ok["rates_applied"] == 1
    # The hourly rate is per hour; a figure stored per piece does not price it.
    hourly = E.estimate("reinigung.grundreinigung", {}, country="AT",
                        rates={"reinigung.stundensatz": {"amount": 99.0, "unit": "Stk"}})
    assert hourly["rates_refused"] == ["reinigung.stundensatz"]


def test_old_trade_wide_keys_and_edited_units_do_not_teach():
    est = E.estimate("sanitaer.wc_tauschen", {}, country="AT")
    lines = [dict(ln) for ln in est["lines"]]
    for ln in lines:
        if ln["rate_key"] == "sanitaer.wc_tauschen.montage":
            ln["rate_key"] = "sanitaer.montage"            # a pre-083 key
        elif ln["rate_key"] == "sanitaer.wc_tauschen.demontage":
            ln["unit"] = "h"                               # unit edited in the editor
    con = FakeCon(lines)
    asyncio.run(rates.learn_from_quote(con, "pro", "q1"))
    assert "sanitaer.montage" not in con.rates
    assert "sanitaer.wc_tauschen.demontage" not in con.rates
    assert "sanitaer.wc_tauschen.dichtheit" in con.rates
    assert "sanitaer.stundensatz" in con.rates


def test_keys_fit_the_column():
    # quote_routes.QuoteLineIn.rate_key is max_length=120.
    assert max(len(k) for k in E.rate_key_index()) <= 120


# ── E2: Notdienst is an uplift ──────────────────────────────────────────

NIGHT = {"zeit": "nacht_sonntag"}
DAY = {"zeit": "regulaer"}
EMERGENCY_JOBS = [j["key"] for j in all_jobs() if j.get("emergency_capable")]


def _answers(job_key, night):
    form = {q["key"] for q in E.get_job(job_key).get("guided_form") or []}
    if "zeit" in form:
        return dict(NIGHT if night else DAY)
    return {"emergency": night}


def test_a_night_quote_teaches_the_weekday_rates():
    assert len(EMERGENCY_JOBS) >= 5
    for job in EMERGENCY_JOBS:
        for country in ("AT", "DE"):
            night = learned_from(E.estimate(job, _answers(job, True), country=country)).rates
            day = learned_from(E.estimate(job, _answers(job, False), country=country)).rates
            # Wave C (san-07): the Rohrbruch's make-safe line is priced only
            # at night (`only_if="notdienst"`); every line both quotes share
            # teaches the same weekday rate.
            assert day.keys() <= night.keys()
            assert night.keys() - day.keys() <= {"sanitaer.rohrbruch.absichern",
                                                 "sanitaer.rohrbruch.zweite_anfahrt",
                                                 # Holz audit: the opening is made
                                                 # safe at night, the pane follows.
                                                 "glaser.scheibe.notverglasung",
                                                 "glaser.scheibe.notverglasung.material",
                                                 "glaser.scheibe.zweite_anfahrt"}
            for k in day:
                assert close(night[k], day[k], tol=0.002), (job, country, k, night[k], day[k])


def test_the_weekday_after_an_accepted_night_quote():
    # Was 1,409.55 for the Rohrbruch (x1.49) and 359.38 for the Türöffnung (x3.06).
    for job in ("sanitaer.rohrbruch", "schluessel.tueroeffnung", "sanitaer.notdienst_anfahrt"):
        learned = learned_from(E.estimate(job, NIGHT, country="AT")).rates
        cold = E.estimate(job, DAY, country="AT")["lines_net"]
        warm = E.estimate(job, DAY, country="AT", rates=learned)["lines_net"]
        assert close(warm, cold, tol=0.0005), (job, cold, warm)


def test_catalogue_priced_night_quotes_do_not_move():
    est = E.estimate("sanitaer.rohrbruch", NIGHT, country="AT")
    # Wave B (catalogue 4.1 rates, engine E2/E10): AT Sanitär 77-125 (mid 101)
    # and `notdienst_factors` AT nacht_sonntag 1.9-2.3 (mid 2.1) in every
    # labour line's uplift. The range is one rate times the hours spread.
    # Wave C (san-07): was 1,917.86 [1,102.68, 2,800.96] with every repair
    # line at x2.1. At night the plumber makes safe (a night-only line at the
    # factor); locating, opening and the repair follow on a working day and
    # keep the weekday rate.
    # Sanitär audit: + 65.65, the second trip for the repair on a working day.
    assert est["lines_net"] == 1570.6 and est["total_net"] == [955.22, 2231.57]
    by = {ln["rate_key"].rsplit(".", 1)[-1]: ln for ln in est["lines"]}
    assert by["absichern"]["uplift"] >= 2.1
    assert all(by[k]["uplift"] < 1.3 for k in ("ortung", "oeffnen", "reparatur"))
    # The Notdienst-Anfahrt fee (70-100, line at 85) is the night premium on
    # the call-out, so the setup line, which includes the drive, stays at the
    # weekday rate; the labour lines carry the factor.
    setup = est["lines"][0]
    assert setup["rate_key"] == "sanitaer.stundensatz"
    assert setup["unit_price"] == 101.0 and setup["uplift"] == 1.0
    assert [ln["unit_price"] for ln in est["lines"]
            if ln.get("line_role") == E.ROLE_NOTDIENST_FEE] == [85.0]
    assert est["notdienst_factor"] == 2.1
    assert E.estimate("sanitaer.rohrbruch", DAY, country="AT")["notdienst_factor"] == 1.0


def test_night_costs_more_on_own_rates_and_own_hourly_too():
    # Wave C (san-07): the Rohrbruch now keeps the weekday rate on its repair
    # lines and prices a night-only make-safe instead (tested in
    # test_sanitaer_wave_c.py); the WC blockage is a call-out whose every
    # line is done at night, which is what this test is about.
    job = "sanitaer.rohrreinigung_wc"
    day_rates = learned_from(E.estimate(job, DAY, country="AT")).rates
    f = 2.1   # notdienst_factors AT nacht_sonntag, mid
    for kw in ({"hourly": (85, 85)}, {"rates": day_rates}):
        day = E.estimate(job, DAY, country="AT", **kw)
        night = E.estimate(job, NIGHT, country="AT", **kw)
        # The setup line is left out: beside the Notdienst-Anfahrt fee it
        # stays at the weekday rate (see above).
        labour = lambda e: sum(ln["qty"] * ln["unit_price"] for ln in e["lines"]  # noqa: E731
                               if ln["kind"] in ("labor", "travel")
                               and ln.get("line_role") != E.ROLE_SETUP)
        assert close(labour(night), labour(day) * f, tol=0.002), kw
        assert night["lines_net"] > day["lines_net"] * 1.4
        assert "zeit" in night["answers_applied"]
    # With the own hourly rate the range moves as well (was identical).
    d = E.estimate(job, DAY, country="AT", hourly=(85, 85))["total_net"]
    n = E.estimate(job, NIGHT, country="AT", hourly=(85, 85))["total_net"]
    assert n[0] > d[0] * 1.4 and n[1] > d[1] * 1.4


def test_the_note_says_included_and_only_when_applied():
    note = E.catalogue()["notes"]["nacht_zuschlag"]["de"]
    assert "enthalten" in note and "gelten Zuschläge" not in note
    for job in EMERGENCY_JOBS:
        night = E.estimate(job, _answers(job, True), country="AT")
        day = E.estimate(job, _answers(job, False), country="AT")
        assert "nacht_zuschlag" in [n["key"] for n in night["notes"]], job
        assert "nacht_zuschlag" not in [n["key"] for n in day["notes"]], job
        assert all(n["key"] != "nacht_zuschlag"
                   for n in E.survey(job)["always_notes"]), job


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"  ok   {name}")
            except AssertionError as exc:
                fails += 1
                print(f"  FAIL {name}: {exc}")
    print("ALL PASS" if not fails else f"{fails} FAILURE(S)")
    sys.exit(1 if fails else 0)
