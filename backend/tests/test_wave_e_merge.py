"""Wave E merge: where the packages meet.

  P02 "Nachtrag kalkulieren" x P03 Ausführungszeit / one visit: the Nachtrag
  route takes the bar's levers, and "auf derselben Baustelle" surcharges only
  the labour that is charged (estimate_merge.same_site_lines).
  P02 _price_positions x P01 labels: the label is printed on every line of the
  position, whichever route prices it.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services import estimate_merge as M  # noqa: E402
from services import estimator as E  # noqa: E402


def _parts(specs, country="AT"):
    out = []
    for key, answers in specs:
        r = E.estimate(key, answers, country=country)
        out.append({"result": r, "excluded": [], "lines": [dict(ln) for ln in r["lines"]]})
    return out


TWO = [("maler.innenanstrich", {"qty": 40}), ("fliesen.silikonfugen", {"qty": 4})]
SAT = {"slot": "samstag", "pct": 50}


def _key(lines):
    return [(ln.get("rate_key"), ln["qty"], ln["unit_price"], ln["description"]) for ln in lines]


def test_same_site_without_work_time_is_the_p02_drop():
    full, _ = M.quote_lines(_parts(TWO))
    want, want_cut = M.drop_same_site(full)
    got, cut = M.same_site_lines(_parts(TWO))
    assert _key(got) == _key(want) and cut == want_cut
    got, cut = M.same_site_lines(_parts(TWO), work_time={"slot": "samstag", "pct": 0})
    assert _key(got) == _key(want) and cut == want_cut


def test_same_site_leaves_its_parts_alone():
    parts = _parts(TWO)
    before = [_key(p["lines"]) for p in parts]
    M.same_site_lines(parts, work_time=SAT)
    assert [_key(p["lines"]) for p in parts] == before


def test_same_site_surcharges_only_the_labour_charged():
    lines, cut = M.same_site_lines(_parts(TWO), work_time=SAT)
    assert not [ln for ln in lines if ln.get("line_role") in M.SAME_SITE_DROP]
    sur = [ln for ln in lines if ln.get("line_role") == M.ROLE_WORK_TIME]
    assert [ln["trade"] for ln in sur] == ["maler", "fliesen"]
    for part, ln in zip(_parts(TWO), sur):   # one trade per position here
        base = sum(E.printed_cents(x) for x in part["lines"] if x["kind"] == "labor"
                   and x.get("line_role") not in M.SAME_SITE_DROP + M._NOT_LABOUR)
        assert base > 0
        assert ln["unit_price"] == M.work_time_cents(base, 50) / 100
    full, _ = M.quote_lines(_parts(TWO), work_time=SAT)
    assert cut == round(E.printed_net(full) - E.printed_net(lines), 2)
    # Less than dropping the setup alone: its surcharge goes with it.
    _, plain_cut = M.drop_same_site(full)
    assert cut > plain_cut


def test_the_nachtrag_route_takes_the_bars_levers():
    from routes.estimate_routes import ChangeOrderEstimateIn
    body = ChangeOrderEstimateIn(positions=[{"job_key": TWO[0][0]}], job_id="j",
                                 one_visit=True, work_time=SAT)
    assert body.one_visit is True and body.work_time.slot == "samstag"
    plain = ChangeOrderEstimateIn(positions=[{"job_key": TWO[0][0]}], job_id="j")
    assert plain.one_visit is False and plain.work_time is None and plain.same_site is True


def test_a_label_is_printed_on_every_line_whichever_route_prices_it():
    from routes.estimate_routes import apply_position_text
    lines = [dict(ln) for ln in E.estimate("maler.innenanstrich", {"qty": 20},
                                           country="AT")["lines"]]
    apply_position_text(lines, "Bad", None)
    assert all(ln["description"].startswith("Bad: ") for ln in lines)
