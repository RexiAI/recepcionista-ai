"""Unit tests for the operational endpoints."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.support.rig import running_app


@pytest.mark.integration
def test_root_is_a_ping(tmp_path: Path) -> None:
    with running_app(tmp_path) as rig:
        response = rig.client.get("/")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.integration
def test_health_checks_the_database(tmp_path: Path) -> None:
    with running_app(tmp_path) as rig:
        response = rig.client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["dependencies"]["database"] == "ok"
