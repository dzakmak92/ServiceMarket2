"""Recurring contracts: when and at what time visits land.

Pure logic, no database: pytest or `python tests/test_recurring_schedule.py`.
"""
import sys
from datetime import date, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from repositories.recurring import visit_dates, visit_slot  # noqa: E402


def test_weekly_shifts_to_weekday_and_respects_start_from():
    c = {"cadence": "weekly", "weekday": 2, "starts_on": date(2026, 12, 21)}  # Monday
    got = visit_dates(c, date(2027, 1, 10), start_from=date(2026, 12, 24))
    assert got == [date(2026, 12, 30), date(2027, 1, 6)]


def test_ends_on_caps_the_horizon():
    c = {"cadence": "fortnightly", "weekday": 0, "starts_on": date(2027, 1, 4),
         "ends_on": date(2027, 1, 20)}
    assert visit_dates(c, date(2027, 6, 1)) == [date(2027, 1, 4), date(2027, 1, 18)]


def test_seasonal_produces_nothing():
    c = {"cadence": "seasonal", "starts_on": date(2027, 1, 4)}
    assert visit_dates(c, date(2027, 6, 1)) == []


def test_slot_keeps_local_wall_clock_across_summer_time():
    c = {"visit_time": time(9, 30), "visit_minutes": 90}
    winter, winter_end = visit_slot(c, date(2027, 3, 22), "AT")
    summer, _ = visit_slot(c, date(2027, 3, 29), "AT")
    assert winter.utcoffset().total_seconds() == 3600
    assert summer.utcoffset().total_seconds() == 7200
    assert (winter.hour, winter.minute) == (summer.hour, summer.minute) == (9, 30)
    assert (winter_end - winter).total_seconds() == 90 * 60


def test_slot_defaults_and_german_zone():
    start, end = visit_slot({}, date(2027, 1, 5), "DE")
    assert (start.hour, start.minute) == (8, 0)
    assert str(start.tzinfo) == "Europe/Berlin"
    assert (end - start).total_seconds() == 3600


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
    sys.exit(1 if fails else 0)
