"""Acceptance tests for spec 016 AC-016-22 .. AC-016-29 — cancelling a turn's booking."""

from __future__ import annotations

import json
import logging
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from app.domain.errors import CalendarError, CalendarErrorKind
from app.domain.events import Slot
from app.services.booking_tools import BookingTools
from tests.support.dates import future_day, future_slot
from tests.support.selfhosted import sh_config
from tests.support.whatsapp import FakeCalendar

MADRID = ZoneInfo("Europe/Madrid")
NOW = datetime.combine(date.today(), time(9, 0), tzinfo=UTC)
CALLER = "+34600111222"
FIND_ARGS: dict[str, str] = {"date_from": future_day(1), "date_to": future_day(1)}
BOOK_ARGS: dict[str, str] = {"slot_id": "s1", "caller_name": "Marta", "caller_phone": CALLER}
TENANT = "sh"


def slot_at(hour: int = 9) -> Slot:
    start = future_slot(hour, MADRID, 1)
    return Slot(start=start, end=start + timedelta(hours=1))


def tools_over(calendar: FakeCalendar) -> BookingTools:
    return BookingTools(calendar, sh_config(), lambda: NOW)


def calendar_with_slot() -> FakeCalendar:
    calendar = FakeCalendar()
    calendar.slots = [slot_at()]
    return calendar


def booked_tools() -> tuple[BookingTools, FakeCalendar, Any]:
    calendar = calendar_with_slot()
    tools = tools_over(calendar)
    tools.execute("find_slots", FIND_ARGS)
    result = tools.execute("book_slot", BOOK_ARGS)
    return tools, calendar, result


def booking_message(result: Any, tool_call_id: str = "t2") -> dict[str, Any]:
    return {"role": "tool", "tool_call_id": tool_call_id, "content": json.dumps(result.payload)}


def contents(messages: tuple[dict[str, Any], ...]) -> list[Any]:
    return [json.loads(message["content"]) for message in messages if message["role"] == "tool"]


def test_s016_ac_016_22_successful_cancel_annotates_the_tool_result() -> None:
    tools, calendar, result = booked_tools()
    message = booking_message(result)

    actual = tools.cancel_unconfirmed(({"role": "user", "content": "quiero cita"}, message))

    assert calendar.cancels == ["evt-1"]
    assert contents(actual) == [{"event_id": "evt-1", "slot_id": "s1", "cancelled": True}]
    assert tools.booking is None


def test_s016_ac_016_23_failed_cancel_is_annotated_and_the_booking_stays() -> None:
    tools, calendar, result = booked_tools()
    calendar.cancel_error = CalendarError(CalendarErrorKind.CANCEL_FAILED, "provider said no")

    actual = tools.cancel_unconfirmed((booking_message(result),))
    again = tools.execute("book_slot", BOOK_ARGS)

    assert contents(actual) == [
        {
            "event_id": "evt-1",
            "slot_id": "s1",
            "cancelled": False,
            "error": "CANCEL_FAILED",
        }
    ]
    assert tools.booking is not None and tools.booking.event_id == "evt-1"
    assert again.ok and again.payload["event_id"] == "evt-1"
    assert len(calendar.booked) == 1


def test_s016_ac_016_24_turn_with_no_booking_triggers_no_cancel() -> None:
    calendar = calendar_with_slot()
    tools = tools_over(calendar)
    found = tools.execute("find_slots", FIND_ARGS)
    history = (
        {"role": "user", "content": "¿qué hueco hay?"},
        {"role": "tool", "tool_call_id": "t1", "content": json.dumps(found.payload)},
    )

    actual = tools.cancel_unconfirmed(history)

    assert calendar.cancels == []
    assert actual == history
    assert all(out is original for out, original in zip(actual, history, strict=False))


def test_s016_ac_016_25_calendar_that_raises_never_escapes() -> None:
    class RaisingCalendar(FakeCalendar):
        def cancel(self, booking_ref: str) -> Any:
            raise RuntimeError(f"broken adapter for {booking_ref}")

    tools = BookingTools(RaisingCalendar(), sh_config(), lambda: NOW)
    message = {
        "role": "tool",
        "tool_call_id": "t2",
        "content": json.dumps({"event_id": "evt-1", "slot_id": "s1"}),
    }

    actual = tools.cancel_unconfirmed((message,))

    assert contents(actual) == [
        {
            "event_id": "evt-1",
            "slot_id": "s1",
            "cancelled": False,
            "error": "CANCEL_FAILED",
        }
    ]


def test_s016_ac_016_26_failed_cancel_log_carries_no_customer_data(
    caplog: pytest.LogCaptureFixture,
) -> None:
    tools, calendar, result = booked_tools()
    calendar.cancel_error = CalendarError(CalendarErrorKind.CANCEL_FAILED, "provider said no")
    caplog.set_level(logging.WARNING)

    tools.cancel_unconfirmed((booking_message(result),))

    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert any(TENANT in message and "CANCEL_FAILED" in message for message in warnings)
    ours = [r.getMessage() for r in caplog.records if r.name == "app.services.booking_tools"]
    for forbidden in ("Marta", "+34600111222", "34600111222", "@book.example.com", "evt-1"):
        assert all(forbidden not in message for message in ours)


def test_s016_ac_016_27_released_slot_can_be_booked_again() -> None:
    tools, calendar, result = booked_tools()
    tools.cancel_unconfirmed((booking_message(result),))

    again = tools.execute("book_slot", BOOK_ARGS)

    assert len(calendar.booked) == 2
    assert again.payload["event_id"] == "evt-2"
    assert tools.booking is not None and tools.booking.event_id == "evt-2"


def test_s016_ac_016_28_input_history_is_not_mutated() -> None:
    tools, _, result = booked_tools()
    message = booking_message(result)

    actual = tools.cancel_unconfirmed((message,))

    assert "cancelled" not in message
    assert actual[0] is not message
    assert "cancelled" in json.loads(actual[0]["content"])


def test_s016_ac_016_29_already_resolved_booking_is_not_cancelled_twice() -> None:
    calendar = calendar_with_slot()
    tools = tools_over(calendar)
    message = {
        "role": "tool",
        "tool_call_id": "t2",
        "content": json.dumps({"event_id": "evt-1", "slot_id": "s1", "cancelled": True}),
    }

    actual = tools.cancel_unconfirmed((message,))

    assert calendar.cancels == []
    assert actual == (message,)
    assert actual[0] is message
