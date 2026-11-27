"""Docker helpers for the spec 009 image tests (skipped when no daemon is reachable)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.request
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

BUILD_IGNORE = shutil.ignore_patterns(
    ".git", ".venv", ".standards", "__pycache__", ".mypy_cache", ".ruff_cache", ".pytest_cache"
)


def _docker_env() -> dict[str, str]:
    """Public images need no login: bypass a configured credential helper that is not installed."""
    config = Path(os.environ.get("DOCKER_CONFIG", Path.home() / ".docker")) / "config.json"
    try:
        store = json.loads(config.read_text(encoding="utf-8")).get("credsStore")
    except (OSError, ValueError):
        return dict(os.environ)
    if not store or shutil.which(f"docker-credential-{store}"):
        return dict(os.environ)
    empty = Path(tempfile.gettempdir()) / "s009-docker-config"
    empty.mkdir(exist_ok=True)
    (empty / "config.json").write_text("{}", encoding="utf-8")
    return {**os.environ, "DOCKER_CONFIG": str(empty)}


def docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    probe = subprocess.run(["docker", "info"], capture_output=True, check=False)
    return probe.returncode == 0


def run(args: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, check=check, env=_docker_env())


def build_image(context: Path, python_version: str) -> subprocess.CompletedProcess[str]:
    tag = f"s009-test:{uuid.uuid4().hex[:12]}"
    command = ["docker", "build", "-t", tag, "--build-arg", f"PYTHON_VERSION={python_version}"]
    result = run([*command, str(context)], check=False)
    result.tag = tag  # type: ignore[attr-defined]
    return result


def health_status(container: str) -> str:
    out = run(["docker", "inspect", "-f", "{{.State.Health.Status}}", container]).stdout
    return out.strip()


def wait_for_health(container: str, want: str, timeout: float) -> str:
    deadline = time.monotonic() + timeout
    status = health_status(container)
    while status != want and time.monotonic() < deadline:
        time.sleep(2)
        status = health_status(container)
    return status


@contextmanager
def running(image: str, args: list[str]) -> Iterator[str]:
    name = f"s009-{uuid.uuid4().hex[:10]}"
    run(["docker", "run", "-d", "--name", name, *args, image])
    try:
        yield name
    finally:
        run(["docker", "rm", "-f", name], check=False)


def published_url(container: str) -> str:
    mapping = run(["docker", "port", container, "8000/tcp"]).stdout.splitlines()[0]
    return f"http://127.0.0.1:{mapping.rsplit(':', 1)[1]}"


def http_status(url: str) -> int:
    with urllib.request.urlopen(url, timeout=10) as response:  # noqa: S310 - local test URL
        return int(response.status)
