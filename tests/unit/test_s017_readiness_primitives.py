"""Spec 017 unit tests: readiness boundaries the acceptance scenarios do not reach."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from tests.e2e import harness
from tests.support import readiness

URL = "http://127.0.0.1:9/health"


def test_s017_log_tail_missing_file_is_empty(tmp_path: Path) -> None:
    assert readiness.log_tail(tmp_path / "absent.log") == ""


def test_s017_log_tail_keeps_only_the_last_bytes(tmp_path: Path) -> None:
    log_path = tmp_path / "server.log"
    content = "a" * 3000 + "tail-marker"
    log_path.write_text(content, encoding="utf-8")

    actual = readiness.log_tail(log_path)

    assert actual == content[-readiness.LOG_TAIL_BYTES :]
    assert actual.endswith("tail-marker")


def test_s017_log_tail_replaces_invalid_utf8(tmp_path: Path) -> None:
    log_path = tmp_path / "server.log"
    log_path.write_bytes(b"\xff\xfe ok")

    actual = readiness.log_tail(log_path)

    assert actual.endswith(" ok")
    assert "\ufffd" in actual


def test_s017_deadline_empty_env_returns_the_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(readiness.DEADLINE_ENV, "")

    assert readiness.deadline_seconds() == readiness.DEFAULT_DEADLINE
    assert readiness.deadline_seconds(7.0) == 7.0


def test_s017_deadline_rejects_a_negative_value(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(readiness.DEADLINE_ENV, "-2")

    with pytest.raises(ValueError) as invalid:
        readiness.deadline_seconds()

    assert readiness.DEADLINE_ENV in str(invalid.value)
    assert "-2" in str(invalid.value)


def test_s017_wait_treats_a_connect_error_as_not_ready() -> None:
    attempts = iter(["error", "ok"])
    pauses: list[float] = []
    ticks = iter(range(100))

    def probe(url: str) -> httpx.Response:
        if next(attempts) == "error":
            raise httpx.ConnectError("refused", request=httpx.Request("GET", url))
        return httpx.Response(200)

    readiness.wait_http_ready(
        URL, 30, get=probe, clock=lambda: float(next(ticks)), pause=pauses.append
    )

    assert pauses == [readiness.POLL_INTERVAL]


def test_s017_wait_resolves_a_missing_deadline_from_the_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(readiness.DEADLINE_ENV, "2")
    ticks = iter(range(100))

    def probe(url: str) -> httpx.Response:
        return httpx.Response(503)

    with pytest.raises(TimeoutError) as expired:
        readiness.wait_http_ready(
            URL, get=probe, clock=lambda: float(next(ticks)), pause=lambda _: None
        )

    assert "2" in str(expired.value)


def test_s017_harness_reexports_readiness_without_a_copy() -> None:
    assert harness.wait_ready is readiness.wait_http_ready
    assert harness.POLL_INTERVAL == readiness.POLL_INTERVAL
