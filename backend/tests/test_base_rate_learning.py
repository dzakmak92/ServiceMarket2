"""calc-01: a learned rate is a base rate, and the answers still move the price.

Before the fix, the first accepted quote taught its unit prices as charged —
condition, access and substrate uplift included — and the estimator used an
own rate as-is. Learned from an empty flat, "Altbau + enge Treppe + Leimfarbe
+ Nikotin" on 62 m² quoted 622.63 instead of 1,073.57; learned from an Altbau
job, an empty flat jumped from 557.53 to 760.28.

These run the real `repositories.rates.learn_from_quote` against a fake
connection (no database) and feed what it learned back into the estimator.
Runs under pytest and as a script.
"""
import asyncio
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from repositories import rates  # noqa: E402
from services import estimator as E  # noqa: E402

JOB = "maler.innenanstrich"
BASE = {"qty": "62", "untergrund": "putz_gestrichen"}
EASY = dict(BASE, condition="renovierung_leer")
HARD = dict(BASE, condition="altbau_bewohnt", access="enge_treppe")
HARDEST = dict(HARD, untergrund="altbau_leimfarbe", nikotin=True)


class FakeCon:
    """Just enough of asyncpg for learn_from_quote and _recompute."""

    def __init__(self, quote_lines):
        self.quote_lines = quote_lines
        self.samples = {}   # (quote_id, key) -> {"amount", "uplift"}
        self.rates = {}     # key -> amount

    async def fetch(self, sql, *args):
        if "from quote_lines" in sql:
            return [dict(ln) for ln in self.quote_lines
                    if ln.get("rate_key") and ln.get("is_selected", True)
                    and ln["unit_price"] > 0]
        if "from quote_template_lines" in sql:
            return []   # no quote templates in these tests
        if "from pro_rate_samples" in sql:
            key = args[1]
            return [s for (q, k), s in self.samples.items() if k == key]
        raise AssertionError(sql)

    async def fetchval(self, sql, *args):
        assert "is_manual" in sql
        return False

    async def execute(self, sql, *args):
        if "insert into pro_rate_samples" in sql:
            pro_id, key, amount, unit, quote_id, uplift = args
            self.samples[(quote_id, key)] = {"amount": amount, "uplift": uplift}
        elif "insert into pro_rates" in sql:
            self.rates[args[1]] = args[4]
        else:
            raise AssertionError(sql)


def accept(est, con=None, quote_id="q1"):
    """What accepting a quote built from `est` teaches: the learned rate card."""
    con = con or FakeCon([])
    con.quote_lines = est["lines"]
    asyncio.run(rates.learn_from_quote(con, "pro", quote_id))
    return con


def lines_net(answers, own=None, **kw):
    return E.estimate(JOB, answers, rates=own or {}, **kw)["lines_net"]


def close(a, b, tol=0.01):
    return abs(a - b) <= tol * b


def test_every_line_reports_the_factor_its_price_carries():
    est = E.estimate(JOB, HARDEST)
    by_key = {ln["rate_key"]: ln for ln in est["lines"]}
    assert by_key["maler.stundensatz"]["uplift"] == 1.0, "setup is billed in hours"
    labour = [ln for ln in est["lines"] if ln["kind"] == "labor"
              and not ln["rate_key"].endswith(".stundensatz")]
    assert labour and all(ln["uplift"] > 1.5 for ln in labour), \
        "an occupied Altbau up a narrow stair carries its uplift on every labour line"
    assert all(ln["uplift"] > 0 for ln in est["lines"])


def test_hard_job_after_rates_learned_from_an_easy_job():
    easy_before = lines_net(EASY)
    hardest_catalogue = lines_net(HARDEST)
    hard_catalogue = lines_net(HARD)
    learned = accept(E.estimate(JOB, EASY)).rates

    # Learned from an empty flat, the rate card reproduces that flat...
    assert close(lines_net(EASY, learned), easy_before)
    # ...and the answers still move the price the way they move the catalogue.
    hard = lines_net(HARD, learned)
    hardest = lines_net(HARDEST, learned)
    assert close(hard, hard_catalogue), (hard, hard_catalogue)
    assert close(hardest, hardest_catalogue), (hardest, hardest_catalogue)
    assert hardest > hard > easy_before * 1.3, \
        "Altbau, Leimfarbe and Nikotin are price levers, not decoration"
    # The bug's number: 622.63 against 1,073.57 on the catalogue.
    assert hardest > 1000


def test_easy_job_after_rates_learned_from_a_hard_job():
    easy_catalogue = lines_net(EASY)
    learned = accept(E.estimate(JOB, HARD)).rates
    easy = lines_net(EASY, learned)
    # The bug's number: 760.28 against 557.53.
    assert close(easy, easy_catalogue), (easy, easy_catalogue)
    assert close(lines_net(HARD, learned), lines_net(HARD))


