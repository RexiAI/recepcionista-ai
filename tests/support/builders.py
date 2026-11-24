"""Test-data builders (docs/TESTING.md §Test Data (Builder Pattern))."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from app.domain.call_log import CallLogEntry
from app.domain.caller import CallerDetails
from app.domain.enums import CallOutcome, Language, Urgency
from app.domain.events import EndOfCallEvent, Slot
from app.domain.outcomes import CallResult

TZ = ZoneInfo("America/New_York")

DEFAULT_DETAILS: dict[str, Any] = {
    "name": "Pat Rivera",
    "callback_phone": "+13055550100",
    "service_address": "1200 Biscayne Blvd, Miami FL",
    "problem_description": "the kitchen faucet is dripping",
    "urgency": Urgency.SOON,
    "preferred_language": Language.EN,
    "preferred_time_window": "",
}

ENDED_AT = datetime(2026, 11, 24, 14, 0, tzinfo=timezone.utc)


def make_details(**overrides: Any) -> CallerDetails:
    return CallerDetails(**{**DEFAULT_DETAILS, **overrides})


def make_slot(start: datetime | None = None) -> Slot:
    slot_start = start or datetime(2026, 11, 24, 9, 0, tzinfo=TZ)
    return Slot(start=slot_start, end=slot_start + timedelta(hours=1))


def make_event(**overrides: Any) -> EndOfCallEvent:
    values: dict[str, Any] = {
        "call_id": "call-abc-123",
        "duration_seconds": 125,
        "detected_languages": (Language.EN, Language.ES),
        "outcome": CallOutcome.BOOKED,
        "ended_at": ENDED_AT,
        "cost_minor_units": 34,
    }
    return EndOfCallEvent(**{**values, **overrides})


def make_result(**overrides: Any) -> CallResult:
    values: dict[str, Any] = {
        "status": CallOutcome.BOOKED,
        "details": make_details(),
        "event_id": "gcal-event-1",
        "slot": make_slot(),
    }
    return CallResult(**{**values, **overrides})


def make_not_booked_result(**overrides: Any) -> CallResult:
    values: dict[str, Any] = {"status": CallOutcome.NOT_BOOKED, "event_id": None, "slot": None}
    return make_result(**{**values, **overrides})


def make_entry(**overrides: Any) -> CallLogEntry:
    values: dict[str, Any] = {
        "call_id": "call-abc-123",
        "duration_seconds": 120,
        "detected_languages": (Language.EN, Language.ES),
        "outcome": CallOutcome.BOOKED,
        "cost_minor_units": 60,
        "recorded_at": ENDED_AT,
        "backend_outcome": None,
    }
    return CallLogEntry(**{**values, **overrides})
