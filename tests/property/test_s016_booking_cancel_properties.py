"""Spec 016 property: cancelling an unconfirmed turn annotates bookings and nothing else.

The hand-written tests pin one history each; this asserts the invariants over arbitrary
ones: an abandon history comes back in the same order, every message that is not a booking
result comes back as the very same object, every booking result is annotated with its own
outcome, each booking is asked about exactly once, and the call's booking memory is
forgotten only where the provider confirmed the cancellation. A second pass over an
annotated history cancels nothing and changes nothing — a cancelled appointment is never
asked for twice.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, TypeGuard
from zoneinfo import ZoneInfo

from hypothesis import given
from hypothesis import strategies as st

from app.domain.errors import CalendarError, CalendarErrorKind
from app.domain.events import Slot
from app.domain.ports import CalendarCancelResult
from app.domain.result import Err, Ok
from app.services.booking_tools import BookingTools
from tests.support.selfhosted import sh_config
from tests.support.whatsapp import FakeCalendar

MADRID = ZoneInfo("Europe/Madrid")
NOW = datetime(2026, 11, 30, 9, 0, tzinfo=UTC)
SLOT_DAY: dict[str, str] = {"date_from": "2026-12-01", "date_to": "2026-12-01"}
BOOK_ARGS: dict[str, str] = {
    "slot_id": "s1",
    "caller_name": "Marta",
    "caller_phone": "+34600111222",
}
FAILED = CalendarError(CalendarErrorKind.CANCEL_FAILED, "provider said no")


@dataclass(frozen=True)
class Noise:
    """A message the cancellation must hand back untouched, whatever it looks like."""

    role: str
    content: Any


@dataclass(frozen=True)
class FindSlots:
    """A ``find_slots`` tool result: an object without an event id, so never a booking."""

    starts: tuple[str, ...]


@dataclass(frozen=True)
class Booking:
    """A ``book_slot`` tool result and what the provider does when asked to cancel it."""

    event_id: str
    slot_id: str | None
    cancels: bool
    annotated: bool


Item = Noise | FindSlots | Booking

CONTENTS = st.one_of(
    st.text(max_size=12),
    st.none(),
    st.integers(),
    st.just("{not json"),
    st.just(json.dumps([1, 2])),
    st.just(json.dumps({"slots": []})),
    st.just(json.dumps({"event_id": ""})),
)
NOISE = st.builds(
    Noise, role=st.sampled_from(["user", "assistant", "system", "tool"]), content=CONTENTS
)
FIND = st.builds(
    FindSlots,
    starts=st.lists(st.from_regex(r"2026-12-0[1-3]T[0-9]{2}:00", fullmatch=True), max_size=2),
)
# (slot id or None for "absent", does the provider cancel it, is it already annotated)
# Slot ids stay off "s1": that is the one real booking's slot, and a second booking of it would
# legitimately clear the call's dedup entry for a booking the provider never touched.
BOOKING_SHAPE = st.tuples(
    st.one_of(st.none(), st.from_regex(r"s[2-9]", fullmatch=True)),
    st.booleans(),
    st.booleans(),
)


@dataclass(frozen=True)
class History:
    """A generated abandon history and what the provider does with its one real booking."""

    items: tuple[Item, ...]
    seeded_cancels: bool


@st.composite
def histories(draw: st.DrawFn) -> History:
    """Items in order, with ids assigned by position so every generated booking id is unique."""
    shapes = draw(st.lists(st.one_of(NOISE, FIND, BOOKING_SHAPE), max_size=4))
    return History(tuple(_items(shapes)), draw(st.booleans()))


def _items(shapes: list[Any]) -> list[Item]:
    """Every drawn shape as an item, in the drawn order."""
    items: list[Item] = []
    for index, shape in enumerate(shapes):
        if isinstance(shape, tuple):
            slot_id, cancels, annotated = shape
            items.append(Booking(f"gen-{index}", slot_id, cancels, annotated))
        else:
            items.append(shape)
    return items


def seeded_booking(history: History) -> Booking:
    """The booking a real ``book_slot`` call made, always reported in the history."""
    return Booking("evt-1", "s1", history.seeded_cancels, annotated=False)


def rendered(item: Item) -> dict[str, Any]:
    """The message a turn would have left in the history for this item."""
    if isinstance(item, Noise):
        return {"role": item.role, "content": item.content}
    if isinstance(item, FindSlots):
        offered = [{"slot_id": f"s{i}", "start": start} for i, start in enumerate(item.starts)]
        return {"role": "tool", "tool_call_id": "t1", "content": json.dumps({"slots": offered})}
    payload: dict[str, Any] = {"event_id": item.event_id}
    if item.slot_id is not None:
        payload["slot_id"] = item.slot_id
    if item.annotated:
        payload["cancelled"] = False
    return {"role": "tool", "tool_call_id": "t2", "content": json.dumps(payload)}


def owned(item: Item) -> TypeGuard[Booking]:
    """Whether the cancellation is the one that annotates this item."""
    return isinstance(item, Booking) and not item.annotated


def expected_annotation(item: Booking) -> dict[str, Any]:
    """The payload the provider's outcome must produce for this booking."""
    if item.cancels:
        return {"event_id": item.event_id, "slot_id": item.slot_id, "cancelled": True}
    return {
        "event_id": item.event_id,
        "slot_id": item.slot_id,
        "cancelled": False,
        "error": CalendarErrorKind.CANCEL_FAILED.value,
    }


