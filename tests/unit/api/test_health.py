"""Unit tests for the operational endpoints."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.container import build_container
from app.main import create_app
from tests.support.builders import make_tenant
from tests.support.rig import running_app


@contextmanager
def client_without_lifespan(settings: Settings) -> Iterator[TestClient]:
    """Drive the app without its lifespan, so a broken dependency can be simulated."""
    container = build_container(settings, {"default": make_tenant(tenant_id="default")})
    client = TestClient(create_app(settings=settings, container=container))
    try:
        yield client
    finally:
        client.close()


@pytest.mark.integration
def test_root_is_a_ping(tmp_path: Path) -> None:
    with running_app(tmp_path) as rig:
        response = rig.client.get("/")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.integration
def test_health_reports_degraded_when_the_database_is_unreachable(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'missing-dir' / 'app.db'}",
    )

    with client_without_lifespan(settings) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "degraded"
    assert response.json()["dependencies"]["database"] == "error"


@pytest.mark.integration
def test_health_checks_the_database(tmp_path: Path) -> None:
    with running_app(tmp_path) as rig:
        response = rig.client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["dependencies"]["database"] == "ok"
