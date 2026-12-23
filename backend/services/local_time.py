"""The business's own calendar day.

The server runs on UTC. Between midnight and 01:00 (02:00 in summer) the UTC
date is still yesterday in Vienna and Berlin, so anything dated with
`date.today()` or Postgres' `current_date` lands on the wrong day — an
invoice issued in the first hour of 1 January carried the old year's date and
the old year's number series.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo

ZONES = {"AT": "Europe/Vienna", "DE": "Europe/Berlin"}
DEFAULT_ZONE = "Europe/Vienna"


def zone_name(country: Optional[str]) -> str:
    return ZONES.get((country or "").strip().upper(), DEFAULT_ZONE)


def zone(country: Optional[str]) -> ZoneInfo:
    return ZoneInfo(zone_name(country))


def today(country: Optional[str] = None, *, now: Optional[datetime] = None) -> date:
    """Today's date where the business is. `now` (aware) is for tests."""
    return (now or datetime.now(timezone.utc)).astimezone(zone(country)).date()
