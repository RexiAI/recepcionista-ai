"""Acceptance tests for spec 016 AC-016-14 .. AC-016-21 — Calendly cancellation."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from app.adapters.calendar.calendly import CANCELLATION_REASON, CalendlyCalendarGateway
from app.domain.errors import CalendarErrorKind
from app.domain.events import Slot
from app.domain.result import Err, Ok
from tests.support.builders import make_details
from tests.support.calendar_stubs import (
    API_KEY,
    CALENDLY_INVITEE_OK,
    Recorder,
    json_reply,
    make_http,
    provider_tenant,
)

EVENT_URI = "https://api.calendly.com/scheduled_events/EV1"
INVITEE_URI = "https://api.calendly.com/scheduled_events/EV1/invitees/INV1"
SLOT = Slot(
    start=datetime(2026, 12, 1, 9, 0, tzinfo=UTC),
    end=datetime(2026, 12, 1, 9, 30, tzinfo=UTC),
    staff_id="ana",
)
DETAILS = make_details(name="Marta", callback_phone="+34600111222")


def gateway(recorder: Recorder) -> CalendlyCalendarGateway:
    return CalendlyCalendarGateway(provider_tenant("calendly"), API_KEY, make_http(recorder))


def invitee_body(event: str) -> dict[str, object]:
    return {"resource": {"event": event}}


def test_s016_ac_016_14_scheduled_event_reference_is_cancelled_directly() -> None:
    recorder = Recorder(json_reply(201, {}))

    actual = gateway(recorder).cancel(EVENT_URI)

    request = recorder.requests[0]
    assert request.method == "POST"
    assert str(request.url) == f"{EVENT_URI}/cancellation"
    assert request.headers["Authorization"] == f"Bearer {API_KEY}"
    assert recorder.body() == {"reason": CANCELLATION_REASON}
    assert actual == Ok(None)


def test_s016_ac_016_15_invitee_reference_resolves_the_scheduled_event() -> None:
    recorder = Recorder(json_reply(200, invitee_body(EVENT_URI)), json_reply(201, {}))

    actual = gateway(recorder).cancel(INVITEE_URI)

    first, second = recorder.requests
    assert (first.method, str(first.url)) == ("GET", INVITEE_URI)
    assert (second.method, str(second.url)) == ("POST", f"{EVENT_URI}/cancellation")
    assert all(r.headers["Authorization"] == f"Bearer {API_KEY}" for r in recorder.requests)
    assert actual == Ok(None)


def test_s016_ac_016_16_unknown_invitee_makes_no_cancellation_request() -> None:
    recorder = Recorder(json_reply(404, {}))

    actual = gateway(recorder).cancel(INVITEE_URI)

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.UNKNOWN_BOOKING
    assert len(recorder.requests) == 1


def test_s016_ac_016_17_reference_off_api_calendly_is_refused_before_any_request() -> None:
    recorder = Recorder(json_reply(200, {}))

    actual = gateway(recorder).cancel("https://evil.example/scheduled_events/EV1")

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.UNKNOWN_BOOKING
    assert recorder.requests == []


def test_s016_ac_016_18_resolved_event_off_api_calendly_is_refused() -> None:
    recorder = Recorder(json_reply(200, invitee_body("https://evil.example/scheduled_events/EV1")))

    actual = gateway(recorder).cancel(INVITEE_URI)

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.UNKNOWN_BOOKING
    assert [r.method for r in recorder.requests] == ["GET"]


def test_s016_ac_016_19_cancellation_carries_no_customer_data() -> None:
    booked = gateway(Recorder(json_reply(201, CALENDLY_INVITEE_OK))).book(SLOT, DETAILS)
    assert isinstance(booked, Ok)
    recorder = Recorder(json_reply(200, invitee_body(EVENT_URI)), json_reply(201, {}))

    actual = gateway(recorder).cancel(booked.value)

    assert actual == Ok(None)
    cancellation = recorder.requests[1]
    body = recorder.body(1)
    assert body == {"reason": CANCELLATION_REASON}
    serialized = str(cancellation.url) + json.dumps(body)
    for customer_data in ("+34600111222", "34600111222", "34600111222@book.example.com"):
        assert customer_data not in serialized


def test_s016_ac_016_20_upstream_cancellation_failure_is_failed() -> None:
    recorder = Recorder(json_reply(500, {}))

    actual = gateway(recorder).cancel(EVENT_URI)

    assert len(recorder.requests) == 3
    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.CANCEL_FAILED


def test_s016_ac_016_21_booking_still_returns_the_invitee_reference() -> None:
    recorder = Recorder(json_reply(201, CALENDLY_INVITEE_OK))

    actual = gateway(recorder).book(SLOT, DETAILS)

    assert actual == Ok("https://api.calendly.com/invitees/INV1")
