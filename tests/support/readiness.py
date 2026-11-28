"""Shared port ownership and readiness polling for in-process and subprocess servers."""

from __future__ import annotations

import os
import socket
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import httpx

LOCALHOST = "127.0.0.1"
POLL_INTERVAL = 0.25
DEFAULT_DEADLINE = 120.0
DEADLINE_ENV = "TEST_READY_DEADLINE"
LOG_TAIL_BYTES = 2000
PROBE_TIMEOUT = 1.0

Probe = Callable[[str], Any]
Clock = Callable[[], float]
Pause = Callable[[float], None]
Alive = Callable[[], bool]


class ServerStartupError(RuntimeError):
    """The server process or thread died before it became ready."""


@contextmanager
def listening_socket() -> Iterator[socket.socket]:
    """A listening ``AF_INET`` socket on a kernel-assigned port, closed on exit."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((LOCALHOST, 0))
        sock.listen()
        yield sock
    finally:
        sock.close()


def url_for(sock: socket.socket) -> str:
    """The base URL of a socket obtained from :func:`listening_socket`."""
    return f"http://{LOCALHOST}:{sock.getsockname()[1]}"


def deadline_seconds(default: float = DEFAULT_DEADLINE) -> float:
    """``TEST_READY_DEADLINE`` resolved per call; absent or empty keeps ``default``."""
    raw = os.environ.get(DEADLINE_ENV, "")
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        raise ValueError(_bad_deadline(raw)) from None
    if value <= 0:
        raise ValueError(_bad_deadline(raw))
    return value


def _bad_deadline(raw: str) -> str:
    return f"{DEADLINE_ENV} must be a positive number, got {raw!r}"


def log_tail(path: Path) -> str:
    """At most the last :data:`LOG_TAIL_BYTES` bytes of ``path``; empty when unreadable."""
    try:
        with Path(path).open("rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            handle.seek(max(size - LOG_TAIL_BYTES, 0))
            return handle.read().decode("utf-8", errors="replace")
    except OSError:
        return ""


def _default_get(url: str) -> Any:
    return httpx.get(url, timeout=PROBE_TIMEOUT)


def _answers_ok(probe: Probe, url: str) -> bool:
    try:
        return bool(probe(url).status_code == 200)
    except httpx.HTTPError:
        return False


def _startup_message(url: str, log_path: Path | None) -> str:
    message = f"server died before {url} answered 200"
    tail = log_tail(log_path).strip() if log_path is not None else ""
    return f"{message}: {tail}" if tail else message


def wait_http_ready(
    url: str,
    deadline_s: float | None = None,
    *,
    get: Probe | None = None,
    clock: Clock = time.monotonic,
    pause: Pause = time.sleep,
    alive: Alive | None = None,
    log_path: Path | None = None,
) -> None:
    """Poll ``url`` until it answers 200; a dead ``alive`` fails fast with the log tail."""
    seconds = deadline_seconds() if deadline_s is None else deadline_s
    end = clock() + seconds
    probe = _default_get if get is None else get
    while clock() < end:
        if alive is not None and not alive():
            raise ServerStartupError(_startup_message(url, log_path))
        if _answers_ok(probe, url):
            return
        pause(POLL_INTERVAL)
    raise TimeoutError(f"{url} did not answer 200 within {seconds}s")
