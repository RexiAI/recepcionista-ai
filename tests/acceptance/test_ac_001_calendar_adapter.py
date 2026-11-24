"""Acceptance tests for AC-001-11, AC-001-12, AC-001-13 — calendar adapter."""

from __future__ import annotations

from datetime import datetime, timedelta

from app.adapters.calendar.in_memory import InMemoryCalendarGateway
from app.domain.errors import CalendarErrorKind
from app.domain.events import BusyPeriod, Slot
from app.domain.result import Err, Ok
from tests.support.builders import TZ, make_details


def make_calendar(**kwargs: object) -> InMemoryCalendarGateway:
    return InMemoryCalendarGateway(
        slot_length=timedelta(hours=1),
        timezone=TZ,
        **kwargs,  # type: ignore[arg-type]
    )


def at(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 11, 24, hour, minute, tzinfo=TZ)


def test_ac_001_11_list_free_slots_in_range() -> None:
    """AC-001-11: list free slots in range."""
    calendar = make_calendar()
    calendar.add_busy(BusyPeriod(start=at(10), end=at(11)))

    result = calendar.list_free_slots(at(9), at(13))

    assert isinstance(result, Ok)
    assert [slot.start for slot in result.value] == [at(9), at(11), at(12)]
    assert [slot.start for slot in result.value] == sorted(slot.start for slot in result.value)


def test_ac_001_11_partial_overlap_removes_the_overlapping_slot() -> None:
    """AC-001-11: partial overlap removes the overlapping slot."""
    calendar = make_calendar()
    calendar.add_busy(BusyPeriod(start=at(9, 30), end=at(10, 30)))

    result = calendar.list_free_slots(at(9), at(13))

    assert isinstance(result, Ok)
    assert [slot.start for slot in result.value] == [at(11), at(12)]


def test_ac_001_12_book_a_slot_returns_the_event_id() -> None:
    """AC-001-12: book a slot returns the event id."""
    calendar = make_calendar()
    slot = Slot(start=at(9), end=at(10))

    result = calendar.book(slot, make_details())

    assert isinstance(result, Ok)
    assert result.value
    assert calendar.booked[result.value] == slot


def test_ac_001_13_booking_failure_is_a_typed_error() -> None:
    """AC-001-13: booking failure is a typed error."""
    calendar = make_calendar()
    slot = Slot(start=at(9), end=at(10))
    calendar.add_busy(BusyPeriod(start=at(9), end=at(10)))

    taken = calendar.book(slot, make_details())
    unavailable = make_calendar(available=False).book(slot, make_details())

    assert isinstance(taken, Err)
    assert taken.error.kind is CalendarErrorKind.SLOT_TAKEN
    assert isinstance(unavailable, Err)
    assert unavailable.error.kind is CalendarErrorKind.UNAVAILABLE