class SelectiveCalendar(FakeCalendar):
    """A calendar whose cancellation fails for exactly the references it was told to fail."""

    def __init__(self, failing: frozenset[str]) -> None:
        super().__init__()
        self._failing = failing

    def cancel(self, booking_ref: str) -> CalendarCancelResult:
        self.cancels.append(booking_ref)
        return Err(FAILED) if booking_ref in self._failing else Ok(None)


def canned_tools(
    history: History,
) -> tuple[BookingTools, SelectiveCalendar, tuple[dict[str, Any], ...]]:
    """The call's tools, holding one real booking, plus the history that reports it."""
    items: list[Item] = [seeded_booking(history), *history.items]
    failing = frozenset(
        item.event_id for item in items if isinstance(item, Booking) and not item.cancels
    )
    calendar = SelectiveCalendar(failing)
    start = datetime(2026, 12, 1, 9, 0, tzinfo=MADRID)
    calendar.slots = [Slot(start=start, end=start + timedelta(hours=1))]
    tools = BookingTools(calendar, sh_config(), lambda: NOW)
    tools.execute("find_slots", SLOT_DAY)
    tools.execute("book_slot", BOOK_ARGS)
    return tools, calendar, tuple(rendered(item) for item in items)


@given(history=histories())
def test_s016_cancel_annotates_only_booking_results_and_keeps_the_rest(history: History) -> None:
    tools, calendar, messages = canned_tools(history)
    items: list[Item] = [seeded_booking(history), *history.items]

    actual = tools.cancel_unconfirmed(messages)

    assert len(actual) == len(messages)
    for message, original, item in zip(actual, messages, items, strict=True):
        if not owned(item):
            assert message is original, item
            continue
        assert message["role"] == "tool" and message["tool_call_id"] == original["tool_call_id"]
        assert json.loads(message["content"]) == expected_annotation(item), item
    assert calendar.cancels == [item.event_id for item in items if owned(item)]


@given(history=histories())
def test_s016_cancel_forgets_the_booking_only_when_the_provider_confirmed(history: History) -> None:
    tools, calendar, messages = canned_tools(history)

    actual = tools.cancel_unconfirmed(messages)

    assert json.loads(actual[0]["content"])["cancelled"] is history.seeded_cancels
    if history.seeded_cancels:
        assert tools.booking is None
        tools.execute("book_slot", BOOK_ARGS)
        assert len(calendar.booked) == 2, "a freed slot is bookable again"
    else:
        assert tools.booking is not None and tools.booking.event_id == "evt-1"
        again = tools.execute("book_slot", BOOK_ARGS)
        assert again.ok and again.payload["event_id"] == "evt-1"
        assert len(calendar.booked) == 1, "the booking that survived is still the model's"


@given(history=histories())
def test_s016_a_second_pass_cancels_nothing_and_changes_nothing(history: History) -> None:
    tools, calendar, messages = canned_tools(history)
    first = tools.cancel_unconfirmed(messages)
    asked = list(calendar.cancels)

    second = tools.cancel_unconfirmed(first)

    assert calendar.cancels == asked, "no appointment is cancelled twice"
    assert all(again is once for again, once in zip(second, first, strict=True))
