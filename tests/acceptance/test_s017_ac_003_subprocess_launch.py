"""Spec 017 AC-017-11 .. AC-017-14: subprocess launch on an inherited socket."""

from __future__ import annotations

import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import httpx
import pytest

from tests.e2e.harness import base_tenant, launch, server_env, uvicorn_command, write_tenant
from tests.support import readiness
from tests.support.readiness import listening_socket, url_for


def test_s017_ac_017_11_uvicorn_command_runs_same_interpreter_with_socket_fd() -> None:
    with listening_socket() as sock:
        cmd = uvicorn_command(sock)

        assert cmd[0] == sys.executable
        assert cmd[1:4] == ["-m", "uvicorn", "app.main:app"]
        assert cmd[cmd.index("--fd") + 1] == str(sock.fileno())
        assert "uv" not in cmd
        assert "--port" not in cmd


def test_s017_ac_017_12_launch_serves_through_inherited_socket_and_stops_child(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    started: list[subprocess.Popen[bytes]] = []
    real_popen = subprocess.Popen

    def spy(*args: Any, **kwargs: Any) -> subprocess.Popen[bytes]:
        proc = real_popen(*args, **kwargs)
        started.append(proc)
        return proc

    monkeypatch.setattr(subprocess, "Popen", spy)
    write_tenant(tmp_path / "tenants", base_tenant("probe"))

    with listening_socket() as sock:
        health_url = url_for(sock) + "/health"
        with launch(
            uvicorn_command(sock),
            server_env(tmp_path, {}),
            health_url,
            tmp_path / "server.log",
            pass_fds=(sock.fileno(),),
        ):
            assert httpx.get(health_url, timeout=10).status_code == 200

    assert started
    assert started[0].poll() is not None


def test_s017_ac_017_13_child_death_before_ready_is_reported_immediately(
    tmp_path: Path,
) -> None:
    with socket.socket() as unused:
        unused.bind(("127.0.0.1", 0))
        port = unused.getsockname()[1]
    command = [sys.executable, "-c", "print('boom', flush=True); raise SystemExit(1)"]
    started = time.monotonic()

    with pytest.raises(readiness.ServerStartupError) as died:
        with launch(
            command,
            {},
            f"http://127.0.0.1:{port}/health",
            tmp_path / "dead.log",
            deadline_s=30,
        ):
            pytest.fail("must not become ready")

    elapsed = time.monotonic() - started
    assert elapsed < 3
    assert "boom" in str(died.value)
    assert "code 1" in str(died.value)


def test_s017_ac_017_14_launch_without_explicit_deadline_uses_ready_deadline_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(readiness.DEADLINE_ENV, "1")
    command = [sys.executable, "-c", "import time; time.sleep(30)"]
    started = time.monotonic()

    with pytest.raises(TimeoutError) as expired:
        with launch(command, {}, "http://127.0.0.1:9/health", tmp_path / "idle.log"):
            pytest.fail("must not become ready")

    elapsed = time.monotonic() - started
    assert elapsed < 5
    assert "http://127.0.0.1:9/health" in str(expired.value)
