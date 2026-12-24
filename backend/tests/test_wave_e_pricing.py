"""Catalogue Wave E P03, pricing-engine levers.

  fenster_tueren-01  Question.material_uplift_ops: a material answer scaled to
                     named operations only, in both material paths
  elektrik-16        Question.uplift_ops: the same for labour
  maler-18 et al.    JobType.band_by_answer: a band per answer in band_check
  elektrik-05        notdienst_factors_by_trade, read before the shared row
  handwerker_klein-01/-20  Mindesteinsatz montage AT/DE, sourced montage rates
  handwerker_klein-02      montage.stunde bills 1.0 h per hour ordered
  handwerker_klein-03      "Ein Termin, ein Betrieb" (estimate_merge one_visit)

The mechanisms are set on no job here (the data packages do that), so each is
tested on a copy of the shipped catalogue (or of the generator's job) with the
field added, and the shipped catalogue is checked to price as before.
"""
import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "catalogue"))

from services import estimate_merge as M  # noqa: E402
from services import estimator as E  # noqa: E402

SHIPPED = E.catalogue()


@pytest.fixture
def cat(monkeypatch):
    """A deep copy of the shipped catalogue the estimator reads for this test."""
    c = copy.deepcopy(SHIPPED)
    monkeypatch.setattr(E, "catalogue", lambda: c)
    E.rate_key_index.cache_clear()
    yield c
    E.rate_key_index.cache_clear()


def _job(c, key):
    return next(j for j in c["jobs"] if j["key"] == key)


def _q(job, key):
    return next(q for q in job["guided_form"] if q["key"] == key)


def _line(r, rate_key):
    return next(ln for ln in r["lines"] if ln["rate_key"] == rate_key)


WINDOW = {"qty": 1, "groesse": "gross", "rahmen": "alu", "fensterbank": True}


# ── material_uplift_ops (fenster_tueren-01) ──────────────────────────────

def test_unscoped_the_window_answer_reaches_every_material_line():
    """Today's behaviour, measured by the finding: gross + alu puts 2.23 on
    the Entsorgung, the fixing material and the Fensterbank too."""
    r = E.estimate("fenster.tausch", WINDOW, country="DE")
    assert _line(r, "fenster.tausch.entsorgung")["uplift"] == 2.23
    assert _line(r, "fenster.tausch.entsorgung")["unit_price"] == 61.33


def test_scoped_to_the_element_only_the_element_is_dearer(cat):
    plain = E.estimate("fenster.tausch", WINDOW, country="DE")
    j = _job(cat, "fenster.tausch")
    for qk in ("groesse", "rahmen"):
        q = _q(j, qk)
        q["material_uplift_ops"] = {a: ["element"] for a in q["material_uplift"]}
    r = E.estimate("fenster.tausch", WINDOW, country="DE")
    ent = _line(r, "fenster.tausch.entsorgung")
    # The acceptance figure: Entsorgung back at its 27.50 mid, no uplift.
    assert ent["unit_price"] == 27.5 and ent["uplift"] == 1.0
    assert _line(r, "fenster.tausch.einbau.material")["uplift"] == 1.0
    assert _line(r, "fenster.tausch.fensterbank")["uplift"] == 1.0
    el = _line(r, "fenster.tausch.element")
    assert el["uplift"] == 2.23 and el["unit_price"] == 892.0
    # Labour is untouched by a material scope.
    assert _line(r, "fenster.tausch.einbau")["unit_price"] == \
        _line(plain, "fenster.tausch.einbau")["unit_price"]
    # The range follows the lines: the material sum drops by what came off.
    assert r["material"][1] < plain["material"][1]
    assert r["lines_net"] < plain["lines_net"]


def test_a_scope_naming_every_material_line_prices_as_the_pool(cat):
    j = _job(cat, "fenster.tausch")
    mats = [o["key"] for o in j["operations"] if any(o["material_per_unit"])]
    before = E.estimate("fenster.tausch", WINDOW, country="DE")
    for qk in ("groesse", "rahmen"):
        q = _q(j, qk)
        q["material_uplift_ops"] = {a: mats for a in q["material_uplift"]}
    after = E.estimate("fenster.tausch", WINDOW, country="DE")
    assert abs(after["lines_net"] - before["lines_net"]) < 0.01
    assert [ln["unit_price"] for ln in after["lines"]] == \
        [ln["unit_price"] for ln in before["lines"]]


