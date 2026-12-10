"""Acceptance tests for spec 004 AC-007-01 .. AC-007-06 — Calendly adapter."""

from __future__ import annotations

import json
from datetime import UTC, datetime, time, timedelta

from app.adapters.calendar.calendly import CalendlyCalendarGateway
from app.core.tenant_config import TenantConfig
from app.domain.errors import CalendarErrorKind
from app.domain.events import Slot
from app.domain.result import Err, Ok
from tests.support.builders import make_details
from tests.support.calendar_stubs import (
    API_KEY,
    CALENDLY_EVENT_TYPE,
    CALENDLY_INVITEE_OK,
    CALENDLY_PAYMENT_REQUIRED,
    CALENDLY_SLOT_TAKEN,
    CALENDLY_TIMES_OK,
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


def gateway(recorder: Recorder, config: TenantConfig | None = None) -> CalendlyCalendarGateway:
    return CalendlyCalendarGateway(
        config or provider_tenant("calendly"), API_KEY, make_http(recorder)
    )


def test_ac_007_01_list_slots() -> None:
    recorder = Recorder(json_reply(200, CALENDLY_TIMES_OK))

    actual = gateway(recorder).list_free_slots(DAY, DAY + timedelta(days=1))

    request = recorder.requests[0]
    assert request.method == "GET"
    assert request.url.path == "/event_type_available_times"
    assert request.url.params["event_type"] == CALENDLY_EVENT_TYPE
    assert request.headers["Authorization"] == f"Bearer {API_KEY}"
    assert isinstance(actual, Ok)
    assert actual.value == [SLOT]


def test_ac_007_02_range_over_seven_days_split() -> None:
    recorder = Recorder(json_reply(200, CALENDLY_TIMES_OK))

    actual = gateway(recorder).list_free_slots(DAY, DAY + timedelta(days=10))

    assert len(recorder.requests) == 2
    first, second = (r.url.params for r in recorder.requests)
    assert first["start_time"] == f"{DAY.date()}T00:00:00Z"
    assert (
        first["end_time"] == second["start_time"] == f"{(DAY + timedelta(days=7)).date()}T00:00:00Z"
    )
    assert second["end_time"] == f"{(DAY + timedelta(days=10)).date()}T00:00:00Z"
    assert isinstance(actual, Ok)
    assert actual.value == [SLOT]


def test_ac_007_03_create_booking() -> None:
    recorder = Recorder(json_reply(201, CALENDLY_INVITEE_OK))

    actual = gateway(recorder).book(SLOT, DETAILS)

    request = recorder.requests[0]
    body = recorder.body()
    assert request.method == "POST"
    assert request.url.path == "/invitees"
    assert body["event_type"] == CALENDLY_EVENT_TYPE
    assert body["start_time"] == f"{DAY.date()}T09:00:00Z"
    assert body["invitee"]["name"] == "Marta"
    assert body["invitee"]["email"] == "34600111222@book.example.com"
    assert body["invitee"]["timezone"] == "Europe/Madrid"
    assert actual == Ok("https://api.calendly.com/invitees/INV1")


def test_ac_007_07_customer_phone_never_sent() -> None:
    recorder = Recorder(json_reply(201, CALENDLY_INVITEE_OK))

    gateway(recorder).book(SLOT, DETAILS)

    body = recorder.body()
    serialized = json.dumps(body).replace(body["invitee"]["email"], "")
    assert "text_reminder_number" not in json.dumps(body)
    for phone in ("+34600111222", "34600111222", "600111222"):
        assert phone not in serialized


def test_ac_007_04_slot_no_longer_available() -> None:
    actual = gateway(Recorder(json_reply(409, CALENDLY_SLOT_TAKEN))).book(SLOT, DETAILS)

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.SLOT_TAKEN


def test_ac_007_05_paid_event_type() -> None:
    actual = gateway(Recorder(json_reply(400, CALENDLY_PAYMENT_REQUIRED))).book(SLOT, DETAILS)

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.UNAVAILABLE
    assert "require payment" not in actual.error.detail


def test_ac_007_06_exhausted_retries() -> None:
    actual = gateway(Recorder(json_reply(502, {}))).list_free_slots(DAY, DAY + timedelta(days=1))

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.UNAVAILABLE
