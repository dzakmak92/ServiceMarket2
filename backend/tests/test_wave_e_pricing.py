"""Catalogue Wave E P03, pricing-engine levers.

  fenster_tueren-01  Question.material_uplift_ops: a material answer scaled to
                     named operations only, in both material paths
  elektrik-16        Question.uplift_ops: the same for labour
  maler-18 et al.    JobType.band_by_answer: a band per answer in band_check
  elektrik-05        notdienst_factors_by_trade, read before the shared row
  handwerker_klein-01/-20  Mindesteinsatz montage AT/DE, sourced montage rates
  handwerker_klein-02      montage.stunde bills 1.0 h per hour ordered
  handwerker_klein-03      "Ein Termin, ein Betrieb" (estimate_merge one_visit)
  calc_tool-08       crew: a labour line given to a Helfer (AT, sourced ratio)
  calc_tool-04       ek_prices: material from Einkaufspreis + Aufschlag, ek_net
  calc_tool-10       work_time: the Ausführungszeit surcharge (merge rule 4)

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

def _unscope(job):
    for q in job["guided_form"]:
        q.pop("material_uplift_ops", None)
        q.pop("uplift_ops", None)


def test_unscoped_the_window_answer_reaches_every_material_line(cat):
    """The behaviour before the scopes, measured by the finding: gross + alu
    puts 2.23 on the Entsorgung, the fixing material and the Fensterbank too."""
    _unscope(_job(cat, "fenster.tausch"))
    r = E.estimate("fenster.tausch", WINDOW, country="DE")
    assert _line(r, "fenster.tausch.entsorgung")["uplift"] == 2.23
    assert _line(r, "fenster.tausch.entsorgung")["unit_price"] == 61.33


def test_the_shipped_window_answer_reaches_only_its_lines():
    """Wave E P11 (fenster_tueren-01): size and frame scale the element; size
    also the Fensterbank; nothing scales the Entsorgung or the fixing."""
    r = E.estimate("fenster.tausch", WINDOW, country="DE")
    ent = _line(r, "fenster.tausch.entsorgung")
    assert ent["unit_price"] == 27.5 and ent["uplift"] == 1.0
    assert _line(r, "fenster.tausch.einbau.material")["uplift"] == 1.0
    assert _line(r, "fenster.tausch.fensterbank")["uplift"] == round(1 + (0.27 + 0.39) / 2, 4)
    el = _line(r, "fenster.tausch.element")
    assert el["uplift"] == 2.23 and el["unit_price"] == 892.0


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
    _unscope(j)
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
    # fenster.tausch/rahmen was the example until Wave E P11 scoped it.
    # dach.rinne/ri_material after it, until the Dach audit.
    j = next(x for x in jobs if x.key == "garten.terrasse_holz")
    q = next(x for x in j.guided_form if x.key == "material")
    mat = next(o.key for o in j.operations if any(o.material_per_unit))
    q.material_uplift_ops = {a: [mat] for a in q.material_uplift}
    assert harness.material_uplift_scoped(jobs) == [
        "garten.terrasse_holz/material: scoped now, take it off UNSCOPED_MATERIAL_UPLIFT"]


def test_the_shipped_scopes_name_what_the_job_has():
    """Mechanism in P03; the data packages set the scopes (Wave E P06 the
    Maler ones). Every scope names an answer the question offers and an
    operation the job prices, and every band per answer a real answer that
    is not the default."""
    for j in SHIPPED["jobs"]:
        ops = {o["key"] for o in j["operations"]}
        form = {q["key"]: q for q in j["guided_form"]}
        for q in j["guided_form"]:
            offered = ({str(v) for v, _ in q["options"]} if q["type"] == "choice"
                       else {"True", "False"})
            for name in ("material_uplift_ops", "uplift_ops"):
                for ans, keys in (q.get(name) or {}).items():
                    assert str(ans) in offered, (j["key"], q["key"], ans)
                    assert keys and set(keys) <= ops, (j["key"], q["key"], keys)
        for qk, rows in (j.get("band_by_answer") or {}).items():
            assert qk in form, (j["key"], qk)
            for ans in rows:
                assert str(ans) != str(form[qk]["default"]), (j["key"], qk, ans)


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
    pre-P03 figure except montage.stunde (-15.6 % on the hour line), and
    the only default prices that moved are these (measured against the
    branch point 29520c0 over all 165 jobs x AT/DE: 322 of 330 identical)."""
    assert E.band_check("montage.stunde", "AT")["value"] == 52.08
    assert E.band_check("montage.stunde", "DE")["value"] == 53.2
    moved = {   # job, country: (lines_net before P03, after)
        ("montage.stunde", "AT"): (303.4, 260.4), ("montage.stunde", "DE"): (309.95, 266.0),
        ("montage.regal", "AT"): (53.04, 90.0), ("montage.regal", "DE"): (53.91, 87.5),
        # Montage audit: the screen itself is a line of its own, off at first.
        ("montage.fliegengitter", "AT"): (54.3, 90.0),
        ("montage.fliegengitter", "DE"): (55.35, 87.5),
        ("montage.rollladen", "AT"): (74.79, 90.0), ("montage.rollladen", "DE"): (76.09, 87.5),
    }
    for (key, country), (before, after) in moved.items():
        job = E.get_job(key)
        r = E.estimate(key, {"qty": E.app_open_qty(job)}, country=country)
        assert r["lines_net"] == after, (key, country)
        # The floor tops up; the positions under it are what they were.
        if key != "montage.stunde":
            assert r["lines_net_before_minimum"] == before, (key, country)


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
    # Wave E P10: the Rauchmelder is on the Montage rate now; the
    # single Einbauspot is the small Elektrik job (with the Regal still
    # below the Elektrik floor).
    specs = [("montage.regal", {"qty": 1}, []), ("elektrik.einbauspots", {"qty": 1}, [])]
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


