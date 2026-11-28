"""Acceptance tests for spec 016 AC-016-08 .. AC-016-13 — Cal.com cancellation."""

from __future__ import annotations

import logging

import pytest

from app.adapters.calendar.calcom import CANCELLATION_REASON, CalcomCalendarGateway
from app.domain.errors import CalendarErrorKind
from app.domain.result import Err, Ok
from tests.support.calendar_stubs import API_KEY, Recorder, json_reply, make_http, provider_tenant

TENANT = "acme"


def gateway(recorder: Recorder) -> CalcomCalendarGateway:
    return CalcomCalendarGateway(provider_tenant("calcom"), API_KEY, make_http(recorder))


def test_s016_ac_016_08_calcom_cancel_uses_the_documented_request() -> None:
    recorder = Recorder(json_reply(200, {}))

    actual = gateway(recorder).cancel("bk_1")

    request = recorder.requests[0]
    assert request.method == "POST"
    assert str(request.url) == "https://api.cal.com/v2/bookings/bk_1/cancel"
    assert request.headers["Authorization"] == f"Bearer {API_KEY}"
    assert request.headers["cal-api-version"] == "2026-02-25"
    assert recorder.body() == {"cancellationReason": CANCELLATION_REASON}
    assert actual == Ok(None)


def test_s016_ac_016_09_booking_reference_stays_one_path_segment() -> None:
    recorder = Recorder(json_reply(200, {}))

    gateway(recorder).cancel("a/../b?x=1")

    request = recorder.requests[0]
    raw_path = request.url.raw_path.decode()
    assert "a%2F..%2Fb%3Fx%3D1" in raw_path
    assert raw_path.endswith("/cancel")
    assert request.url.query == b""


def test_s016_ac_016_10_missing_booking_is_unknown_and_not_retried() -> None:
    recorder = Recorder(json_reply(404, {}))

    actual = gateway(recorder).cancel("bk_missing")

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.UNKNOWN_BOOKING
    assert len(recorder.requests) == 1


def test_s016_ac_016_11_rejected_cancel_is_failed_and_not_retried() -> None:
    recorder = Recorder(json_reply(400, {}))

    actual = gateway(recorder).cancel("bk_1")

    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.CANCEL_FAILED
    assert len(recorder.requests) == 1


def test_s016_ac_016_12_upstream_failure_is_retried_then_failed() -> None:
    recorder = Recorder(json_reply(500, {}))

    actual = gateway(recorder).cancel("bk_1")

    assert len(recorder.requests) == 3
    assert isinstance(actual, Err)
    assert actual.error.kind is CalendarErrorKind.CANCEL_FAILED


def test_s016_ac_016_13_failed_cancel_logs_no_customer_data(
    caplog: pytest.LogCaptureFixture,
) -> None:
    body = {"error": "Marta +34600111222 marta@example.com"}
    recorder = Recorder(json_reply(500, body))
    caplog.set_level(logging.DEBUG)

    gateway(recorder).cancel("bk_1")

    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert any(TENANT in message and "500" in message for message in warnings)
    for forbidden in ("Marta", "+34600111222", "marta@example.com", str(body)):
        assert forbidden not in caplog.text
