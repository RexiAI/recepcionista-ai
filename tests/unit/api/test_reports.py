"""Unit tests for the report endpoint without data."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.support.rig import running_app


@pytest.mark.integration
def test_empty_database_reports_zeros(tmp_path: Path) -> None:
    with running_app(tmp_path) as rig:
        response = rig.client.get("/v1/reports/cost")

    assert response.status_code == 200
    assert response.json() == {
        "calls": 0,
        "totalMinutes": 0.0,
        "totalCostMinorUnits": 0,
        "averageCostPerMinuteMinorUnits": 0.0,
        "callsWithoutCost": 0,
        "bookingSuccessRate": 0.0,
        "callsWithoutOutcome": 0,
    }