# ── Helfer (calc_tool-08) ────────────────────────────────────────────────

JOB = "maler.innenanstrich"


def _labour(r):
    return next(ln for ln in r["lines"] if ln["kind"] == "labor"
                and ln.get("line_role") is None)


def test_the_helfer_ratio_is_the_ak_wien_difference():
    """AK Wien 2026 Maler: Facharbeiter 81.70, Facharbeiter und Helfer 143.62
    gross; the Helfer is the difference, both / 1.2."""
    row = SHIPPED["crew_rates"]["AT"]["maler"]
    assert row == {"facharbeiter": round(81.70 / 1.2, 2),
                   "helfer": round((143.62 - 81.70) / 1.2, 2)}
    el = SHIPPED["crew_rates"]["AT"]["elektrik"]
    assert el == {"facharbeiter": round(121.76 / 1.2, 2),
                  "helfer": round((185.11 - 121.76) / 1.2, 2)}
    assert SHIPPED["crew_rates"]["DE"] == {}
    meta = SHIPPED["rate_meta"]["crew_rates"]["AT"]
    assert meta["maler"]["sourced"] and "Handwerkerkosten_2026" in meta["maler"]["source_url"]
    assert meta["heizung"]["sourced"] and "wko.at/ooe" in meta["heizung"]["source_url"]


def test_a_helfer_line_is_priced_at_the_ratio_and_still_teaches_the_base():
    plain = E.estimate(JOB, {"qty": 40}, country="AT")
    ln0 = _labour(plain)
    r = E.estimate(JOB, {"qty": 40}, country="AT", crew={ln0["rate_key"]: "helfer"})
    ln = next(x for x in r["lines"] if x["rate_key"] == ln0["rate_key"])
    ratio = plain["crew_ratio"]
    assert ratio == round(51.60 / 68.08, 4)
    assert ln["crew_class"] == "helfer"
    assert ln["unit_price"] == round(ln0["unit_price"] * ratio, 2)
    # Learning divides the uplift out: the base it reads is the Facharbeiter's.
    assert abs(ln["unit_price"] / ln["uplift"] - ln0["unit_price"] / ln0["uplift"]) < 0.02
    moved = ln["qty"] * (1 + ln["waste_factor"]) * (ln["unit_price"] - ln0["unit_price"])
    assert abs(r["lines_net"] - (plain["lines_net"] + moved)) < 0.01
    # Every other line is untouched.
    others = [(x["rate_key"], x["unit_price"]) for x in r["lines"] if x["rate_key"] != ln0["rate_key"]]
    assert others == [(x["rate_key"], x["unit_price"]) for x in plain["lines"]
                      if x["rate_key"] != ln0["rate_key"]]


def test_facharbeiter_only_records_the_class_and_flat_lines_take_none():
    plain = E.estimate("montage.regal", {"qty": 1}, country="AT")
    keys = {ln["rate_key"]: "facharbeiter" for ln in plain["lines"]}
    r = E.estimate("montage.regal", {"qty": 1}, country="AT", crew=keys)
    assert r["lines_net"] == plain["lines_net"]
    for ln in r["lines"]:
        if ln.get("line_role") == E.ROLE_MIN_CALLOUT or ln["kind"] == "material":
            assert "crew_class" not in ln
    # No sourced ratio for montage: "helfer" is ignored, nothing moves.
    r = E.estimate("montage.regal", {"qty": 1}, country="AT",
                   crew={ln["rate_key"]: "helfer" for ln in plain["lines"]})
    assert r["crew_ratio"] is None and r["lines_net"] == plain["lines_net"]


