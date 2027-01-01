"""Catalogue Wave B, engine side: rates, Notdienst and process economics.

The data branch adds the catalogue fields in parallel, so every rule here is
tested against a copy of the shipped catalogue with the fields added the way
the Wave B contract states them (CONTRACT.md and the data agent's shapes).
Without the fields the estimator must price exactly as before; that half is
tested against the catalogue with every Wave B field taken out (`plain()`),
so it holds whether or not the data branch's catalogue is in.

  E2   per-slot Notdienst factor in each line's uplift, Notdienst-Anfahrt fee
  E6   Mindesteinsatz line, per trade on a multi-position quote
  E7   setup merged per trade (dearest whole, others at 25 %)
  E8   `uplift_exempt` operations take no condition/access/Notdienst uplift
  E10  range from one rate x the hours spread; band check on lines_net
  E11  one container line per quote
  E12  the pro's own hourly prices the setup line too
  rate_trade  a job priced at another trade's rate learns under that key

And above all: no new line teaches a factor as a base rate, and the
Mindesteinsatz, container and Notdienst-Anfahrt lines are never learned.
"""
import asyncio
import copy
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from repositories import rates  # noqa: E402
from services import estimate_merge as M  # noqa: E402
from services import estimator as E  # noqa: E402
from test_base_rate_learning import FakeCon  # noqa: E402

SHIPPED = E.catalogue()


def plain() -> dict:
    """The catalogue with every Wave B field removed: what the estimator saw
    before Wave B. The data branch ships these fields; the tests add their own
    on top of this so they do not depend on its values."""
    cat = copy.deepcopy(SHIPPED)
    for k in ("notdienst_factors", "min_callout_net", "container_fee"):
        cat.pop(k, None)
    for job in cat["jobs"]:
        job.pop("rate_trade", None)
        job["operations"] = [op for op in job["operations"] if op.get("fee_net") is None]
        for op in job["operations"]:
            op.pop("uplift_exempt", None)
            op.pop("disposal", None)
    return cat


PLAIN = plain()


def _mid_rate(country, trade):
    lo, hi = PLAIN["hourly_rates"][country][trade]
    return (lo + hi) / 2


SAN = _mid_rate("AT", "sanitaer")                       # the setup's weekday rate
ND_RATIO = round(max((PLAIN["hourly_notdienst"]["AT"][0] + PLAIN["hourly_notdienst"]["AT"][1])
                     / 2 / SAN, 1.0), 4)               # the flat fallback factor

FACTORS = {"AT": {"abend": [1.5, 1.9], "nacht_sonntag": [1.9, 2.3]},
           "DE": {"abend": [1.25, 1.5], "nacht_sonntag": [1.5, 2.0]}}
MIN_CALLOUT = {"AT": {"elektrik": [150, 170], "sanitaer": [138, 140], "maler": [150, 200]},
               "DE": {"elektrik": [67, 101]}}
CONTAINER = {"DE": {"skip_7_10m3": {"per_container": 148.36, "per_day": 2.21}}}


def _job(cat, key):
    return next(j for j in cat["jobs"] if j["key"] == key)


