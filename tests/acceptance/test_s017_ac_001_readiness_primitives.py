"""Spec 017 AC-017-01 .. AC-017-06: shared readiness and port-ownership primitives."""

from __future__ import annotations

import socket
from pathlib import Path

import httpx
import pytest

from tests.support import readiness

URL = "http://127.0.0.1:9/health"


def test_s017_ac_017_01_listening_socket_binds_a_kernel_assigned_port() -> None:
    with readiness.listening_socket() as sock:
        address = sock.getsockname()
        assert sock.family == socket.AF_INET
        assert sock.type == socket.SOCK_STREAM
        assert address[0] == "127.0.0.1"
        assert address[1] > 0
        assert sock.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN) == 1

    assert sock.fileno() == -1
    with socket.socket() as probe:
        probe.bind(address)


def test_s017_ac_017_02_url_for_names_the_bound_port() -> None:
    with readiness.listening_socket() as sock:
        expected = f"http://127.0.0.1:{sock.getsockname()[1]}"

        actual = readiness.url_for(sock)

    assert actual == expected


def test_s017_ac_017_03_readiness_returns_on_the_first_200_and_pauses_at_most_025() -> None:
    answers = iter([503, 503, 200])
    pauses: list[float] = []
    ticks = iter(range(100))

    def probe(url: str) -> httpx.Response:
        return httpx.Response(next(answers))

    readiness.wait_http_ready(
        URL, 30, get=probe, clock=lambda: float(next(ticks)), pause=pauses.append
    )

    assert pauses == [0.25, 0.25]
    assert readiness.POLL_INTERVAL == 0.25


def test_s017_ac_017_04_deadline_expiry_names_the_url_and_deadline() -> None:
    ticks = iter(range(100))

    def probe(url: str) -> httpx.Response:
        return httpx.Response(503)

    with pytest.raises(TimeoutError) as expired:
        readiness.wait_http_ready(
            URL, 3, get=probe, clock=lambda: float(next(ticks)), pause=lambda _: None
        )

    assert URL in str(expired.value)
    assert "3" in str(expired.value)


def test_s017_ac_017_05_dead_process_fails_fast_with_the_log_tail(tmp_path: Path) -> None:
    log_path = tmp_path / "server.log"
    log_path.write_text("uvicorn: address already in use", encoding="utf-8")
    pauses: list[float] = []

    def probe(url: str) -> httpx.Response:
        raise AssertionError("a dead process must never be probed")

    with pytest.raises(readiness.ServerStartupError) as died:
        readiness.wait_http_ready(
            URL,
            30,
            get=probe,
            clock=lambda: 0.0,
            pause=pauses.append,
            alive=lambda: False,
            log_path=log_path,
        )

    assert "address already in use" in str(died.value)
    assert pauses == []


def test_s017_ac_017_06_deadline_is_configurable_and_validated(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(readiness.DEADLINE_ENV, raising=False)
    assert readiness.deadline_seconds() == 120.0

    monkeypatch.setenv(readiness.DEADLINE_ENV, "5")
    assert readiness.deadline_seconds() == 5.0

    for bad in ("abc", "0"):
        monkeypatch.setenv(readiness.DEADLINE_ENV, bad)
        with pytest.raises(ValueError) as invalid:
            readiness.deadline_seconds()
        assert readiness.DEADLINE_ENV in str(invalid.value)