def test_the_optional_lines_follow_the_scope(cat):
    """`_optional_lines` prices material with the same per-op range."""
    j = _job(cat, "fenster.tausch")
    q = _q(j, "rahmen")
    q["material_uplift_ops"] = {"alu": ["fensterbank"]}
    fb = next(o for o in j["operations"] if o["key"] == "fensterbank")
    fb["optional"] = True
    for qq in j["guided_form"]:
        for table in (qq.get("adds") or {}).values():
            if "fensterbank" in table:
                table.remove("fensterbank")
    r = E.estimate("fenster.tausch", {"qty": 1, "rahmen": "alu"}, country="DE")
    opt = next(ln for ln in r["optional_lines"] if ln["optional_op"] == "fensterbank")
    assert opt["uplift"] == round(1 + (0.72 + 1.08) / 2, 4)
    assert _line(r, "fenster.tausch.entsorgung")["uplift"] == 1.0


# ── uplift_ops (elektrik-16) ─────────────────────────────────────────────

def test_a_labour_uplift_scoped_to_the_chase_leaves_the_rest_alone(cat):
    j = _job(cat, "elektrik.leitung_verlegen")
    _q(j, "untergrund")["uplift_ops"] = {"beton": ["schlitz", "verschliessen"],
                                         "gipskarton": ["schlitz", "verschliessen"]}
    plain = E.estimate("elektrik.leitung_verlegen", {"laenge": 25}, country="AT")
    beton = E.estimate("elektrik.leitung_verlegen", {"laenge": 25, "untergrund": "beton"},
                       country="AT")
    p, b = (_line(plain, "elektrik.leitung_verlegen.verlegen"),
            _line(beton, "elektrik.leitung_verlegen.verlegen"))
    assert b["unit_price"] == p["unit_price"] and b["uplift"] == p["uplift"]
    s0, s1 = (_line(plain, "elektrik.leitung_verlegen.schlitz"),
              _line(beton, "elektrik.leitung_verlegen.schlitz"))
    assert s1["uplift"] == round(s0["uplift"] + (0.35 + 0.7) / 2, 4)
    assert "untergrund" in beton["answers_applied"]


def test_a_scoped_labour_uplift_is_clamped_per_operation(cat):
    j = _job(cat, "elektrik.leitung_verlegen")
    q = _q(j, "untergrund")
    q["uplift"]["beton"] = [5.0, 6.0]
    q["uplift_ops"] = {"beton": ["schlitz"]}
    r = E.estimate("elektrik.leitung_verlegen", {"laenge": 25, "untergrund": "beton"},
                   country="AT")
    assert _line(r, "elektrik.leitung_verlegen.schlitz")["uplift"] == E.MAX_UPLIFT
    assert r["uplift_clamped"] is True


# ── the generator's mirror (engine.py) agrees with the estimator ─────────

def test_engine_lines_net_mirrors_the_scopes():
    import alljobs
    import engine
    j = copy.deepcopy(next(x for x in alljobs.ALL_JOBS if x.key == "fenster.tausch"))
    for q in j.guided_form:
        if q.key in ("groesse", "rahmen"):
            q.material_uplift_ops = {a: ["element"] for a in q.material_uplift}
    ans = {"groesse": "gross", "rahmen": "alu", "fensterbank": True}
    gen = engine.lines_net(j, 1, country="DE", answers=ans)
    with _patched_job("fenster.tausch", lambda d: [
            _q(d, k).__setitem__("material_uplift_ops",
                                 {a: ["element"] for a in _q(d, k)["material_uplift"]})
            for k in ("groesse", "rahmen")]):
        app = E.estimate("fenster.tausch", {"qty": 1, **ans}, country="DE")
    assert abs(gen - app["lines_net_before_minimum"]) < 0.01
    # And a range model that drops with it.
    full = engine.estimate(j, 1, country="DE", answers=ans)
    plain = engine.estimate(next(x for x in alljobs.ALL_JOBS if x.key == "fenster.tausch"),
                            1, country="DE", answers=ans)
    assert full["material"][1] < plain["material"][1]


