"""Acceptance tests for spec 010 AC-005-01 .. AC-005-08 — booking tools via function calling."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from app.domain.errors import CalendarError, CalendarErrorKind
from app.domain.events import Slot
from app.services.booking_tools import BookingTools
from tests.support.dates import future_day, future_slot
from tests.support.selfhosted import MADRID, sh_config
from tests.support.whatsapp import FakeCalendar

NOW = datetime.combine(date.today(), time(9, 0), tzinfo=UTC)
CALLER = "+34600000000"


def slot_at(day: int, hour: int) -> Slot:
    start = future_slot(hour, MADRID, day)
    return Slot(start=start, end=start + timedelta(hours=1))


def make_tools(calendar: FakeCalendar, **overrides: Any) -> BookingTools:
    return BookingTools(calendar, sh_config(**overrides), lambda: NOW)


def five_slots_calendar() -> FakeCalendar:
    calendar = FakeCalendar()
    calendar.slots = [slot_at(1, hour) for hour in (9, 10, 11, 12, 13)]
    return calendar


def find(tools: BookingTools) -> Any:
    return tools.execute("find_slots", {"date_from": future_day(1), "date_to": future_day(2)})


def test_s010_ac_005_01_find_slots_returns_limited_free_slots() -> None:
    result = find(make_tools(five_slots_calendar()))

    assert result.ok
    assert [s["slot_id"] for s in result.payload["slots"]] == ["s1", "s2", "s3"]


def test_s010_ac_005_02_find_slots_clamps_to_booking_horizon() -> None:
    seen: list[tuple[datetime, datetime]] = []

    class Spy(FakeCalendar):
        def list_free_slots(self, start: datetime, end: datetime, staff_id: str | None = None):  # type: ignore[no-untyped-def]
            seen.append((start, end))
            return super().list_free_slots(start, end, staff_id)

    tools = make_tools(Spy())
    tools.execute("find_slots", {"date_from": future_day(0), "date_to": future_day(30)})

    assert seen[0][1] <= NOW + timedelta(days=7)


def test_s010_ac_005_03_book_slot_books_a_found_slot() -> None:
    calendar = five_slots_calendar()
    tools = make_tools(calendar)
    find(tools)

    result = tools.execute(
        "book_slot", {"slot_id": "s1", "caller_name": "Ana", "caller_phone": CALLER}
    )

    assert result.ok
    assert len(calendar.booked) == 1
    assert calendar.booked[0][1].name == "Ana"
    assert calendar.booked[0][1].callback_phone == CALLER


def test_s010_ac_005_04_unknown_slot_rejected() -> None:
    calendar = five_slots_calendar()
    tools = make_tools(calendar)
    find(tools)

    result = tools.execute(
        "book_slot", {"slot_id": "s9", "caller_name": "Ana", "caller_phone": CALLER}
    )

    assert not result.ok and result.error == "UNKNOWN_SLOT"
    assert calendar.booked == []


def test_s010_ac_005_05_calendar_error_returned_to_llm() -> None:
    calendar = five_slots_calendar()
    calendar.book_error = CalendarError(CalendarErrorKind.SLOT_TAKEN, "gone")
    tools = make_tools(calendar)
    find(tools)

    result = tools.execute(
        "book_slot", {"slot_id": "s1", "caller_name": "Ana", "caller_phone": CALLER}
    )

    assert not result.ok and result.error == "SLOT_TAKEN"


def test_s010_ac_005_06_duplicate_booking_is_idempotent() -> None:
    calendar = five_slots_calendar()
    tools = make_tools(calendar)
    find(tools)
    args = {"slot_id": "s1", "caller_name": "Ana", "caller_phone": CALLER}

    first = tools.execute("book_slot", args)
    second = tools.execute("book_slot", args)

    assert first == second
    assert len(calendar.booked) == 1


def test_s010_ac_005_07_unknown_tool() -> None:
    result = make_tools(FakeCalendar()).execute("cancel_everything", {})

    assert not result.ok and result.error == "UNKNOWN_TOOL"


def test_s010_ac_005_08_malformed_arguments() -> None:
    result = make_tools(FakeCalendar()).execute("find_slots", {"date_from": "not-a-date"})

    assert not result.ok and result.error == "INVALID_ARGUMENTS"