def test_a_business_that_charges_more_stays_more_expensive_on_every_job():
    """Learning still learns: a pro 20 % above the catalogue is 20 % above it
    on the easy job and on the hard one, not flattened to one price."""
    est = E.estimate(JOB, HARD)
    for ln in est["lines"]:
        ln["unit_price"] = round(ln["unit_price"] * 1.2, 2)
    learned = accept(est).rates
    for answers in (EASY, HARD, HARDEST):
        assert close(lines_net(answers, learned), lines_net(answers) * 1.2, tol=0.015)


def test_median_is_over_base_rates_across_mixed_jobs():
    con = accept(E.estimate(JOB, EASY), quote_id="q1")
    con = accept(E.estimate(JOB, HARD), con, quote_id="q2")
    con = accept(E.estimate(JOB, HARDEST), con, quote_id="q3")
    # Three different jobs at catalogue prices are one base rate, not three.
    assert close(lines_net(HARD, con.rates), lines_net(HARD))
    samples = [s for (q, k), s in con.samples.items() if k == "maler.innenanstrich.anstrich2"]
    assert len({round(s["amount"] / s["uplift"], 1) for s in samples}) == 1


def test_answers_applied_are_true_with_own_rates():
    learned = accept(E.estimate(JOB, EASY)).rates
    est = E.estimate(JOB, HARDEST, rates=learned)
    assert est["rates_applied"] > 0
    for key in est["answers_applied"]:
        if key == "qty":
            continue
        without = {k: v for k, v in HARDEST.items() if k != key}
        if key == "untergrund":
            without["untergrund"] = "putz_gestrichen"
        assert lines_net(without, learned) < est["lines_net"], \
            f"{key} is reported as applied, so it must move the money"


def test_calibration_is_taken_out_too():
    cal = {"hours_factor": 1.3, "scope": "job", "samples": 8}
    learned = accept(E.estimate(JOB, EASY, calibration=cal)).rates
    # Learned from a slow business's quote and quoted again with the same
    # factor: the slowness is applied once, not twice.
    assert close(lines_net(EASY, learned, calibration=cal),
                 lines_net(EASY, calibration=cal))


def test_a_typed_price_for_one_job_is_learned_as_its_base():
    est = E.estimate(JOB, HARD, rate_overrides={"maler.innenanstrich.anstrich2": 10.0})
    ln = next(ln for ln in est["lines"] if ln["rate_key"] == "maler.innenanstrich.anstrich2")
    assert ln["unit_price"] == 10.0 and ln["uplift"] > 1.5
    learned = accept(est).rates
    assert close(learned["maler.innenanstrich.anstrich2"], 10.0 / ln["uplift"])


def test_samples_without_a_known_uplift_do_not_vote():
    rows = [{"amount": 5.94, "uplift": None}, {"amount": 3.39, "uplift": None},
            {"amount": 3.86, "uplift": 1.185}, {"amount": 0, "uplift": 1.0}]
    assert [round(x, 2) for x in rates.base_amounts(rows)] == [3.26]
    assert rates.base_amounts([{"amount": 5.0, "uplift": None}]) == []

    # A quote line without uplift (written before migration 082) is recorded
    # as evidence but teaches nothing.
    est = E.estimate(JOB, HARD)
    for ln in est["lines"]:
        ln["uplift"] = None
    con = accept(est)
    assert con.samples and all(s["uplift"] is None for s in con.samples.values())
    assert con.rates == {}


def test_median_matches_the_repository_rule():
    rows = [{"amount": a, "uplift": 1.0} for a in (9.0, 6.0, 21.0)]
    assert round(statistics.median(rates.base_amounts(rows)), 2) == 9.0


def test_uplift_survives_the_way_into_quote_lines_and_stays_off_the_portal():
    root = Path(__file__).resolve().parent.parent
    quotes_src = (root / "repositories" / "quotes.py").read_text()
    fields = re.search(r"LINE_FIELDS = \{(.*?)\}", quotes_src, re.S).group(1)
    assert '"uplift"' in fields

    from routes import quote_routes
    assert "uplift" in quote_routes.QuoteLineIn.model_fields
    assert "uplift" in quote_routes._PORTAL_LINE_HIDDEN

    editor = (root.parent / "frontend" / "src" / "pages" / "pro"
              / "QuoteEditorPage.jsx").read_text()
    assert "uplift:" in editor.split("const payload")[1][:1500]

    mig = (root / "db" / "migrations" / "082_base_rate_learning.sql").read_text()
    assert "add column if not exists uplift" in mig
    assert "not r.is_manual" in mig


if __name__ == "__main__":
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("  ok   " + name)
            except AssertionError as exc:
                failed += 1
                print("  FAIL " + name + (f": {exc}" if str(exc) else ""))
    print("ALL PASS" if not failed else f"{failed} FAILURE(S)")
    sys.exit(1 if failed else 0)
