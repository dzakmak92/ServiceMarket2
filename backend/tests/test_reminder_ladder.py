"""The dunning ladder: which reminder level comes next (no database).

The first reminder for an invoice is always the Zahlungserinnerung, however
late the invoice is; each further level needs the one before it recorded and
its 7-day deadline over. The days overdue play no part.
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from repositories.invoices import (  # noqa: E402
    REMINDER_GAP_DAYS, REMINDER_LEVELS, reminder_ladder,
)

TODAY = date(2026, 12, 23)


def rank(level):
    return REMINDER_LEVELS.index(level) + 1


def test_nothing_sent_starts_with_the_friendly_reminder():
    out = reminder_ladder(None, None, TODAY)
    assert out == {"next_reminder_level": "reminder", "reminder_level_now": "reminder",
                   "next_reminder_from": None}


def test_one_level_at_a_time_after_the_deadline():
    sent = TODAY - timedelta(days=REMINDER_GAP_DAYS)
    out = reminder_ladder(rank("reminder"), sent, TODAY)
    assert out["next_reminder_level"] == "first"
    assert out["reminder_level_now"] == "first"
    assert out["next_reminder_from"] is None
    out = reminder_ladder(rank("first"), sent, TODAY)
    assert out["next_reminder_level"] == "second"


def test_no_escalation_while_the_last_deadline_runs():
    # Recorded today: the 1. Mahnung opens in 7 days, and until then the
    # row offers the same Zahlungserinnerung again (copy twice = same text).
    out = reminder_ladder(rank("reminder"), TODAY, TODAY)
    assert out["next_reminder_level"] == "first"
    assert out["reminder_level_now"] == "reminder"
    assert out["next_reminder_from"] == TODAY + timedelta(days=REMINDER_GAP_DAYS)
    out = reminder_ladder(rank("reminder"), TODAY - timedelta(days=REMINDER_GAP_DAYS - 1), TODAY)
    assert out["reminder_level_now"] == "reminder"


def test_second_is_the_last_step_and_can_be_repeated():
    out = reminder_ladder(rank("second"), TODAY, TODAY)
    assert out == {"next_reminder_level": "second", "reminder_level_now": "second",
                   "next_reminder_from": None}


def test_the_frontend_no_longer_reads_the_level_from_the_days():
    """OverduePage must take the level from the server's ladder, and copying
    must not record a reminder."""
    src = (ROOT.parent / "frontend" / "src" / "pages" / "pro" / "OverduePage.jsx").read_text()
    assert "days <= 14 ? 0" not in src
    copy_fn = src.split("const copy = async (r) => {", 1)[1].split("\n  };", 1)[0]
    assert "api.post" not in copy_fn and "markSent" not in copy_fn and "record(" not in copy_fn
    assert "reminder_level_now" in src and "/reminders`" in src