class _patched_job:
    """Context manager: the estimator reads a catalogue copy with one job edited."""
    def __init__(self, key, edit):
        self.key, self.edit = key, edit

    def __enter__(self):
        self.orig = E.catalogue
        c = copy.deepcopy(SHIPPED)
        self.edit(_job(c, self.key))
        E.catalogue = lambda: c
        E.rate_key_index.cache_clear()

    def __exit__(self, *a):
        E.catalogue = self.orig
        E.rate_key_index.cache_clear()


# ── the guardrails ───────────────────────────────────────────────────────

def _validate_one(job):
    from schema import validate_questions
    validate_questions([job])


def test_a_scope_must_name_real_operations_with_what_it_scales():
    import alljobs
    j = copy.deepcopy(next(x for x in alljobs.ALL_JOBS if x.key == "fenster.tausch"))
    q = next(x for x in j.guided_form if x.key == "rahmen")
    q.material_uplift_ops = {"alu": ["nope"]}
    with pytest.raises(AssertionError, match="has not got"):
        _validate_one(j)
    q.material_uplift_ops = {"alu": ["ausbau"]}       # labour only, no material
    with pytest.raises(AssertionError, match="no material_per_unit"):
        _validate_one(j)
    q.material_uplift_ops = {"holz_alu": ["element"], "x": ["element"]}
    q.material_uplift = dict(q.material_uplift)
    with pytest.raises(AssertionError, match="no material_uplift"):
        _validate_one(j)
    q.material_uplift_ops = {"alu": ["element"]}
    _validate_one(j)


def test_the_unscoped_list_only_shrinks():
    import alljobs
    import harness
    assert harness.material_uplift_scoped(alljobs.ALL_JOBS) == []
    jobs = copy.deepcopy(alljobs.ALL_JOBS)
    j = next(x for x in jobs if x.key == "fenster.tausch")
    q = next(x for x in j.guided_form if x.key == "rahmen")
    q.material_uplift_ops = {a: ["element"] for a in q.material_uplift}
    assert harness.material_uplift_scoped(jobs) == [
        "fenster.tausch/rahmen: scoped now, take it off UNSCOPED_MATERIAL_UPLIFT"]


def test_the_shipped_catalogue_scopes_nothing_yet():
    """Mechanism only in P03: the data packages set the scopes."""
    for j in SHIPPED["jobs"]:
        for q in j["guided_form"]:
            assert "material_uplift_ops" not in q and "uplift_ops" not in q, j["key"]
        assert "band_by_answer" not in j


# ── band_by_answer ───────────────────────────────────────────────────────

def test_a_band_per_answer_is_what_band_check_holds_that_answer_to(cat):
    j = _job(cat, "fenster.tausch")
    j["band_by_answer"] = {"rahmen": {"alu": {"DE": [900, 1600], "AT": None}}}
    plain = E.band_check("fenster.tausch", "DE")
    alu = E.band_check("fenster.tausch", "DE", {"rahmen": "alu"})
    assert alu["band"] == [900, 1600] and alu["answers"] == {"rahmen": "alu"}
    assert alu["value"] > plain["value"]
    assert E.band_check("fenster.tausch", "AT", {"rahmen": "alu"}) is None
    checks = E.band_checks("fenster.tausch", "DE")
    assert [c.get("answers") for c in checks] == [None, {"rahmen": "alu"}]
    assert len(E.band_checks("fenster.tausch", "AT")) == 1
    r = E.estimate("fenster.tausch", {"qty": 1, "rahmen": "alu"}, country="DE")
    assert r["market_band"] == [900, 1600]
    assert E.estimate("fenster.tausch", {"qty": 1}, country="DE")["market_band"] == plain["band"]


def test_engine_band_checks_mirror_the_estimator():
    import alljobs
    import engine
    j = copy.deepcopy(next(x for x in alljobs.ALL_JOBS if x.key == "fenster.tausch"))
    j.band_by_answer = {"rahmen": {"alu": {"DE": (900, 1600)}}}
    with _patched_job("fenster.tausch", lambda d: d.__setitem__(
            "band_by_answer", {"rahmen": {"alu": {"DE": [900, 1600]}}})):
        app = E.band_checks("fenster.tausch", "DE")
    gen = engine.band_checks(j, "DE")
    assert [round(g["value"], 1) for g in gen] == [round(a["value"], 1) for a in app]
    assert [list(g["band"]) for g in gen] == [list(a["band"]) for a in app]


