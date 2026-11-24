"""Unit tests for booking-service edge cases."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from app.adapters.calendar.in_memory import InMemoryCalendarGateway
from app.domain.enums import CallOutcome
from app.domain.errors import CalendarError, CalendarErrorKind
from app.domain.events import BusyPeriod
from app.domain.result import Err, Ok
from app.services.booking_service import BookingService
from tests.support.builders import TZ, make_details

NOW = datetime(2026, 11, 24, 13, 0, tzinfo=timezone.utc)


def at(hour: int) -> datetime:
    return datetime(2026, 11, 24, hour, 0, tzinfo=TZ)


def make_calendar(**kwargs: Any) -> InMemoryCalendarGateway:
    return InMemoryCalendarGateway(slot_length=timedelta(hours=1), timezone=TZ, **kwargs)


def test_no_free_slots_degrades_to_not_booked() -> None:
    calendar = make_calendar()
    calendar.add_busy(BusyPeriod(start=at(8), end=at(10)))
    service = BookingService(calendar, horizon=timedelta(hours=2))

    attempt = service.book_next_available(make_details(), NOW)

    assert attempt.status is CallOutcome.NOT_BOOKED
    assert attempt.event_id is None
    assert attempt.error is not None
    assert attempt.error.kind is CalendarErrorKind.UNAVAILABLE


def test_calendar_listing_failure_degrades_to_not_booked() -> None:
    service = BookingService(make_calendar(available=False), horizon=timedelta(hours=2))

    attempt = service.book_next_available(make_details(), NOW)

    assert attempt.status is CallOutcome.NOT_BOOKED
    assert attempt.error is not None
    assert attempt.error.kind is CalendarErrorKind.UNAVAILABLE


def test_listing_an_unavailable_calendar_returns_the_typed_error() -> None:
    service = BookingService(make_calendar(available=False), horizon=timedelta(hours=2))

    result = service.list_bookable_slots(NOW)

    assert isinstance(result, Err)
    assert result.error.kind is CalendarErrorKind.UNAVAILABLE


def test_slot_starting_at_the_horizon_end_is_not_offered() -> None:
    service = BookingService(make_calendar(), horizon=timedelta(hours=2))

    result = service.list_bookable_slots(NOW)

    assert isinstance(result, Ok)
    assert [slot.start for slot in result.value] == [at(8), at(9)]


def test_booking_uses_the_nearest_slot() -> None:
    calendar = make_calendar()
    calendar.add_busy(BusyPeriod(start=at(8), end=at(9)))
    service = BookingService(calendar, horizon=timedelta(hours=3))

    attempt = service.book_next_available(make_details(), NOW)

    assert attempt.status is CallOutcome.BOOKED
    assert attempt.slot is not None
    assert attempt.slot.start == at(9)


def test_calendar_slot_taken_error_is_surfaced() -> None:
    failure = CalendarError(kind=CalendarErrorKind.SLOT_TAKEN, detail="raced")
    service = BookingService(make_calendar(book_failure=failure), horizon=timedelta(hours=2))

    attempt = service.book_next_available(make_details(), NOW)

    assert attempt.status is CallOutcome.NOT_BOOKED
    assert attempt.error == failure
    assert attempt.slot is not None
