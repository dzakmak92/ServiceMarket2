"""The business's calendar day, not the server's (UTC)."""
import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services.local_time import today, zone_name  # noqa: E402


def test_new_years_night_is_already_the_new_year():
    # 23:30 UTC on 31 Dec is 00:30 on 1 Jan in Vienna and Berlin.
    now = datetime(2026, 12, 31, 23, 30, tzinfo=timezone.utc)
    assert today("AT", now=now) == date(2027, 1, 1)
    assert today("DE", now=now) == date(2027, 1, 1)


def test_summer_offset_is_two_hours():
    now = datetime(2027, 6, 30, 22, 30, tzinfo=timezone.utc)
    assert today("AT", now=now) == date(2027, 7, 1)
    now = datetime(2027, 6, 30, 21, 30, tzinfo=timezone.utc)
    assert today("AT", now=now) == date(2027, 6, 30)


def test_unknown_country_falls_back_to_vienna():
    assert zone_name(None) == "Europe/Vienna"
    assert zone_name("de") == "Europe/Berlin"


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
            print("  ok   " + n)