def test_germany_has_no_helfer_option():
    plain = E.estimate(JOB, {"qty": 40}, country="DE")
    ln0 = _labour(plain)
    r = E.estimate(JOB, {"qty": 40}, country="DE", crew={ln0["rate_key"]: "helfer"})
    assert plain["crew_ratio"] is None and r["lines_net"] == plain["lines_net"]


# ── Einkaufspreis + Aufschlag (calc_tool-04) ─────────────────────────────

def _material(r):
    return next(ln for ln in r["lines"] if ln["kind"] == "material")


def test_an_ek_prices_the_material_line_with_the_wko_aufschlag():
    plain = E.estimate(JOB, {"qty": 40}, country="AT")
    m0 = _material(plain)
    assert plain["markup_pct"] == {"material": 25, "fremdleistung": 15}
    r = E.estimate(JOB, {"qty": 40}, country="AT", ek_prices={m0["rate_key"]: {"ek": 2.0}})
    m = _material(r)
    assert m["unit_price"] == 2.5 and m["ek_net"] == 2.0 and m["markup_pct"] == 25
    assert m["rate_source"] == "pro" and m0["rate_key"] in r["repriced"]
    r = E.estimate(JOB, {"qty": 40}, country="AT",
                   ek_prices={m0["rate_key"]: {"ek": 2.0, "markup_pct": 15}})
    assert _material(r)["unit_price"] == 2.3
    moved = m0["qty"] * (1 + m0["waste_factor"]) * (2.3 - m0["unit_price"])
    assert abs(r["lines_net"] - (plain["lines_net"] + moved)) < 0.01


def test_without_a_source_germany_suggests_no_aufschlag():
    plain = E.estimate(JOB, {"qty": 40}, country="DE")
    m0 = _material(plain)
    r = E.estimate(JOB, {"qty": 40}, country="DE", ek_prices={m0["rate_key"]: {"ek": 2.0}})
    assert plain["markup_pct"] == {} and _material(r)["unit_price"] == 2.0


def test_a_typed_unit_price_wins_over_the_ek_and_labour_takes_no_ek():
    plain = E.estimate(JOB, {"qty": 40}, country="AT")
    m0, l0 = _material(plain), _labour(plain)
    r = E.estimate(JOB, {"qty": 40}, country="AT",
                   ek_prices={m0["rate_key"]: {"ek": 2.0}, l0["rate_key"]: {"ek": 1.0}},
                   rate_overrides={m0["rate_key"]: 3.1})
    assert _material(r)["unit_price"] == 3.1 and _material(r)["ek_net"] == 2.0
    lab = next(x for x in r["lines"] if x["rate_key"] == l0["rate_key"])
    assert lab["unit_price"] == l0["unit_price"] and "ek_net" not in lab


def test_the_routes_take_crew_and_ek():
    from routes.estimate_routes import EstimateIn, PositionIn, _crew_ek_kw
    body = EstimateIn(job_key=JOB, crew={"a": "helfer"}, ek_prices={"b": {"ek": 2}})
    assert _crew_ek_kw(body) == {"crew": {"a": "helfer"},
                                 "ek_prices": {"b": {"ek": 2.0, "markup_pct": None}}}
    assert _crew_ek_kw(PositionIn(job_key=JOB)) == {}
    with pytest.raises(Exception):
        EstimateIn(job_key=JOB, crew={"a": "meister"})
    with pytest.raises(Exception):
        EstimateIn(job_key=JOB, ek_prices={"b": {"ek": -1}})


def test_the_ek_never_reaches_the_customer():
    from routes import quote_routes
    q = {"id": "q", "lines": [{"description": "x", "ek_net": 2.0, "crew_class": "helfer",
                               "unit_price": 2.5}]}
    out = quote_routes._public_quote(q)
    assert "ek_net" not in out["lines"][0] and "crew_class" not in out["lines"][0]
    from repositories import quotes as repo
    assert {"ek_net", "crew_class"} <= repo.LINE_FIELDS


# ── Ausführungszeit (calc_tool-10, maler-20) ─────────────────────────────

TWO = [("maler.innenanstrich", {"qty": 40}, []), ("fliesen.silikonfugen", {"qty": 4}, [])]


def _labour_cents(lines):
    return sum(E.printed_cents(ln) for ln in lines if ln["kind"] == "labor"
               and ln.get("line_role") not in (E.ROLE_MIN_CALLOUT, E.ROLE_FEE,
                                               E.ROLE_NOTDIENST_FEE, E.ROLE_CONTAINER))


