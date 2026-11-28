"""Acceptance tests for spec 016 AC-016-04 .. AC-016-07 — in-memory calendar cancellation."""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.adapters.calendar.in_memory import InMemoryCalendarGateway
from app.domain.errors import CalendarError, CalendarErrorKind
from app.domain.events import Slot
from app.domain.result import Err, Ok
from tests.support.builders import make_details

MADRID = ZoneInfo("Europe/Madrid")
SLOT = Slot(
    start=datetime(2026, 12, 1, 9, 0, tzinfo=MADRID),
    end=datetime(2026, 12, 1, 10, 0, tzinfo=MADRID),
)


def make_calendar(cancel_failure: CalendarError | None = None) -> InMemoryCalendarGateway:
    return InMemoryCalendarGateway(timedelta(hours=1), MADRID, cancel_failure=cancel_failure)


def test_s016_ac_016_04_cancelling_a_booking_frees_its_slot() -> None:
    calendar = make_calendar()
    assert calendar.book(SLOT, make_details()) == Ok("gcal-event-1")

    actual = calendar.cancel("gcal-event-1")

    assert actual == Ok(None)
    assert "gcal-event-1" not in calendar.booked
    assert "gcal-event-1" not in calendar.descriptions
    offered = calendar.list_free_slots(SLOT.start, SLOT.end)
    assert offered == Ok([SLOT])


def test_s016_ac_016_05_unknown_reference_is_a_value() -> None:
    calendar = make_calendar()

    actual = calendar.cancel("gcal-event-9")

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.UNKNOWN_BOOKING
    assert calendar.booked == {}


def test_s016_ac_016_06_cancelled_slot_can_be_booked_again_under_a_new_reference() -> None:
    calendar = make_calendar()
    calendar.book(SLOT, make_details())
    calendar.cancel("gcal-event-1")

    actual = calendar.book(SLOT, make_details())

    assert actual == Ok("gcal-event-2")
    assert list(calendar.booked) == ["gcal-event-2"]


def test_s016_ac_016_07_configured_cancel_failure_keeps_the_booking() -> None:
    calendar = make_calendar(
        cancel_failure=CalendarError(CalendarErrorKind.CANCEL_FAILED, "provider said no")
    )
    calendar.book(SLOT, make_details())

    actual = calendar.cancel("gcal-event-1")

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.CANCEL_FAILED
    assert "gcal-event-1" in calendar.booked
    assert calendar.list_free_slots(SLOT.start, SLOT.end) == Ok([])