def wave_b(fields=("factors", "min", "container", "fee", "exempt")) -> dict:
    """The shipped catalogue with the Wave B fields, as the contract shapes them."""
    cat = plain()
    want = set(fields)
    if "factors" in want:
        cat["notdienst_factors"] = copy.deepcopy(FACTORS)
    if "min" in want:
        cat["min_callout_net"] = copy.deepcopy(MIN_CALLOUT)
    if "container" in want:
        cat["container_fee"] = copy.deepcopy(CONTAINER)
        for key in ("fliesen.entfernen_dickbett", "fliesen.entfernen_duennbett"):
            _job(cat, key)["operations"][0]["disposal"] = {
                "type": "bauschutt", "container": "skip_7_10m3"}
    if "fee" in want:
        for key in ("sanitaer.rohrbruch", "elektrik.stoerungssuche"):
            _job(cat, key)["operations"].append({
                "key": "notdienst_anfahrt", "label_de": "Notdienst-Anfahrt",
                "unit": "psch", "kind": "travel", "tier_min": "basic",
                "hours_per_unit": [0, 0], "material_per_unit": [0, 0],
                "debris_kg_per_unit": [0, 0], "waste_factor": 0, "note_keys": [],
                "uplift_exempt": True, "fee_net": {"AT": [70, 100]},
                "only_if": "notdienst"})
    if "exempt" in want:
        # A fixture choice: the shipped exempt operations (reports, workshop
        # fabrication, scaffold rent, transport) sit on jobs with no night
        # rate, and this one is tested against condition, access and night.
        for op in _job(cat, "elektrik.stoerungssuche")["operations"]:
            if op["key"] == "behebung":
                op["uplift_exempt"] = True
    return cat


@contextmanager
def using(cat):
    """Run the estimator against `cat` instead of the shipped file."""
    real = E.catalogue
    E.catalogue = lambda: cat
    E.rate_key_index.cache_clear()
    try:
        yield
    finally:
        E.catalogue = real
        E.rate_key_index.cache_clear()


def learned(lines) -> dict:
    con = FakeCon([])
    con.quote_lines = lines
    asyncio.run(rates.learn_from_quote(con, "pro", "q1"))
    return con.rates


def close(a, b, tol=0.005):
    return abs(a - b) <= tol * max(abs(a), abs(b), 1.0)


def same_rates(a: dict, b: dict):
    assert a.keys() == b.keys(), (sorted(a), sorted(b))
    for k in a:
        assert close(a[k], b[k]), (k, a[k], b[k])


def roles(est):
    return [ln.get("line_role") for ln in est["lines"]]


# ── without the fields nothing moves ─────────────────────────────────────

def test_without_the_fields_none_of_the_new_lines():
  with using(PLAIN):
    for job in E.jobs(include_hidden=True):
        for country in ("AT", "DE"):
            r = E.estimate(job["key"], {}, country=country)
            assert not ({E.ROLE_MIN_CALLOUT, E.ROLE_CONTAINER, E.ROLE_NOTDIENST_FEE}
                        & set(roles(r))), job["key"]
            assert r["lines_net"] == r["lines_net_before_minimum"]
            assert r["min_callout_net"] is None and r["container_fee"] is None


def test_without_factors_an_evening_is_not_a_notdienst():
  # Without `notdienst_factors` an evening cost what it did before.
  with using(PLAIN):
    r = E.estimate("sanitaer.notdienst_anfahrt", {"zeit": "abend"})
    day = E.estimate("sanitaer.notdienst_anfahrt", {"zeit": "regulaer"})
    assert r["notdienst_factor"] == 1.0 and r["lines_net"] == day["lines_net"]
    night = E.estimate("sanitaer.notdienst_anfahrt", {"zeit": "nacht_sonntag"})
    assert night["notdienst_factor"] == ND_RATIO


# ── E2: the per-slot factor ──────────────────────────────────────────────

def test_slot_factor_lands_in_every_uplift_on_catalogue_own_and_learned_rates():
    with using(wave_b()):
        job = "sanitaer.notdienst_anfahrt"
        day = E.estimate(job, {"zeit": "regulaer"})
        eve = E.estimate(job, {"zeit": "abend"})
        night = E.estimate(job, {"zeit": "nacht_sonntag"})
        assert eve["notdienst_factor"] == 1.7 and eve["notdienst_slot"] == "abend"
        assert night["notdienst_factor"] == 2.1
        assert eve["notdienst_factor_range"] == [1.5, 1.9]
        # catalogue rate: setup = the Sanitär mid x 1.7
        assert eve["lines"][0]["unit_price"] == round(SAN * 1.7, 2)
        assert close(eve["lines"][0]["uplift"], 1.7)
        # own hourly
        own = E.estimate(job, {"zeit": "abend"}, hourly=(80, 80))
        assert own["lines"][0]["unit_price"] == round(80 * 1.7, 2)
        # learned rates: the weekday base x the factor, line by line
        base = learned(day["lines"])
        warm_day = E.estimate(job, {"zeit": "regulaer"}, rates=base)
        warm_eve = E.estimate(job, {"zeit": "abend"}, rates=base)
        for d, e in zip(warm_day["lines"], warm_eve["lines"]):
            assert close(e["unit_price"], d["unit_price"] * 1.7, tol=0.002), (d, e)
        # and what the evening quote teaches is the weekday base
        same_rates(learned(eve["lines"]), base)
        same_rates(learned(night["lines"]), base)


