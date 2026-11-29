"""Shared helpers for Waterbewaking."""

from __future__ import annotations

from datetime import datetime, time, timedelta

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.util import dt as dt_util

PERIODS = ("day", "week", "month", "year")
MAX_SHOWERS_KEPT = 50
BAD_STATES = (STATE_UNKNOWN, STATE_UNAVAILABLE, None, "")


def _parse_time(value: str) -> time:
    parsed = dt_util.parse_time(value)
    if parsed is None:
        raise ValueError(f"Invalid time: {value}")
    return parsed


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _dt(value: str | None) -> datetime | None:
    return dt_util.parse_datetime(value) if value else None


def period_key(period: str, moment: datetime) -> str:
    """Return a key identifying the period that contains moment (local time)."""
    local = dt_util.as_local(moment)
    if period == "day":
        return local.date().isoformat()
    if period == "week":
        iso = local.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    if period == "month":
        return f"{local.year}-{local.month:02d}"
    return str(local.year)


def period_start(period: str, moment: datetime) -> datetime:
    """Return the local start of the period that contains moment."""
    local = dt_util.as_local(moment).date()
    if period == "week":
        local = local - timedelta(days=local.weekday())
    elif period == "month":
        local = local.replace(day=1)
    elif period == "year":
        local = local.replace(month=1, day=1)
    return dt_util.start_of_local_day(local)


def in_window(now_time: time, start: time, end: time) -> bool:
    """Return True if now_time lies in [start, end), also across midnight."""
    if start == end:
        return False
    if start < end:
        return start <= now_time < end
    return now_time >= start or now_time < end
