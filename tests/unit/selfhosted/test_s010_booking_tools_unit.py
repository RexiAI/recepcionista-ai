"""Unit tests for spec 010 Task 5 edges the acceptance scenarios do not reach."""

from __future__ import annotations

from datetime import UTC

import pytest

from app.domain.booking_tools import TOOL_DEFINITIONS
from app.domain.errors import CalendarError, CalendarErrorKind
from app.services.booking_tools import BookingTools
from tests.acceptance.test_s010_ac_005_booking_tools import (
    CALLER,
    NOW,
    find,
    five_slots_calendar,
    make_tools,
)
from tests.support.dates import future_day, future_slot
from tests.support.selfhosted import MADRID, sh_config
from tests.support.whatsapp import FakeCalendar


def test_s010_tool_definitions_are_function_schemas() -> None:
    names = [tool["function"]["name"] for tool in TOOL_DEFINITIONS]

    assert names == ["find_slots", "book_slot"]


def test_s010_arguments_may_arrive_as_json_text() -> None:
    result = make_tools(five_slots_calendar()).execute(
        "find_slots", f'{{"date_from": "{future_day(1)}", "date_to": "{future_day(2)}"}}'
    )

    assert result.ok


@pytest.mark.parametrize("raw", ["{not json", "[1]", "null"])
def test_s010_non_object_arguments_are_invalid(raw: str) -> None:
    assert make_tools(FakeCalendar()).execute("find_slots", raw).error == "INVALID_ARGUMENTS"


@pytest.mark.parametrize("missing", ["slot_id", "caller_name", "caller_phone"])
def test_s010_book_slot_requires_every_argument(missing: str) -> None:
    tools = make_tools(five_slots_calendar())
    find(tools)
    args = {"slot_id": "s1", "caller_name": "Ana", "caller_phone": CALLER}
    del args[missing]

    assert tools.execute("book_slot", args).error == "INVALID_ARGUMENTS"


def test_s010_find_slots_calendar_error_is_a_tool_error() -> None:
    calendar = FakeCalendar()
    calendar.list_error = CalendarError(CalendarErrorKind.UNAVAILABLE, "down")

    assert find(make_tools(calendar)).error == "UNAVAILABLE"


def test_s010_find_slots_in_the_past_is_clamped_to_now() -> None:
    calendar = FakeCalendar()
    tools = BookingTools(calendar, sh_config(), lambda: NOW)

    result = tools.execute("find_slots", {"date_from": "2020-01-01", "date_to": "2020-01-02"})

    assert result.ok and result.payload["slots"] == []


def test_s010_same_slot_keeps_its_id_across_searches() -> None:
    tools = make_tools(five_slots_calendar())

    first = find(tools).payload["slots"][0]["slot_id"]
    second = find(tools).payload["slots"][0]["slot_id"]

    assert first == second == "s1"


def test_s010_booked_slot_is_exposed_for_the_call_result() -> None:
    tools = make_tools(five_slots_calendar())
    find(tools)
    tools.execute("book_slot", {"slot_id": "s2", "caller_name": "Ana", "caller_phone": CALLER})

    assert tools.booking is not None
    assert tools.booking.event_id == "evt-1"
    assert tools.booking.details.name == "Ana"
    assert tools.booking.slot.start.astimezone(UTC) == future_slot(10, MADRID, 1).astimezone(UTC)