def test_the_bare_notdienst_checkbox_prices_as_nacht_sonntag():
    with using(wave_b()):
        r = E.estimate("sanitaer.rohrreinigung_waschbecken", {"emergency": True})
        assert r["notdienst_factor"] == 2.1 and r["notdienst_slot"] == "nacht_sonntag"


def test_a_job_that_is_not_emergency_capable_takes_no_factor():
    with using(wave_b()):
        r = E.estimate("maler.innenanstrich", {"zeit": "nacht_sonntag", "emergency": True})
        assert r["notdienst_factor"] == 1.0


def test_a_missing_slot_falls_back_to_the_flat_ratio():
    cat = wave_b()
    del cat["notdienst_factors"]["AT"]["nacht_sonntag"]
    with using(cat):
        r = E.estimate("sanitaer.rohrbruch", {"zeit": "nacht_sonntag"})
        assert r["notdienst_factor"] == ND_RATIO
        # and an evening with no factor is a weekday
        cat["notdienst_factors"]["AT"].pop("abend")
        assert E.estimate("sanitaer.notdienst_anfahrt",
                          {"zeit": "abend"})["notdienst_factor"] == 1.0


def test_evening_note_is_not_the_night_note():
    with using(wave_b()):
        def keys(z):
            return {n["key"] for n in E.estimate("sanitaer.notdienst_anfahrt",
                                                 {"zeit": z})["notes"]}
        eve, night, day = keys("abend"), keys("nacht_sonntag"), keys("regulaer")
        assert E.ABEND_NOTE in eve and E.NOTDIENST_NOTE not in eve
        assert E.NOTDIENST_NOTE in night and E.ABEND_NOTE not in night
        assert not ({E.ABEND_NOTE, E.NOTDIENST_NOTE} & day)