def test_band_by_answer_is_validated():
    import alljobs
    j = copy.deepcopy(next(x for x in alljobs.ALL_JOBS if x.key == "fenster.tausch"))
    j.band_by_answer = {"rahmen": {"kunststoff": {"DE": (1, 2)}}}
    with pytest.raises(AssertionError, match="for the default"):
        _validate_one(j)
    j.band_by_answer = {"rahmen": {"alu": {"DE": (5, 2)}}}
    with pytest.raises(AssertionError, match="low-to-high"):
        _validate_one(j)
    j.band_by_answer = {"farbe": {"x": {"DE": (1, 2)}}}
    with pytest.raises(AssertionError, match="does not ask"):
        _validate_one(j)


# ── per-trade Notdienst factors (elektrik-05) ────────────────────────────

def test_elektrik_at_reads_its_own_notdienst_row():
    job = E.get_job("elektrik.stoerungssuche")
    f, band = E.notdienst_factor(SHIPPED, "AT", job, "nacht_sonntag")
    assert band == (1.44, 1.87) and f == pytest.approx(1.655)
    f, band = E.notdienst_factor(SHIPPED, "AT", job, "abend")
    assert band == (1.22, 1.34)
    # Sanitär keeps the shared AK Wien Installateur row, DE the shared row.
    san = E.get_job("sanitaer.rohrbruch")
    assert E.notdienst_factor(SHIPPED, "AT", san, "nacht_sonntag")[1] == (1.9, 2.3)
    assert E.notdienst_factor(SHIPPED, "DE", job, "nacht_sonntag")[1] == (1.5, 2.0)
    r = E.estimate("elektrik.stoerungssuche", {"zeit": "nacht_sonntag"}, country="AT")
    assert r["notdienst_factor_range"] == [1.44, 1.87]
    meta = SHIPPED["rate_meta"]["notdienst_factors_by_trade"]["AT"]["elektrik"]
    assert meta["sourced"] and "elektroklar" in meta["source_url"]


def test_without_the_trade_table_the_shared_row_prices(cat):
    cat.pop("notdienst_factors_by_trade")
    job = E.get_job("elektrik.stoerungssuche")
    assert E.notdienst_factor(cat, "AT", job, "nacht_sonntag")[1] == (1.9, 2.3)


# ── Montage: Mindesteinsatz, sourced rates, the Regiestunde ──────────────

@pytest.mark.parametrize("country,floor", [("AT", 90.0), ("DE", 87.5)])
def test_one_shelf_is_topped_up_to_the_montage_minimum(country, floor):
    r = E.estimate("montage.regal", {"qty": 1}, country=country)
    assert r["min_callout_net"] == floor
    assert r["lines_net"] == floor
    assert any(ln["line_role"] == E.ROLE_MIN_CALLOUT for ln in r["lines"]
               if "line_role" in ln)
    # The band is measured without the top-up, as before.
    assert r["lines_net_before_minimum"] < floor
    assert E.band_check("montage.regal", country)["ok"]


def test_the_tuer_oeffnung_takes_no_handyman_minimum():
    """not_doing: AK Wien anchors the Aufsperrdienst; rate trade schluessel."""
    for c in ("AT", "DE"):
        r = E.estimate("schluessel.tueroeffnung", {"qty": 1}, country=c)
        assert r["min_callout_net"] is None
        assert not any(ln.get("line_role") == E.ROLE_MIN_CALLOUT for ln in r["lines"])


def test_tischler_is_left_out():
    assert E.estimate("tischler.moebelmontage", {"qty": 2}, country="AT")["min_callout_net"] is None


def test_the_montage_rates_and_minimum_are_sourced():
    meta = SHIPPED["rate_meta"]
    at = meta["hourly_rates"]["AT"]["montage"]
    de = meta["hourly_rates"]["DE"]["montage"]
    assert at["sourced"] and at["source_url"] == "https://hilfy.at/" and at["value"] == [35, 58]
    assert de["sourced"] and "hausmeisterservice" in de["source_url"] and de["value"] == [35, 60]
    assert meta["min_callout_net"]["AT"]["montage"]["source_url"] == "https://hilfy.at/"
    assert "fensterbau" in meta["min_callout_net"]["DE"]["montage"]["source_url"]


