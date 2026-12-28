"""Wave E P01: the workspace changes no price.

Instances, labels, notes and the Aufmaß are words and quantities the pro
types; none of them may move what a single position costs. For every job of
the catalogue (hidden ones included), in Austria and Germany, at its default
answers:

  · a position with no label and no note is quoted line for line as before
    (`apply_position_text` with nothing to apply is a no-op);
  · a label changes the descriptions and nothing else: same quantities, unit
    prices and net, so the merged quote total is the same figure (the
    Mindesteinsatz, the trade's top-up, is rebuilt by the merge unlabelled);
  · a note lands on one work line's detail and changes no amount.
"""
import sys
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from routes import estimate_routes as R  # noqa: E402
from services import estimate_merge as M  # noqa: E402
from services import estimator as E  # noqa: E402

AMOUNTS = ("qty", "unit_price", "waste_factor", "line_role", "rate_key")


def _quote(parts):
    lines, _ = M.quote_lines(parts)
    return lines, E.printed_net(lines)


def test_no_price_change_for_any_single_position():
    keys = [j["key"] for j in E.catalogue()["jobs"]]
    assert len(keys) >= 150
    checked = 0
    for country in ("AT", "DE"):
        for key in keys:
            try:
                r = E.estimate(key, {}, country=country)
            except (LookupError, ValueError):
                continue          # a job not priced in this country
            base = [dict(ln) for ln in r["lines"]]
            plain = deepcopy(base)
            R.apply_position_text(plain, None, None)
            assert plain == base, (key, country)
            before_lines, before = _quote([{"result": r, "lines": deepcopy(base), "excluded": []}])

            named = deepcopy(base)
            R.apply_position_text(named, "Bad OG", "Bitte Fliesen bauseits")
            after_lines, after = _quote([{"result": r, "lines": named, "excluded": []}])
            assert abs(after - before) < 1e-9, (key, country, before, after)
            assert len(after_lines) == len(before_lines)
            for a, b in zip(after_lines, before_lines):
                assert all(a.get(f) == b.get(f) for f in AMOUNTS), (key, country)
                # The Mindesteinsatz is the trade's, rebuilt by the merge for
                # the whole quote, so it carries no position's label.
                if b.get("line_role") != E.ROLE_MIN_CALLOUT:
                    assert a["description"] == f"Bad OG: {b['description']}"
            assert sum(1 for ln in after_lines
                       if "Bitte Fliesen bauseits" in (ln.get("detail") or "")) == 1
            checked += 1
    assert checked >= 300