def test_notdienst_anfahrt_fee_once_at_night_never_by_day_or_in_de():
    with using(wave_b()):
        night = E.estimate("sanitaer.rohrbruch", {"zeit": "nacht_sonntag"})
        fee = [ln for ln in night["lines"] if ln.get("line_role") == E.ROLE_NOTDIENST_FEE]
        assert len(fee) == 1
        assert fee[0]["qty"] == 1 and fee[0]["unit_price"] == 85.0 and fee[0]["uplift"] == 1.0
        assert E.ROLE_NOTDIENST_FEE not in roles(
            E.estimate("sanitaer.rohrbruch", {"zeit": "regulaer"}))
        assert E.ROLE_NOTDIENST_FEE not in roles(
            E.estimate("sanitaer.rohrbruch", {"zeit": "nacht_sonntag"}, country="DE"))
        # never x the job's quantity
        st = E.estimate("elektrik.stoerungssuche", {"zeit": "nacht_sonntag", "qty": 3})
        assert [ln["qty"] for ln in st["lines"]
                if ln.get("line_role") == E.ROLE_NOTDIENST_FEE] == [1]
        # The setup line includes the drive and the fee is the night premium
        # on it: with the fee the setup stays at the weekday rate, the labour
        # lines carry the factor. Without a fee (DE) the setup carries it.
        setup = night["lines"][0]
        assert setup["line_role"] == E.ROLE_SETUP and setup["uplift"] == 1.0
        assert setup["unit_price"] == SAN
        # Wave C (san-07): the make-safe carries the factor; locating,
        # opening and the repair are done on a working day (`weekday_rate`).
        night_labour = [ln for ln in night["lines"]
                        if ln["kind"] == "labor" and ln.get("line_role") is None]
        assert all(ln["uplift"] >= 2.1 for ln in night_labour
                   if ln["rate_key"].endswith(".absichern"))
        assert all(ln["uplift"] < 2.1 for ln in night_labour
                   if not ln["rate_key"].endswith(".absichern"))
        de = E.estimate("sanitaer.rohrbruch", {"zeit": "nacht_sonntag"}, country="DE")
        assert close(de["lines"][0]["uplift"], de["notdienst_factor"], tol=0.001)
        # the range agrees with the positions about it
        assert night["total_net"][0] <= night["lines_net"] <= night["total_net"][1]
        # Wave C: the night-only make-safe line teaches a rate of its own;
        # every line both quotes share teaches the same one.
        n_rates = learned(night["lines"])
        n_rates.pop("sanitaer.rohrbruch.absichern", None)
        n_rates.pop("sanitaer.rohrbruch.zweite_anfahrt", None)
        same_rates(n_rates, learned(
            E.estimate("sanitaer.rohrbruch", {"zeit": "regulaer"})["lines"]))
        # the range carries it, learning never does
        assert night["total_net"][0] >= 85
        assert "sanitaer.rohrbruch.notdienst_anfahrt" not in learned(night["lines"])


# ── E8: exempt operations ────────────────────────────────────────────────

def test_uplift_exempt_operation_is_priced_flat():
    with using(wave_b()):
        job = "elektrik.stoerungssuche"
        easy = E.estimate(job, {"condition": "neubau", "access": "eg_oder_lift"})
        hard = E.estimate(job, {"condition": "altbau_bewohnt", "access": "enge_treppe",
                                "zeit": "nacht_sonntag"})

        def line(r, suffix):
            return next(ln for ln in r["lines"] if ln["rate_key"].endswith(suffix))
        a, b = line(easy, ".behebung"), line(hard, ".behebung")
        assert a["unit_price"] == b["unit_price"] and b["uplift"] == 1.0
        # the other operations still move
        assert line(hard, ".messung")["unit_price"] > line(easy, ".messung")["unit_price"] * 2
        # and the learned base is the same either way
        same_rates(learned(hard["lines"]), learned(easy["lines"]))


# ── E6: Mindesteinsatz ───────────────────────────────────────────────────

def test_mindesteinsatz_tops_up_a_small_job_and_stays_out_of_the_band():
    with using(PLAIN):
        plain = E.estimate("elektrik.rauchmelder", {"qty": 1}, country="AT")
    with using(wave_b()):
        r = E.estimate("elektrik.rauchmelder", {"qty": 1})
        top = [ln for ln in r["lines"] if ln.get("line_role") == E.ROLE_MIN_CALLOUT]
        assert len(top) == 1 and top[0]["description"] == "Mindesteinsatz"
        assert top[0]["rate_key"] == "elektrik.mindesteinsatz"
        assert r["lines_net"] == 160.0 and r["min_callout_net"] == 160.0
        assert r["lines_net_before_minimum"] == plain["lines_net"]
        assert r["total_net"][0] >= 160 - 0.01
        # per_unit and the band check measure the work, not the floor
        assert r["per_unit"] == plain["per_unit"]
        bc = E.band_check("elektrik.rauchmelder", "AT")
        # Rauchmelder is priced per piece since catalogue Wave C (E5), so the
        # check opens at the typical count and reads the work per piece.
        with using(PLAIN):
            at_open = E.estimate("elektrik.rauchmelder", {"qty": bc["qty"]}, country="AT")
        assert bc["value"] == round(at_open["lines_net"] / bc["qty"], 2)
        # large enough: no line
        assert E.ROLE_MIN_CALLOUT not in roles(E.estimate("elektrik.rauchmelder", {"qty": 6}))
        got = learned(r["lines"])
        assert "elektrik.mindesteinsatz" not in got
    same_rates(got, learned(plain["lines"]))


