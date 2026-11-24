"""Acceptance tests for AC-001-20, AC-001-21, AC-001-22 — booking service."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from app.adapters.calendar.in_memory import InMemoryCalendarGateway
from app.domain.enums import CallOutcome, Urgency
from app.domain.errors import CalendarError, CalendarErrorKind
from app.domain.events import BusyPeriod
from app.domain.result import Ok
from app.services.booking_service import BookingService
from tests.support.builders import TZ, make_details

# 13:00 UTC is 08:00 in America/New_York on 2026-11-24.
NOW = datetime(2026, 11, 24, 13, 0, tzinfo=timezone.utc)


def at(hour: int) -> datetime:
    return datetime(2026, 11, 24, hour, 0, tzinfo=TZ)


def make_calendar(**kwargs: Any) -> InMemoryCalendarGateway:
    return InMemoryCalendarGateway(slot_length=timedelta(hours=1), timezone=TZ, **kwargs)


def test_ac_001_20_only_free_slots_are_offered() -> None:
    """AC-001-20: only free slots are offered."""
    calendar = make_calendar()
    calendar.add_busy(BusyPeriod(start=at(8), end=at(11)))
    service = BookingService(calendar, horizon=timedelta(hours=4))

    result = service.list_bookable_slots(NOW)

    assert isinstance(result, Ok)
    assert [slot.start for slot in result.value] == [at(11)]


def test_ac_001_20_offers_at_most_the_three_nearest_free_slots() -> None:
    """AC-001-20: offers at most the three nearest free slots."""
    service = BookingService(make_calendar(), horizon=timedelta(hours=6))

    result = service.list_bookable_slots(NOW)

    assert isinstance(result, Ok)
    assert [slot.start for slot in result.value] == [at(8), at(9), at(10)]


def test_ac_001_21_booked_event_carries_all_collected_details() -> None:
    """AC-001-21: booked event carries all collected details."""
    calendar = make_calendar()
    service = BookingService(calendar, horizon=timedelta(hours=2))
    details = make_details(
        problem_description="there is an active leak under the sink",
        urgency=Urgency.EMERGENCY_NOW,
    )

    attempt = service.book_next_available(details, NOW)

    assert attempt.status is CallOutcome.BOOKED
    assert attempt.event_id is not None
    content = calendar.descriptions[attempt.event_id]
    for value in (
        details.name,
        details.callback_phone,
        details.service_address,
        details.problem_description,
        details.urgency.value,
        details.preferred_language.value,
    ):
        assert value in content


def test_ac_001_22_booking_failure_degrades_to_not_booked() -> None:
    """AC-001-22: booking failure degrades to not booked."""
    calendar = make_calendar(book_failure=CalendarError(kind=CalendarErrorKind.SLOT_TAKEN))
    service = BookingService(calendar, horizon=timedelta(hours=2))

    attempt = service.book_next_available(make_details(), NOW)

    assert attempt.status is CallOutcome.NOT_BOOKED
    assert attempt.event_id is None
    assert attempt.error is not None
    assert attempt.error.kind is CalendarErrorKind.SLOT_TAKEN
