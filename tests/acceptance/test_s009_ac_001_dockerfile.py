"""Acceptance tests for spec 009 AC-001-01 .. AC-001-06 and AC-009-01 .. AC-009-03."""

from __future__ import annotations

import json
import re
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.support import docker as dk
from tests.support.deploy import ROOT, read_text

PYTHON_VERSION = (ROOT / ".python-version").read_text(encoding="utf-8").strip()
needs_docker = pytest.mark.skipif(not dk.docker_available(), reason="no reachable docker daemon")


@pytest.fixture(scope="module")
def image() -> Iterator[str]:
    build = dk.build_image(ROOT, PYTHON_VERSION)
    assert build.returncode == 0, build.stderr[-2000:]
    tag: str = build.tag  # type: ignore[attr-defined]
    yield tag
    dk.run(["docker", "rmi", "-f", tag], check=False)


def tenants_mount(tmp_path: Path) -> Path:
    """A tenants dir the app can boot from: example.yml plus the committed default tenant."""
    directory = tmp_path / "tenants"
    directory.mkdir()
    for name in ("example.yml", "default.yml"):
        shutil.copy(ROOT / "config" / "tenants" / name, directory / name)
    directory.chmod(0o755)
    return directory


def dockerfile_lines() -> list[str]:
    return read_text("Dockerfile").splitlines()


@needs_docker
def test_s009_ac_001_01_image_builds_and_is_healthy(image: str, tmp_path: Path) -> None:
    mount = f"{tenants_mount(tmp_path)}:/data/tenants:ro"

    with dk.running(image, ["-p", "127.0.0.1::8000", "-v", mount]) as name:
        status = dk.wait_for_health(name, "healthy", timeout=120)
        url = dk.published_url(name)

        assert status == "healthy"
        assert dk.http_status(f"{url}/health") == 200


@needs_docker
def test_s009_ac_001_02_runs_as_non_root(image: str) -> None:
    uid = dk.run(["docker", "run", "--rm", "--entrypoint", "id", image, "-u"]).stdout.strip()

    assert uid != "0"


def test_s009_ac_001_03_multi_stage_dockerfile() -> None:
    froms = [line for line in dockerfile_lines() if line.startswith("FROM ")]

    assert len(froms) >= 2


@needs_docker
def test_s009_ac_001_03_final_image_has_no_uv_cache_or_uv(image: str) -> None:
    script = "find / -xdev -type d -path '*cache*' -name uv 2>/dev/null; command -v uv || true"
    out = dk.run(["docker", "run", "--rm", "--entrypoint", "sh", image, "-c", script]).stdout

    assert out.strip() == ""


@needs_docker
def test_s009_ac_001_04_no_tenant_files_or_env_files_baked_in(tmp_path: Path) -> None:
    context = tmp_path / "ctx"
    shutil.copytree(ROOT, context, ignore=dk.BUILD_IGNORE)
    (context / "config/tenants/acme.yml").write_text("tenant_id: acme\n", encoding="utf-8")
    (context / "tenants").mkdir()
    (context / "tenants/acme.yml").write_text("tenant_id: acme\n", encoding="utf-8")
    (context / ".env").write_text("RECEPTIONIST_WEBHOOK_SECRET=leak\n", encoding="utf-8")
    build = dk.build_image(context, PYTHON_VERSION)
    tag: str = build.tag  # type: ignore[attr-defined]
    assert build.returncode == 0, build.stderr[-2000:]
    try:
        script = (
            "find /app /data /srv /opt \\( -name 'acme.yml' -o -name '.env' -o -name '.env.*' \\) "
            "2>/dev/null; find /app /data -name '*.yml' ! -name example.yml 2>/dev/null"
        )
        out = dk.run(["docker", "run", "--rm", "--entrypoint", "sh", tag, "-c", script]).stdout

        assert out.strip() == ""
    finally:
        dk.run(["docker", "rmi", "-f", tag], check=False)


def test_s009_dockerignore_excludes_private_and_local_files() -> None:
    patterns = set(read_text(".dockerignore").split())

    expected = {".git", ".env*", "config/*.local.env", "specs/", "tests/", "*.db", ".venv"}
    assert expected <= patterns
    assert "config/tenants/*.yml" in patterns
    assert "!config/tenants/example.yml" in patterns


@needs_docker
def test_s009_ac_001_05_data_path_defaults(image: str) -> None:
    env = json.loads(dk.run(["docker", "inspect", "-f", "{{json .Config.Env}}", image]).stdout)

    assert "RECEPTIONIST_TENANTS_DIR=/data/tenants" in env
    assert "RECEPTIONIST_DATABASE_URL=sqlite:////data/db/app.db" in env


def test_s009_dockerfile_env_lines_carry_no_secrets() -> None:
    env_lines = [line for line in dockerfile_lines() if line.startswith("ENV ")]
    joined = " ".join(env_lines)

    assert not re.search(r"(SECRET|TOKEN|PASSWORD|API_KEY|CREDENTIALS)", joined)


def test_s009_dockerfile_exposes_8000_and_has_a_healthcheck_on_health() -> None:
    text = read_text("Dockerfile")

    assert "EXPOSE 8000" in text
    assert re.search(r"HEALTHCHECK .*\n?.*localhost:8000/health", text)
    assert "--frozen" in text
    assert re.search(r"^USER \S+", text, re.MULTILINE)


@needs_docker
def test_s009_ac_001_06_healthcheck_fails_when_app_unhealthy(image: str) -> None:
    env = ["-e", "RECEPTIONIST_TENANTS_DIR=/does/not/exist"]

    with dk.running(image, env) as name:
        status = dk.wait_for_health(name, "healthy", timeout=25)

        assert status != "healthy"


@needs_docker
def test_s009_ac_009_01_python_version_from_build_arg(image: str) -> None:
    out = dk.run(["docker", "run", "--rm", "--entrypoint", "python", image, "--version"]).stdout

    assert out.startswith(f"Python {PYTHON_VERSION}")


def test_s009_ac_009_02_no_literal_python_version_in_dockerfile() -> None:
    lines = dockerfile_lines()
    base = [line for line in lines if line.startswith("FROM ") and "python" in line]
    literal = [line for line in lines if re.search(r"\b3\.1\d\b", line)]

    assert base and all("${PYTHON_VERSION}" in line for line in base)
    assert all(line.startswith("ARG ") for line in literal)


@needs_docker
def test_s009_ac_009_03_python_below_floor_is_refused() -> None:
    build = dk.build_image(ROOT, "3.10")

    assert build.returncode != 0
    assert "3.11" in build.stdout + build.stderr