# ── E11: container ───────────────────────────────────────────────────────

def test_container_line_once_and_never_learned():
    with using(PLAIN):
        plain = E.estimate("fliesen.entfernen_dickbett", {"qty": 20}, country="DE")
    cat = wave_b()
    with using(cat):
        r = E.estimate("fliesen.entfernen_dickbett", {"qty": 20}, country="DE")
        cont = [ln for ln in r["lines"] if ln.get("line_role") == E.ROLE_CONTAINER]
        assert len(cont) == 1 and cont[0]["unit_price"] == 148.36 and cont[0]["qty"] == 1
        assert cont[0]["rate_key"] == "container.skip_7_10m3"
        assert any(ln["description"] == E.DISPOSAL_WEIGHT_LABEL for ln in r["lines"])
        assert r["container_fee"]["size"] == "skip_7_10m3"
        got = learned(r["lines"])
        assert not any(k.startswith("container.") for k in got)
        # AT has no fee: no line
        at = E.estimate("fliesen.entfernen_dickbett", {"qty": 20}, country="AT")
        assert E.ROLE_CONTAINER not in roles(at)
        # hire days from the operation
        _job(cat, "fliesen.entfernen_dickbett")["operations"][0]["disposal"]["days"] = 10
        r10 = E.estimate("fliesen.entfernen_dickbett", {"qty": 20}, country="DE")
        assert [ln["unit_price"] for ln in r10["lines"]
                if ln.get("line_role") == E.ROLE_CONTAINER] == [round(148.36 + 22.1, 2)]
    same_rates(got, learned(plain["lines"]))


# ── E7 + E6 + E11 on the multi-position quote ────────────────────────────

def _parts(specs, country="AT"):
    out = []
    for key, answers, excluded in specs:
        r = E.estimate(key, answers, country=country)
        lines = [dict(ln) for ln in r["lines"] if ln["rate_key"] not in set(excluded)]
        out.append({"result": r, "lines": lines, "excluded": excluded})
    return out


MALER = [("maler.innenanstrich", {"qty": 40}, []), ("maler.decke", {"qty": 15}, []),
         ("fliesen.silikonfugen", {"qty": 4}, [])]


def test_setup_merged_per_trade_dearest_whole_others_a_quarter():
    parts = _parts(MALER)
    before = sum(M.line_net(ln) for p in parts for ln in p["lines"])
    setups = [dict(ln) for p in parts for ln in p["lines"]
              if ln.get("line_role") == E.ROLE_SETUP]
    lines, report = M.quote_lines(parts)
    maler = [ln for ln in lines if ln.get("line_role") == E.ROLE_SETUP
             and ln["rate_key"] == "maler.stundensatz"]
    assert len(maler) == 2
    full, cut = sorted(maler, key=M.line_net, reverse=True)
    assert full["qty"] == setups[0]["qty"] and "25 %" in cut["description"]
    assert cut["qty"] == M.share_qty(setups[1]["qty"])
    assert cut["unit_price"] == setups[1]["unit_price"]   # the rate never moves
    # the fliesen setup is another trade's visit
    fl = [ln for ln in lines if ln["rate_key"] == "fliesen.stundensatz"]
    assert fl[0]["qty"] == setups[2]["qty"]
    after = sum(M.line_net(ln) for ln in lines)
    assert close(before - after, report["setup_cut"], tol=0.001)
    # learning reads the same base rates from the merged document
    same_rates(learned(lines), learned([ln for p in _parts(MALER) for ln in p["lines"]]))


