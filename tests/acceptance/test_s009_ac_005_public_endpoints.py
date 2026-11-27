"""Acceptance tests for spec 009 AC-005-01 .. AC-005-04 and AC-009-12 .. AC-009-15.

The proxy and TLS layers need a real VPS; what is checkable here is the smoke script and the
app behind it, served by a local uvicorn (the same ASGI app the image runs).
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
from pathlib import Path

import pytest
import websockets

from tests.support.deploy import ROOT
from tests.support.serving import START_TIMEOUT_FOR_IDLE_TEST, real_app, stub_server

SMOKE = ROOT / "scripts/smoke-deploy.sh"
MEDIA = "/v1/voice/media-stream"
IDLE_SECONDS = 120


def smoke(base_url: str, http_base: str | None = None) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, **({"SMOKE_HTTP_BASE": http_base} if http_base else {})}
    return subprocess.run(
        ["bash", str(SMOKE), base_url],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
        env=env,
    )


def healthy_stub(path_status: dict[str, int]):  # type: ignore[no-untyped-def]
    def route(method: str, path: str, headers: dict[str, str]) -> int:
        return path_status.get(f"{method} {path}", 404)

    return route


def test_s009_ac_005_01_smoke_passes_against_the_running_app(tmp_path: Path) -> None:
    with real_app(tmp_path) as url:
        result = smoke(url)

    assert result.returncode == 0, result.stdout + result.stderr


def test_s009_ac_005_03_unsigned_webhooks_are_never_2xx(tmp_path: Path) -> None:
    import urllib.error
    import urllib.request

    with real_app(tmp_path) as url:
        for path in ("/v1/webhooks/twilio/voice", "/v1/webhooks/meta"):
            request = urllib.request.Request(url + path, data=b"x=1", method="POST")
            try:
                status = urllib.request.urlopen(request, timeout=10).status  # noqa: S310
            except urllib.error.HTTPError as error:
                status = error.code
            assert status in (401, 403, 503), path


def test_s009_ac_005_04_smoke_fails_on_bad_health() -> None:
    routes = {"GET /health": 503, "POST /v1/webhooks/twilio/voice": 403}
    with stub_server(healthy_stub(routes)) as url:
        result = smoke(url)

    assert result.returncode != 0
    assert "/health" in result.stdout + result.stderr


def test_s009_smoke_fails_when_unsigned_webhook_is_accepted() -> None:
    routes = {"GET /health": 200, "POST /v1/webhooks/twilio/voice": 200, f"GET {MEDIA}": 101}
    with stub_server(healthy_stub(routes)) as url:
        result = smoke(url)

    assert result.returncode != 0
    assert "webhook" in (result.stdout + result.stderr).lower()


def test_s009_ac_009_15_smoke_covers_websocket_upgrade() -> None:
    routes = {"GET /health": 200, "POST /v1/webhooks/twilio/voice": 403, f"GET {MEDIA}": 502}
    with stub_server(healthy_stub(routes)) as url:
        result = smoke(url)

    assert result.returncode != 0
    assert "websocket" in (result.stdout + result.stderr).lower()


def test_s009_smoke_without_an_argument_fails() -> None:
    result = subprocess.run(["bash", str(SMOKE)], capture_output=True, text=True, check=False)

    assert result.returncode != 0


async def open_media(url: str) -> websockets.ClientConnection:
    return await websockets.connect(url.replace("http", "ws") + MEDIA)


def test_s009_ac_009_12_websocket_upgrade_reaches_the_app(tmp_path: Path) -> None:
    async def scenario(url: str) -> bool:
        async with await open_media(url) as socket:
            return socket.protocol.state.name == "OPEN"

    with real_app(tmp_path) as url:
        assert asyncio.run(scenario(url)) is True


def test_s009_ac_009_14_unauthenticated_upgrade_is_rejected_by_the_app(tmp_path: Path) -> None:
    async def scenario(url: str) -> int:
        async with await open_media(url) as socket:
            await socket.send(json.dumps({"event": "start", "start": {"customParameters": {}}}))
            with pytest.raises(websockets.ConnectionClosed):
                await socket.recv()
            assert socket.close_code is not None
            return socket.close_code

    with real_app(tmp_path) as url:
        assert asyncio.run(scenario(url)) == 1008


@pytest.mark.slow
def test_s009_ac_009_13_idle_media_stream_survives_120_seconds(tmp_path: Path) -> None:
    async def scenario(url: str) -> int:
        async with await open_media(url) as socket:
            await asyncio.sleep(IDLE_SECONDS)
            assert socket.protocol.state.name == "OPEN"
            await socket.send(json.dumps({"event": "start", "start": {"customParameters": {}}}))
            with pytest.raises(websockets.ConnectionClosed):
                await socket.recv()
            assert socket.close_code is not None
            return socket.close_code

    with real_app(tmp_path, start_timeout=START_TIMEOUT_FOR_IDLE_TEST) as url:
        assert asyncio.run(scenario(url)) == 1008


OK_ROUTES = {
    "GET /health": 200,
    "POST /v1/webhooks/twilio/voice": 403,
    f"GET {MEDIA}": 101,
}


def test_s009_ac_005_02_smoke_passes_when_http_redirects_to_https() -> None:
    with stub_server(healthy_stub(OK_ROUTES)) as url:
        with stub_server(healthy_stub({"GET /health": 308})) as plain:
            result = smoke(url, http_base=plain)

    assert result.returncode == 0, result.stdout + result.stderr


def test_s009_ac_005_02_smoke_fails_when_http_does_not_redirect() -> None:
    with stub_server(healthy_stub(OK_ROUTES)) as url:
        with stub_server(healthy_stub({"GET /health": 200})) as plain:
            result = smoke(url, http_base=plain)

    assert result.returncode != 0
    assert "redirect" in result.stdout + result.stderr
