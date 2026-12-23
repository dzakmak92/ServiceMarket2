"""Recurring contracts: what a contract change does to visits already planned.

No database: the repository's queries are replaced by an in-memory stand-in,
so pytest or `python tests/test_recurring_sync.py` runs it anywhere.
"""
import asyncio
import sys
from datetime import date, time, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from repositories import recurring  # noqa: E402

TODAY = date(2027, 1, 4)  # a Monday


class FakePg:
    def __init__(self, visits):
        self.visits = visits          # id -> {visit_date, scheduled_start, scheduled_end}
        self.deleted = set()

    async def fetch(self, sql, *args):
        return [{"id": k, **v} for k, v in self.visits.items() if k not in self.deleted]

    async def execute(self, sql, *args):
        if "deleted_at = now()" in sql:
            self.deleted.add(args[0])
        elif "scheduled_start = $3" in sql:
            self.visits[args[0]].update(scheduled_start=args[2], scheduled_end=args[3])


def run(previous, contract, visits):
    fake = FakePg(visits)
    generated = {}

    async def get(pro_id, contract_id):
        return contract

    async def pro_country(pro_id):
        return "AT"

    async def generate(pro_id, contract_id, until):
        generated["until"] = until
        return {"created": 0}

    saved = (recurring.pg, recurring.get, recurring.pro_country, recurring.generate,
             recurring.local_time.today)
    recurring.pg, recurring.get, recurring.pro_country, recurring.generate = \
        fake, get, pro_country, generate
    recurring.local_time.today = lambda *a, **k: TODAY
    try:
        out = asyncio.run(recurring.sync("p", "c", previous=previous))
    finally:
        (recurring.pg, recurring.get, recurring.pro_country, recurring.generate,
         recurring.local_time.today) = saved
    return out, fake, generated


def weekly(**kw):
    return {"cadence": "weekly", "weekday": 0, "starts_on": TODAY, "ends_on": None,
            "active": True, "title": "Wartung", **kw}


def planned(contract, weeks):
    out = {}
    for n in range(weeks):
        d = TODAY + timedelta(days=7 * n)
        s, e = recurring.visit_slot(contract, d, "AT")
        out[f"v{n}"] = {"visit_date": d, "scheduled_start": s, "scheduled_end": e}
    return out


def test_new_length_is_applied_and_far_visits_are_kept():
    old = weekly(visit_time=time(9, 0), visit_minutes=60)
    new = weekly(visit_time=time(9, 0), visit_minutes=120)
    visits = planned(old, 40)  # generated a good way past the 90-day horizon
    out, fake, gen = run(old, new, visits)
    assert out["removed"] == 0, out
    assert out["retimed"] == 40, out
    assert all((v["scheduled_end"] - v["scheduled_start"]) == timedelta(hours=2)
               for v in fake.visits.values())
    # Generation tops up as far as visits already reached, not just 90 days.
    assert gen["until"] == TODAY + timedelta(days=7 * 39)


def test_hand_moved_visit_keeps_its_slot():
    old = weekly(visit_time=time(9, 0), visit_minutes=60)
    new = weekly(visit_time=time(9, 0), visit_minutes=90)
    visits = planned(old, 3)
    moved_end = visits["v1"]["scheduled_end"] + timedelta(minutes=30)
    visits["v1"]["scheduled_end"] = moved_end
    out, fake, _ = run(old, new, visits)
    assert fake.visits["v1"]["scheduled_end"] == moved_end
    assert out["retimed"] == 2


def test_other_weekday_removes_old_dates():
    old = weekly(visit_time=time(9, 0))
    new = weekly(visit_time=time(9, 0), weekday=1)
    out, fake, _ = run(old, new, planned(old, 4))
    assert out["removed"] == 4


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("  ok   " + name)
            except AssertionError as exc:
                fails += 1
                print("  FAIL " + name, exc)
    print("ALL PASS" if not fails else f"{fails} failure(s)")
    sys.exit(1 if fails else 0)