def test_one_mindesteinsatz_per_trade_and_none_when_refused():
    # Wave E P10: the Rauchmelder is on the Montage rate now; the
    # Steckdose is the small Elektrik job.
    small = [("elektrik.steckdose", {"qty": 1}, []),
             ("elektrik.schalter_tauschen", {"qty": 1}, [])]
    cat = wave_b()
    # A floor above the two positions together, whatever the rates are.
    cat["min_callout_net"]["AT"]["elektrik"] = [300, 300]
    with using(cat):
        lines, report = M.quote_lines(_parts(small))
        tops = [ln for ln in lines if ln.get("line_role") == E.ROLE_MIN_CALLOUT]
        assert len(tops) == 1 and lines[-1] is tops[0]
        assert close(sum(M.line_net(ln) for ln in lines), 300.0, tol=0.0001)
        assert report["min_callout"][0]["trade"] == "elektrik"
        got = learned(lines)
        assert "elektrik.mindesteinsatz" not in got
        refused = [("elektrik.steckdose", {"qty": 1}, ["elektrik.mindesteinsatz"]),
                   ("elektrik.schalter_tauschen", {"qty": 1}, [])]
        lines2, _ = M.quote_lines(_parts(refused))
        assert E.ROLE_MIN_CALLOUT not in [ln.get("line_role") for ln in lines2]
    same_rates(got, learned(M.quote_lines(_parts(small))[0]))


def test_container_and_notdienst_fee_once_per_quote():
    with using(wave_b()):
        parts = _parts([("fliesen.entfernen_dickbett", {"qty": 20}, []),
                        ("fliesen.entfernen_duennbett", {"qty": 25}, [])], country="DE")
        lines, report = M.quote_lines(parts)
        assert [ln.get("line_role") for ln in lines].count(E.ROLE_CONTAINER) == 1
        assert report["dropped"] == 148.36
        night = _parts([("sanitaer.rohrbruch", {"zeit": "nacht_sonntag"}, []),
                        ("elektrik.stoerungssuche", {"zeit": "nacht_sonntag"}, [])])
        lines, _ = M.quote_lines(night)
        assert [ln.get("line_role") for ln in lines].count(E.ROLE_NOTDIENST_FEE) == 1
        assert not any(k.endswith(".notdienst_anfahrt") for k in learned(lines))


def test_after_an_evening_quote_with_every_new_line_the_base_rates_are_the_weekday_ones():
    """The brief's regression: an evening factor, a Mindesteinsatz, a merged
    setup and a container line, all on accepted quotes, teach the same base
    rates as a plain weekday quote."""
    with using(wave_b()):
        eve_lines, _ = M.quote_lines(_parts(
            [("sanitaer.notdienst_anfahrt", {"zeit": "abend"}, []),
             ("sanitaer.rohrreinigung_wc", {"zeit": "abend"}, [])]))
        day_lines, _ = M.quote_lines(_parts(
            [("sanitaer.notdienst_anfahrt", {"zeit": "regulaer"}, []),
             ("sanitaer.rohrreinigung_wc", {"zeit": "regulaer"}, [])]))
        assert any(ln.get("setup_merged") for ln in eve_lines)
        same_rates(learned(eve_lines), learned(day_lines))
        tiny, _ = M.quote_lines(_parts([("elektrik.steckdose", {"qty": 1}, [])]))
        assert E.ROLE_MIN_CALLOUT in [ln.get("line_role") for ln in tiny]
        de_lines, _ = M.quote_lines(_parts(
            [("fliesen.entfernen_dickbett", {"qty": 20}, []),
             ("fliesen.entfernen_duennbett", {"qty": 25}, [])], country="DE"))
        assert E.ROLE_CONTAINER in [ln.get("line_role") for ln in de_lines]
        got_tiny, got_de = learned(tiny), learned(de_lines)
    same_rates(got_tiny, learned(E.estimate("elektrik.steckdose", {"qty": 1})["lines"]))
    same_rates(got_de, learned(M.quote_lines(_parts(
        [("fliesen.entfernen_dickbett", {"qty": 20}, []),
         ("fliesen.entfernen_duennbett", {"qty": 25}, [])], country="DE"))[0]))