def test_no_work_time_is_the_quote_as_before():
    a, ra = M.quote_lines(_parts(TWO))
    b, rb = M.quote_lines(_parts(TWO), work_time=None)
    c, _ = M.quote_lines(_parts(TWO), work_time={"slot": "samstag", "pct": 0})
    assert [ln["unit_price"] for ln in a] == [ln["unit_price"] for ln in b] == \
        [ln["unit_price"] for ln in c]
    assert rb["work_time"] == []


def test_saturday_adds_one_line_per_trade_on_the_labour_only():
    parts = _parts(TWO)
    plain, _ = M.quote_lines(_parts(TWO))
    lines, rep = M.quote_lines(parts, work_time={"slot": "samstag", "pct": 50})
    sur = [ln for ln in lines if ln.get("line_role") == M.ROLE_WORK_TIME]
    assert [ln["trade"] for ln in sur] == ["maler", "fliesen"]
    for ln, part in zip(sur, _parts(TWO)):   # one trade per position here
        assert ln["unit_price"] == M.work_time_cents(_labour_cents(part["lines"]), 50) / 100
        assert ln["kind"] == "labor" and ln["rate_key"] is None
        assert ln["description"] == "Zuschlag Samstagsarbeit (50 % auf die Arbeitsleistung)"
    # Each after its trade's last line, under its Titel.
    assert lines.index(sur[0]) < lines.index(sur[1])
    assert abs(E.printed_net(lines) - E.printed_net(plain)
               - sum(ln["unit_price"] for ln in sur)) < 0.001
    assert [r["amount"] for r in rep["work_time"]] == [ln["unit_price"] for ln in sur]


def test_one_visit_takes_one_surcharge_and_notdienst_takes_none():
    lines, rep = M.quote_lines(_parts(TWO), one_visit=True,
                               work_time={"slot": "eil", "pct": 12.5})
    assert len(rep["work_time"]) == 1
    nd = [("elektrik.stoerungssuche", {"qty": 1, "zeit": "nacht_sonntag"}, [])]
    parts = _parts(nd)
    assert parts[0]["result"]["notdienst_factor"] > 1
    lines, rep = M.quote_lines(parts, work_time={"slot": "sonntag", "pct": 100})
    assert rep["work_time"] == []


def test_the_mindesteinsatz_is_not_surcharged():
    lines, rep = M.quote_lines(_parts([("montage.regal", {"qty": 1}, [])]),
                               work_time={"slot": "abend", "pct": 50})
    mins = [ln for ln in lines if ln.get("line_role") == E.ROLE_MIN_CALLOUT]
    sur = [ln for ln in lines if ln.get("line_role") == M.ROLE_WORK_TIME]
    assert mins and len(sur) == 1
    assert sur[0]["unit_price"] == M.work_time_cents(
        _labour_cents([ln for ln in lines if ln not in sur]), 50) / 100


def test_the_label_is_translated_and_the_suggestion_is_the_trade_factor():
    lines, _ = M.quote_lines(_parts(TWO), work_time={"slot": "sonntag", "pct": 37.5},
                             lang="en")
    sur = [ln for ln in lines if ln.get("line_role") == M.ROLE_WORK_TIME]
    assert sur[0]["description"] == "Sunday and public holiday work surcharge (37.5 % on the labour)"
    assert sur[0]["description_de"].startswith("Zuschlag Sonn- und Feiertagsarbeit (37,5 %")
    el = E.estimate("elektrik.leuchte_montieren", {"qty": 1}, country="AT")
    assert el["work_time_factors"] == {"abend": [1.22, 1.34], "sonntag": [1.44, 1.87]}
    ma = E.estimate(JOB, {"qty": 10}, country="DE")
    assert ma["work_time_factors"] == {"abend": [1.25, 1.5], "sonntag": [1.5, 2.0]}


def test_the_multi_quote_route_takes_the_work_time():
    from routes.estimate_routes import MultiQuoteIn
    body = MultiQuoteIn(positions=[{"job_key": JOB}], work_time={"slot": "samstag", "pct": 50})
    assert body.work_time.slot == "samstag" and body.work_time.pct == 50
    assert MultiQuoteIn(positions=[{"job_key": JOB}]).work_time is None
    with pytest.raises(Exception):
        MultiQuoteIn(positions=[{"job_key": JOB}], work_time={"slot": "nacht", "pct": 50})
    with pytest.raises(Exception):
        MultiQuoteIn(positions=[{"job_key": JOB}], work_time={"slot": "eil", "pct": 0})
