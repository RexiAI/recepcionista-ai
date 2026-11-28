"""Spec 017 AC-017-07 .. AC-017-10: ``real_app`` starts on an owned socket."""

from __future__ import annotations

import asyncio
import inspect
import socket
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import pytest
from fastapi import FastAPI

import app.main
from tests.support import readiness, serving


def test_s017_ac_017_07_app_serves_on_its_owned_port(tmp_path: Path) -> None:
    with serving.real_app(tmp_path) as url:
        assert url.startswith("http://127.0.0.1:")
        port = urlsplit(url).port
        assert port is not None and port > 0

        response = httpx.get(url + "/health", timeout=10)

    assert response.status_code == 200


def test_s017_ac_017_08_slow_startup_times_out_without_attribute_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    @asynccontextmanager
    async def slow_lifespan(application: FastAPI) -> AsyncIterator[None]:
        await asyncio.sleep(0.5)
        yield

    monkeypatch.setattr(app.main, "_lifespan", slow_lifespan)
    monkeypatch.setattr(readiness, "PROBE_TIMEOUT", 0.05)
    started = time.monotonic()

    with pytest.raises(TimeoutError) as expired:
        with serving.real_app(tmp_path, ready_deadline=0.1):
            pytest.fail("must not become ready")

    elapsed = time.monotonic() - started
    assert elapsed < 5
    assert "http://127.0.0.1:" in str(expired.value)
    assert not isinstance(expired.value, AttributeError)
    assert "server.servers" not in inspect.getsource(serving.real_app)


def test_s017_ac_017_09_concurrent_instances_use_distinct_ports(tmp_path: Path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()

    with serving.real_app(first) as first_url, serving.real_app(second) as second_url:
        assert first_url != second_url
        assert urlsplit(first_url).port != urlsplit(second_url).port
        assert httpx.get(first_url + "/health", timeout=10).status_code == 200
        assert httpx.get(second_url + "/health", timeout=10).status_code == 200


def test_s017_ac_017_10_teardown_stops_the_server_and_releases_the_port(tmp_path: Path) -> None:
    with serving.real_app(tmp_path) as url:
        host, port = urlsplit(url).hostname, urlsplit(url).port
        assert httpx.get(url + "/health", timeout=10).status_code == 200
    assert host is not None and port is not None

    with pytest.raises(OSError):
        socket.create_connection((host, port), timeout=1)