def test_never_learned_even_if_a_template_shares_the_key():
    assert E.never_learned("elektrik.mindesteinsatz")
    assert E.never_learned("container.skip_7_10m3")
    assert not E.never_learned("maler.stundensatz")
    with using(wave_b()):
        assert E.never_learned("sanitaer.rohrbruch.notdienst_anfahrt")


def test_share_qty_is_half_up_on_thousandths():
    assert M.share_qty(1.75) == 0.438
    assert M.share_qty(1.5) == 0.375
    assert M.share_qty(2.85) == 0.713
    assert M.share_qty(0.25) == 0.063


# ── E10: one dimension ───────────────────────────────────────────────────

def test_range_is_one_rate_times_the_hours_spread():
    r = E.estimate("maler.innenanstrich", {"qty": 40})
    h, rate = r["hours"], r["hourly_mid"]
    lo = h[0] * rate + r["material"][0] + r["disposal"][0]
    hi = h[1] * rate + r["material"][1] + r["disposal"][1]
    assert close(r["total_net"][0], lo, tol=0.001) and close(r["total_net"][1], hi, tol=0.001)
    assert r["total_net"][0] <= r["lines_net"] <= r["total_net"][1]
    # the rate band is still reported, apart
    assert r["hourly_used"] == [float(x) for x in E.catalogue()["hourly_rates"]["AT"]["maler"]]


def test_band_check_reads_lines_net_at_the_app_open_size():
    r = E.band_check("montage.kueche", "DE")
    assert r["qty"] == E.app_open_qty(E.get_job("montage.kueche"))
    est = E.estimate("montage.kueche", {"qty": r["qty"]}, country="DE")
    assert r["value"] == round(est["lines_net_before_minimum"] / r["qty"], 2)


# ── E12: own hourly ──────────────────────────────────────────────────────

def test_own_hourly_prices_the_setup_line_over_a_learned_stundensatz():
    card = {"maler.stundensatz": {"amount": 90.0, "unit": "h"}}
    r = E.estimate("maler.innenanstrich", {"qty": 40}, rates=card, hourly=(62, 62))
    assert r["lines"][0]["unit_price"] == 62.0 and r["lines"][0]["rate_source"] == "pro"
    assert E.estimate("maler.innenanstrich", {"qty": 40},
                      rates=card)["lines"][0]["unit_price"] == 90.0


# ── rate_trade ───────────────────────────────────────────────────────────

def test_rate_trade_prices_and_learns_under_its_own_key():
    cat = wave_b(fields=())
    cat["hourly_rates"]["AT"]["glaser"] = [60, 90]
    cat["hourly_rates"]["DE"]["glaser"] = [60, 90]
    _job(cat, "fenster.tausch")["rate_trade"] = "glaser"
    _job(cat, "fenster.rolladen")["rate_trade"] = "nonexistent"
    with using(cat):
        job = E.get_job("fenster.tausch")
        assert E.rate_trade(job) == "glaser"
        assert E.setup_rate_key(job) == "glaser.stundensatz"
        assert E.disposal_rate_key(job) == "glaser.entsorgung"
        r = E.estimate("fenster.tausch", {})
        assert r["lines"][0]["rate_key"] == "glaser.stundensatz"
        assert r["lines"][0]["unit_price"] == 75.0 and r["job"]["rate_trade"] == "glaser"
        assert E.rate_key_index()["glaser.stundensatz"]["trade"] == "glaser"
        assert rates._trade_of("glaser.stundensatz") == "glaser"
        got = learned(r["lines"])
        assert "glaser.stundensatz" in got and "fenster.stundensatz" not in got
        # a rate trade the catalogue has no rate for falls back to the trade
        assert E.rate_trade(E.get_job("fenster.rolladen")) == "fenster"
        assert E.estimate("fenster.rolladen", {})["lines"][0]["rate_key"] == "fenster.stundensatz"
        # the Mindesteinsatz is looked up by the rate trade first
        cat["min_callout_net"] = {"AT": {"glaser": [5000, 5000]}}
        assert E.estimate("fenster.tausch", {})["min_callout_net"] == 5000


