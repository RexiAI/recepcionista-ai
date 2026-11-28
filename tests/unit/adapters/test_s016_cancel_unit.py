"""Unit tests for the spec 016 cancel edges the acceptance scenarios do not reach."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
import pytest

from app.adapters.calendar.calcom import CalcomCalendarGateway
from app.adapters.calendar.calendly import CalendlyCalendarGateway
from app.adapters.calendar.in_memory import InMemoryCalendarGateway
from app.domain.errors import CalendarError, CalendarErrorKind
from app.domain.events import Slot
from app.domain.result import Err, Ok
from tests.support.builders import make_details
from tests.support.calendar_stubs import (
    API_KEY,
    Recorder,
    json_reply,
    make_http,
    provider_tenant,
)

MADRID = ZoneInfo("Europe/Madrid")
SLOT = Slot(
    start=datetime(2026, 12, 1, 9, 0, tzinfo=MADRID),
    end=datetime(2026, 12, 1, 10, 0, tzinfo=MADRID),
)
NEXT_SLOT = Slot(
    start=datetime(2026, 12, 1, 10, 0, tzinfo=MADRID),
    end=datetime(2026, 12, 1, 11, 0, tzinfo=MADRID),
)
EVENT_URI = "https://api.calendly.com/scheduled_events/EV1"


def memory(*, cancel_failure: CalendarError | None = None) -> InMemoryCalendarGateway:
    return InMemoryCalendarGateway(timedelta(hours=1), MADRID, cancel_failure=cancel_failure)


def calcom(recorder: Recorder) -> CalcomCalendarGateway:
    return CalcomCalendarGateway(provider_tenant("calcom"), API_KEY, make_http(recorder))


def calendly(recorder: Recorder) -> CalendlyCalendarGateway:
    return CalendlyCalendarGateway(provider_tenant("calendly"), API_KEY, make_http(recorder))


def test_s016_in_memory_blank_reference_wins_over_a_configured_failure() -> None:
    calendar = memory(
        cancel_failure=CalendarError(CalendarErrorKind.CANCEL_FAILED, "provider said no")
    )

    actual = calendar.cancel("  \t ")

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.UNKNOWN_BOOKING


def test_s016_in_memory_second_cancel_of_the_same_reference_is_unknown() -> None:
    calendar = memory()
    calendar.book(SLOT, make_details())
    calendar.cancel("gcal-event-1")

    actual = calendar.cancel("gcal-event-1")

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.UNKNOWN_BOOKING


def test_s016_in_memory_event_ids_are_never_reused_after_a_cancel() -> None:
    calendar = memory()
    assert calendar.book(SLOT, make_details()) == Ok("gcal-event-1")
    calendar.cancel("gcal-event-1")

    second = calendar.book(SLOT, make_details())
    third = calendar.book(NEXT_SLOT, make_details())

    assert (second, third) == (Ok("gcal-event-2"), Ok("gcal-event-3"))


def test_s016_staff_blank_reference_never_reaches_the_transport() -> None:
    recorder = Recorder(json_reply(200, {}))

    actual = calendly(recorder).cancel("")

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.UNKNOWN_BOOKING
    assert recorder.requests == []


def test_s016_staff_transport_error_names_no_status_and_fails(
    caplog: pytest.LogCaptureFixture,
) -> None:
    recorder = Recorder(httpx.ConnectError("boom"))
    caplog.set_level(logging.WARNING)

    actual = calcom(recorder).cancel("bk_1")

    assert len(recorder.requests) == 3
    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.CANCEL_FAILED
    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert any(
        "acme" in message and "status=none" in message and "CANCEL_FAILED" in message
        for message in warnings
    )


@pytest.mark.parametrize(
    "reference",
    ["scheduled_events/EV1", "https://api.calendly.com", "https://api.calendly.com/"],
)
def test_s016_calendly_refuses_a_reference_with_no_hosted_path(reference: str) -> None:
    recorder = Recorder(json_reply(200, {}))

    actual = calendly(recorder).cancel(reference)

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.UNKNOWN_BOOKING
    assert recorder.requests == []


def test_s016_calendly_resolution_failure_that_is_not_404_is_a_cancel_failure() -> None:
    recorder = Recorder(json_reply(500, {}))

    actual = calendly(recorder).cancel(f"{EVENT_URI}/invitees/INV1")

    assert len(recorder.requests) == 3
    assert all(request.method == "GET" for request in recorder.requests)
    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.CANCEL_FAILED


def test_s016_calendly_unparsable_invitee_body_is_a_cancel_failure() -> None:
    recorder = Recorder(httpx.Response(200, content=b"<html>not json"))

    actual = calendly(recorder).cancel(f"{EVENT_URI}/invitees/INV1")

    assert [request.method for request in recorder.requests] == ["GET"]
    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.CANCEL_FAILED