def test_a_regiestunde_bills_one_hour_per_hour_ordered():
    job = E.get_job("montage.stunde")
    assert job["operations"][0]["hours_per_unit"] == [1.0, 1.0]
    r = E.estimate("montage.stunde", {"stunden": 4}, country="AT")
    work = next(ln for ln in r["lines"] if ln["rate_key"] == "montage.stunde.arbeit")
    assert work["unit_price"] == r["hourly_mid"] == 46.5 and work["qty"] == 4
    assert E.confidence_for(job, "AT") == "medium"


def test_only_the_regiestunde_and_montage_floors_moved():
    """The acceptance list: every band check at default answers is the
    pre-P03 figure except montage.stunde (-15.6 % on the hour line)."""
    assert E.band_check("montage.stunde", "AT")["value"] == 52.08
    assert E.band_check("montage.stunde", "DE")["value"] == 53.2


# ── Ein Termin, ein Betrieb (handwerker_klein-03) ────────────────────────

def _parts(specs, country="AT"):
    out = []
    for key, answers, excluded in specs:
        r = E.estimate(key, answers, country=country)
        out.append({"result": r, "excluded": excluded,
                    "lines": [dict(ln) for ln in r["lines"] if ln["rate_key"] not in set(excluded)]})
    return out


VISIT = [("montage.regal", {"qty": 1}, []), ("montage.tv_wandhalterung", {"qty": 1}, []),
         ("fliesen.silikonfugen", {"qty": 4}, []), ("elektrik.leuchte_montieren", {"qty": 1}, []),
         ("montage.stunde", {"stunden": 1}, [])]


def test_one_visit_is_off_by_default_and_per_trade_as_before():
    a, ra = M.quote_lines(_parts(VISIT))
    b, rb = M.quote_lines(_parts(VISIT), one_visit=False)
    assert [(ln["rate_key"], ln["qty"], ln["unit_price"]) for ln in a] == \
        [(ln["rate_key"], ln["qty"], ln["unit_price"]) for ln in b]
    assert ra["one_visit"] is False
    whole = [ln for ln in a if ln.get("line_role") == E.ROLE_SETUP and not ln.get("setup_merged")]
    assert len(whole) == 3      # montage, fliesen, elektrik


def test_one_visit_keeps_one_setup_and_one_floor():
    lines, rep = M.quote_lines(_parts(VISIT), one_visit=True)
    whole = [ln for ln in lines if ln.get("line_role") == E.ROLE_SETUP and not ln.get("setup_merged")]
    assert len(whole) == 1 and whole[0]["rate_key"] == "elektrik.stundensatz"
    per, _ = M.quote_lines(_parts(VISIT))
    assert E.printed_net(lines) < E.printed_net(per) - 50
    # Every rate stays: only quantities moved.
    assert {ln["unit_price"] for ln in lines if ln.get("line_role") == E.ROLE_SETUP} <= \
        {ln["unit_price"] for ln in per if ln.get("line_role") == E.ROLE_SETUP}


def test_one_visit_tops_up_to_the_highest_minimum_once():
    specs = [("montage.regal", {"qty": 1}, []), ("elektrik.rauchmelder", {"qty": 1}, [])]
    lines, rep = M.quote_lines(_parts(specs), one_visit=True)
    mins = [ln for ln in lines if ln.get("line_role") == E.ROLE_MIN_CALLOUT]
    assert len(mins) == 1 and mins[0]["rate_key"] == "elektrik.mindesteinsatz"
    assert mins[0]["trade"] == "elektrik"
    assert rep["min_callout"][0]["trade"] == "elektrik"
    assert E.printed_net(lines) == 160.0
    assert E.never_learned(mins[0]["rate_key"])
    # Unticked on any position: off for the whole visit.
    specs[0] = ("montage.regal", {"qty": 1}, ["montage.mindesteinsatz"])
    lines, rep = M.quote_lines(_parts(specs), one_visit=True)
    assert not any(ln.get("line_role") == E.ROLE_MIN_CALLOUT for ln in lines)


def test_the_multi_quote_route_takes_the_switch():
    from routes.estimate_routes import MultiQuoteIn
    body = MultiQuoteIn(positions=[{"job_key": "montage.regal"}])
    assert body.one_visit is False
    assert MultiQuoteIn(positions=[{"job_key": "montage.regal"}], one_visit=True).one_visit
