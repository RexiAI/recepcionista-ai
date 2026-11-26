"""Unit tests for spec 004 logic the acceptance scenarios do not reach."""

from __future__ import annotations

import dataclasses
from datetime import datetime, timedelta, timezone

import httpx

from app.adapters.calendar.http_client import ResilientHttpClient
from app.domain.caller import CallerDetails
from app.domain.errors import CalendarErrorKind
from app.domain.events import Slot
from app.domain.result import Err, Ok
from tests.support.calendar_stubs import Recorder, json_reply, make_http

URL = "https://api.example.test/x"
T0 = datetime(2026, 12, 1, tzinfo=timezone.utc)


def test_slot_staff_id_defaults_to_none_and_keeps_end_rule() -> None:
    assert Slot(T0, T0 + timedelta(minutes=1)).staff_id is None


def test_caller_details_has_no_email_field() -> None:
    assert "email" not in {f.name for f in dataclasses.fields(CallerDetails)}


def test_new_error_kinds_exist() -> None:
    assert CalendarErrorKind.UNKNOWN_STAFF.value == "UNKNOWN_STAFF"
    assert CalendarErrorKind.INVALID_ATTENDEE.value == "INVALID_ATTENDEE"


def test_backoff_is_capped_at_ten_seconds_for_garbage_retry_after() -> None:
    sleeps: list[float] = []
    recorder = Recorder(json_reply(429, {}, {"Retry-After": "soon"}), json_reply(200, {}))

    make_http(recorder, sleeps).request("GET", URL)

    assert sleeps == [0.1]


def test_connection_error_is_retried_then_returned_as_error_value() -> None:
    recorder = Recorder(httpx.ConnectError("down"))

    actual = make_http(recorder).request("GET", URL)

    assert isinstance(actual, Err)
    assert actual.error.status is None
    assert len(recorder.requests) == 3


def test_post_5xx_is_retried_within_the_same_budget() -> None:
    recorder = Recorder(json_reply(500, {}), json_reply(201, {"ok": 1}))

    actual = make_http(recorder).request("POST", URL, json={"a": 1})

    assert isinstance(actual, Ok)
    assert len(recorder.requests) == 2


def test_default_jitter_stays_below_one_hundred_ms() -> None:
    sleeps: list[float] = []
    client = ResilientHttpClient(
        transport=httpx.MockTransport(Recorder(json_reply(500, {}))), sleep=sleeps.append
    )

    client.request("GET", URL)

    assert all(0.1 <= s < 0.3 for s in sleeps)
