"""One timestamp policy for every boundary that hands back a datetime.

Vendor payloads, SQLite columns, and fixtures all disagree about whether a
datetime carries a timezone. Everything that crosses a boundary normalizes here,
so the "naive means UTC" decision has one home instead of one copy per layer.
"""

from __future__ import annotations

from datetime import datetime, timezone


def ensure_utc(value: datetime) -> datetime:
    """Treat a naive timestamp as UTC; convert an aware one."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


WIRE_FORMAT = "%Y-%m-%dT%H:%M:%S.%f"


def to_wire(value: datetime) -> str:
    """A fixed-width UTC string that sorts chronologically (for SQL ordering and cutoffs)."""
    return ensure_utc(value).strftime(WIRE_FORMAT)


def from_wire(value: str) -> datetime:
    return datetime.strptime(value, WIRE_FORMAT).replace(tzinfo=timezone.utc)
