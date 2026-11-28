"""Unit tests for the spec 016 cancel annotations the acceptance scenarios do not reach."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

import pytest

from app.services.booking_tools import BookingTools
from tests.support.selfhosted import sh_config
from tests.support.whatsapp import FakeCalendar

NOW = datetime(2026, 11, 30, 9, 0, tzinfo=UTC)


def tools_over(calendar: FakeCalendar) -> BookingTools:
    return BookingTools(calendar, sh_config(), lambda: NOW)


def message(content: Any, role: str = "tool") -> dict[str, Any]:
    return {"role": role, "tool_call_id": "t1", "content": content}


@pytest.mark.parametrize(
    "original",
    [
        message("plain text"),
        message(None),
        message("{not json"),
        message("[1, 2]"),
        message(json.dumps({"event_id": ""})),
        message(json.dumps({"event_id": "evt-1", "slot_id": "s1", "cancelled": False})),
        message(json.dumps({"event_id": "evt-1"}), role="assistant"),
    ],
)
def test_s016_non_booking_messages_are_returned_unchanged(
    original: dict[str, Any],
) -> None:
    calendar = FakeCalendar()

    actual = tools_over(calendar).cancel_unconfirmed((original,))

    assert actual == (original,)
    assert actual[0] is original
    assert calendar.cancels == []


def test_s016_a_booking_without_a_slot_id_still_cancels_and_annotates() -> None:
    calendar = FakeCalendar()
    original = message(json.dumps({"event_id": "evt-1"}))

    actual = tools_over(calendar).cancel_unconfirmed((original,))

    assert calendar.cancels == ["evt-1"]
    assert json.loads(actual[0]["content"]) == {
        "event_id": "evt-1",
        "slot_id": None,
        "cancelled": True,
    }


def test_s016_successful_cancel_keeps_the_other_message_keys() -> None:
    calendar = FakeCalendar()
    original = message(json.dumps({"event_id": "evt-1", "slot_id": "s1"}))

    actual = tools_over(calendar).cancel_unconfirmed((original,))

    assert actual[0] == {
        "role": "tool",
        "tool_call_id": "t1",
        "content": json.dumps({"event_id": "evt-1", "slot_id": "s1", "cancelled": True}),
    }
