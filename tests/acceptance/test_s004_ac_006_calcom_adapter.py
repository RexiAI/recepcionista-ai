"""Acceptance tests for spec 004 AC-006-01 .. AC-006-06 — Cal.com adapter."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, time, timedelta

import httpx
import pytest

from app.adapters.calendar.calcom import CalcomCalendarGateway
from app.domain.errors import CalendarErrorKind
from app.domain.events import Slot
from app.domain.result import Err, Ok
from tests.support.builders import make_details
from tests.support.calendar_stubs import (
    API_KEY,
    CALCOM_SLOT_TAKEN,
    CALENDAR_BOOKING_OK,
    CALENDAR_SLOTS_OK,
    Recorder,
    json_reply,
    make_http,
    provider_tenant,
)
from tests.support.dates import future_date

DAY = datetime.combine(future_date(), time(0, 0), tzinfo=UTC)
SLOT = Slot(
    DAY.replace(hour=9),
    DAY.replace(hour=9, minute=30),
    staff_id="ana",
)
DETAILS = make_details(name="Marta", callback_phone="+34600111222")


def gateway(recorder: Recorder) -> CalcomCalendarGateway:
    return CalcomCalendarGateway(provider_tenant("calcom"), API_KEY, make_http(recorder))


def test_ac_006_01_list_slots() -> None:
    recorder = Recorder(json_reply(200, CALENDAR_SLOTS_OK))

    actual = gateway(recorder).list_free_slots(DAY, DAY + timedelta(days=1))

    request = recorder.requests[0]
    assert request.method == "GET"
    assert request.url.path == "/v2/slots"
    assert request.url.params["eventTypeId"] == "12345"
    assert request.headers["Authorization"] == f"Bearer {API_KEY}"
    assert isinstance(actual, Ok)
    assert [(s.start.isoformat(), s.staff_id) for s in actual.value] == [
        (f"{DAY.date()}T09:00:00+00:00", "ana"),
        (f"{DAY.date()}T09:30:00+00:00", "ana"),
    ]
    assert all(s.end - s.start == timedelta(minutes=30) for s in actual.value)
    assert all(s.start.utcoffset() == timedelta(0) for s in actual.value)


def test_ac_006_02_create_booking() -> None:
    recorder = Recorder(json_reply(201, CALENDAR_BOOKING_OK))

    actual = gateway(recorder).book(SLOT, DETAILS)

    request = recorder.requests[0]
    body = recorder.body()
    assert request.method == "POST"
    assert request.url.path == "/v2/bookings"
    assert body["eventTypeId"] == 12345
    assert body["start"] == f"{DAY.date()}T09:00:00Z"
    assert body["attendee"]["name"] == "Marta"
    assert body["attendee"]["email"] == "34600111222@book.example.com"
    assert body["attendee"]["timeZone"] == "Europe/Madrid"
    assert "+34600111222" in body["bookingFieldsResponses"]["notes"]
    assert actual == Ok("bk_1")


def test_ac_006_03_slot_no_longer_available() -> None:
    actual = gateway(Recorder(json_reply(400, CALCOM_SLOT_TAKEN))).book(SLOT, DETAILS)

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.SLOT_TAKEN


def test_ac_006_04_upstream_error_not_leaked(caplog: pytest.LogCaptureFixture) -> None:
    body = {"status": "error", "error": {"message": "invalid key cal_xxx"}}
    caplog.set_level(logging.DEBUG)

    actual = gateway(Recorder(json_reply(401, body))).list_free_slots(DAY, DAY + timedelta(days=1))

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.UNAVAILABLE
    assert "invalid key" not in actual.error.detail
    assert "cal_xxx" not in actual.error.detail
    assert "invalid key cal_xxx" in caplog.text
    assert API_KEY not in caplog.text


def test_ac_006_05_exhausted_retries() -> None:
    actual = gateway(Recorder(json_reply(503, {}))).book(SLOT, DETAILS)

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.UNAVAILABLE


def test_ac_006_06_unparsable_body() -> None:
    recorder = Recorder(httpx.Response(200, content=b"<html>not json"))

    actual = gateway(recorder).list_free_slots(DAY, DAY + timedelta(days=1))

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.UNAVAILABLE