@pytest.mark.parametrize("key", ["sanitaer.rohrbruch", "maler.innenanstrich"])
def test_without_rate_trade_nothing_changes(key):
    job = E.get_job(key)
    assert E.rate_trade(job) == job["trade"]
    assert E.setup_rate_key(job) == f"{job['trade']}.stundensatz"


# ── axes (E9, data side): read from the catalogue, never a fixed list ───

def test_a_new_axis_is_asked_and_none_hides_it():
    cat = wave_b(fields=())
    mods = cat["modifiers"]
    mods["condition_axes"]["elektro"] = copy.deepcopy(mods["condition_axes"]["gebaeude"])
    mods["condition_axes"]["elektro"]["label_de"] = "Zustand der Anlage"
    mods["access_axes"]["dach"] = copy.deepcopy(mods["access_axes"]["gebaeude"])
    _job(cat, "elektrik.steckdose")["condition_axis"] = "elektro"
    _job(cat, "elektrik.steckdose")["access_axis"] = "dach"
    _job(cat, "elektrik.leuchte_montieren")["condition_axis"] = "none"
    _job(cat, "elektrik.leuchte_montieren")["access_axis"] = "none"
    with using(cat):
        form = {q["key"]: q for q in E.survey("elektrik.steckdose")["form"]}
        assert form["condition"]["axis"] == "elektro"
        assert form["condition"]["label_de"] == "Zustand der Anlage"
        assert form["access"]["axis"] == "dach"
        worst = max(mods["condition_uplift"], key=lambda k: mods["condition_uplift"][k][1])
        hard = E.estimate("elektrik.steckdose", {"condition": worst})
        assert hard["lines_net"] > E.estimate("elektrik.steckdose", {})["lines_net"]
        # "none": not asked, and an answer posted anyway is not priced
        form = {q["key"] for q in E.survey("elektrik.leuchte_montieren")["form"]}
        assert "condition" not in form and "access" not in form
        assert (E.estimate("elektrik.leuchte_montieren", {"condition": worst})["lines_net"]
                == E.estimate("elektrik.leuchte_montieren", {})["lines_net"])


def test_a_topped_up_document_comes_to_the_minimum_to_the_cent():
    """The quote's net is the sum of each line rounded to the cent (the
    `quote_lines` trigger). The top-up is worked out from that, not from the
    unrounded sum, or the document reads a cent over or under the minimum."""
    with using(wave_b()):
        n = 0
        for job in E.jobs():
            if job["trade"] not in ("elektrik", "sanitaer", "maler"):
                continue
            r = E.estimate(job["key"], {"qty": 1})
            if E.ROLE_MIN_CALLOUT in roles(r):
                n += 1
                assert E.printed_net(r["lines"]) == r["min_callout_net"], job["key"]
        assert n >= 5
    assert E.printed_cents({"qty": 1, "unit_price": 0.5, "waste_factor": 0.1}) == 55
    assert E.printed_cents({"qty": 2.5, "unit_price": 10.01}) == 2503   # 25.025, half up


def test_the_time_question_is_labelled_as_priced_on_a_notdienst_job():
    from services import catalogue_ui
    seen = 0
    for key in ("sanitaer.rohrreinigung_wc", "sanitaer.rohrbruch", "elektrik.stoerungssuche"):
        for q in E.survey(key)["form"]:
            if q["key"] in ("zeit", "emergency"):
                seen += 1
                assert catalogue_ui.decorate_question(dict(q), "de")["price_effect"] == "scope"
    assert seen >= 3
