"""Unit tests for the operational endpoints."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.adapters.calendar.in_memory import InMemoryCalendarGateway
from app.adapters.sms.in_memory import InMemorySmsGateway
from app.adapters.voice.retell import RetellVoicePlatform
from app.core.config import Settings
from app.core.container import Container
from app.main import create_app
from app.repositories.call_sessions import InMemoryCallSessionStore
from tests.support.rig import TZ, running_app


@contextmanager
def client_without_lifespan(settings: Settings) -> Iterator[TestClient]:
    """Drive the app without its lifespan, so a broken dependency can be simulated."""
    container = Container(
        voices={"retell": RetellVoicePlatform()},
        calendar=InMemoryCalendarGateway(slot_length=timedelta(hours=1), timezone=TZ),
        sms=InMemorySmsGateway(),
        sessions=InMemoryCallSessionStore(),
        clock=lambda: datetime.now(tz=timezone.utc),
    )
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
        owner_phone="+13055550199",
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
