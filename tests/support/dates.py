"""Test dates derived from today, so fixtures never fall into the past."""

from __future__ import annotations

from datetime import date, datetime, timedelta, tzinfo


def future_date(days: int = 7) -> date:
    return date.today() + timedelta(days=days)


def future_day(days: int = 7) -> str:
    """An ISO ``YYYY-MM-DD`` date ``days`` from today."""
    return future_date(days).isoformat()


def future_slot(hour: int, zone: tzinfo, days: int = 7) -> datetime:
    """``hour``:00 on the day ``days`` from today, in ``zone``."""
    day = future_date(days)
    return datetime(day.year, day.month, day.day, hour, 0, tzinfo=zone)
