"""Acceptance tests for spec 004 AC-005-01 .. AC-005-07 — resilient HTTP client."""

from __future__ import annotations

import logging

import httpx
import pytest

from app.adapters.calendar.http_client import ResilientHttpClient
from app.domain.result import Err, Ok
from tests.support.calendar_stubs import Recorder, json_reply

URL = "https://api.example.test/v1/thing"


def client(
    recorder: Recorder, sleeps: list[float], *, jitter: float | None = None
) -> ResilientHttpClient:
    return ResilientHttpClient(
        transport=httpx.MockTransport(recorder),
        sleep=sleeps.append,
        jitter=(lambda: jitter) if jitter is not None else None,
    )


def test_ac_005_01_5xx_retried_then_succeeds() -> None:
    recorder = Recorder(json_reply(503, {}), json_reply(200, {"ok": True}))
    sleeps: list[float] = []

    actual = client(recorder, sleeps).request("GET", URL)

    assert isinstance(actual, Ok)
    assert actual.value.status_code == 200
    assert len(recorder.requests) == 2
    assert 0.1 <= sleeps[0] < 0.2


def test_ac_005_02_max_three_attempts() -> None:
    recorder = Recorder(json_reply(500, {"e": 1}))
    sleeps: list[float] = []

    actual = client(recorder, sleeps).request("GET", URL)

    assert isinstance(actual, Err)
    assert len(recorder.requests) == 3
    assert 0.1 <= sleeps[0] < 0.2
    assert 0.2 <= sleeps[1] < 0.3


def test_ac_005_03_4xx_not_retried() -> None:
    recorder = Recorder(json_reply(400, {}))

    actual = client(recorder, []).request("POST", URL, json={"a": 1})

    assert isinstance(actual, Ok)
    assert actual.value.status_code == 400
    assert len(recorder.requests) == 1


def test_ac_005_04_429_honors_retry_after() -> None:
    recorder = Recorder(json_reply(429, {}, {"Retry-After": "2"}), json_reply(200, {}))
    sleeps: list[float] = []

    client(recorder, sleeps).request("GET", URL)

    assert sleeps == [2.0]


def test_ac_005_05_retry_after_capped() -> None:
    recorder = Recorder(json_reply(429, {}, {"Retry-After": "60"}), json_reply(200, {}))
    sleeps: list[float] = []

    client(recorder, sleeps).request("GET", URL)

    assert sleeps == [10.0]


def test_ac_005_06_timeout_retried() -> None:
    recorder = Recorder(httpx.ReadTimeout("slow"), json_reply(200, {}))

    actual = client(recorder, []).request("GET", URL)

    assert isinstance(actual, Ok)
    assert all(r.extensions["timeout"]["read"] == 5.0 for r in recorder.requests)
    assert all(r.extensions["timeout"]["connect"] == 5.0 for r in recorder.requests)


def test_ac_005_07_authorization_never_logged(caplog: pytest.LogCaptureFixture) -> None:
    recorder = Recorder(json_reply(500, {}))
    caplog.set_level(logging.DEBUG)

    client(recorder, []).request("GET", URL, headers={"Authorization": "Bearer secret-token"})

    assert "secret-token" not in caplog.text
