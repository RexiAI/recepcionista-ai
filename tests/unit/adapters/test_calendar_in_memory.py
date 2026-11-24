"""Unit tests for the in-memory calendar gateway boundaries."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from app.adapters.calendar.in_memory import InMemoryCalendarGateway
from app.domain.errors import CalendarErrorKind
from app.domain.events import BusyPeriod, Slot
from app.domain.result import Err, Ok
from tests.support.builders import TZ, make_details


def at(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 11, 24, hour, minute, tzinfo=TZ)


def make_calendar() -> InMemoryCalendarGateway:
    return InMemoryCalendarGateway(slot_length=timedelta(hours=1), timezone=TZ)


def test_empty_range_has_no_slots() -> None:
    result = make_calendar().list_free_slots(at(9), at(9))

    assert isinstance(result, Ok)
    assert result.value == []


def test_inverted_range_is_a_typed_error() -> None:
    result = make_calendar().list_free_slots(at(12), at(9))

    assert isinstance(result, Err)
    assert result.error.kind is CalendarErrorKind.INVALID_RANGE


def test_partial_trailing_slot_is_not_offered() -> None:
    result = make_calendar().list_free_slots(at(9), at(10, 30))

    assert isinstance(result, Ok)
    assert [slot.start for slot in result.value] == [at(9)]


def test_fully_busy_range_has_no_slots() -> None:
    calendar = make_calendar()
    calendar.add_busy(BusyPeriod(start=at(9), end=at(11)))

    result = calendar.list_free_slots(at(9), at(11))

    assert isinstance(result, Ok)
    assert result.value == []


def test_booking_twice_marks_the_slot_taken() -> None:
    calendar = make_calendar()
    slot = Slot(start=at(9), end=at(10))

    first = calendar.book(slot, make_details())
    second = calendar.book(slot, make_details())

    assert isinstance(first, Ok)
    assert isinstance(second, Err)
    assert second.error.kind is CalendarErrorKind.SLOT_TAKEN


def test_booked_slot_no_longer_lists_as_free() -> None:
    calendar = make_calendar()
    calendar.book(Slot(start=at(9), end=at(10)), make_details())

    result = calendar.list_free_slots(at(9), at(11))

    assert isinstance(result, Ok)
    assert [slot.start for slot in result.value] == [at(10)]


def test_event_ids_are_unique() -> None:
    calendar = make_calendar()

    first = calendar.book(Slot(start=at(9), end=at(10)), make_details())
    second = calendar.book(Slot(start=at(10), end=at(11)), make_details())

    assert isinstance(first, Ok)
    assert isinstance(second, Ok)
    assert first.value != second.value


def test_details_are_rendered_into_the_event_description() -> None:
    calendar = make_calendar()
    details = make_details(name="Dana Ruiz")

    booked = calendar.book(Slot(start=at(9), end=at(10)), details)

    assert isinstance(booked, Ok)
    assert "Dana Ruiz" in calendar.descriptions[booked.value]


@pytest.mark.parametrize("hour", [9, 13])
def test_range_boundaries_are_inclusive_of_whole_slots(hour: int) -> None:
    result = make_calendar().list_free_slots(at(hour), at(hour + 2))

    assert isinstance(result, Ok)
    assert [slot.start for slot in result.value] == [at(hour), at(hour + 1)]


def test_slot_grid_is_whole_slots_after_an_unaligned_start() -> None:
    calendar = make_calendar()
    start = at(9, 15)

    result = calendar.list_free_slots(start, at(12))

    assert isinstance(result, Ok)
    assert [slot.start for slot in result.value] == [at(10), at(11)]
