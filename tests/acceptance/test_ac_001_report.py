"""Acceptance tests for AC-001-33 to AC-001-36 — cost report (HTTP + CLI)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.cli import main
from app.domain.call_log import CallLogEntry
from app.domain.enums import CallOutcome
from app.services.report import build_cost_report
from tests.support.builders import make_entry
from tests.support.db import seed_calls
from tests.support.rig import running_app


def three_calls() -> list[CallLogEntry]:
    return [
        make_entry(
            call_id="call-1",
            duration_seconds=120,
            cost_minor_units=60,
            backend_outcome=CallOutcome.BOOKED,
        ),
        make_entry(
            call_id="call-2",
            duration_seconds=180,
            cost_minor_units=120,
            outcome=CallOutcome.NOT_BOOKED,
            backend_outcome=CallOutcome.NOT_BOOKED,
        ),
        make_entry(
            call_id="call-3",
            duration_seconds=60,
            cost_minor_units=30,
            backend_outcome=CallOutcome.BOOKED,
        ),
    ]


def test_ac_001_33_report_counts_calls_and_total_minutes() -> None:
    """AC-001-33: report counts calls and total minutes."""
    report = build_cost_report(three_calls())

    assert report.calls == 3
    assert report.total_minutes == 6.0


def test_ac_001_34_report_totals_cost_and_average_cost_per_minute() -> None:
    """AC-001-34: report totals cost and average cost per minute."""
    report = build_cost_report(three_calls())

    assert report.total_cost_minor_units == 210
    assert report.average_cost_per_minute_minor_units == 210 / 6.0


def test_ac_001_35_report_computes_booking_success_rate() -> None:
    """AC-001-35: report computes booking success rate."""
    calls = [
        make_entry(call_id="call-1", backend_outcome=CallOutcome.BOOKED),
        make_entry(call_id="call-2", backend_outcome=CallOutcome.BOOKED),
        make_entry(call_id="call-3", backend_outcome=CallOutcome.NOT_BOOKED),
        make_entry(call_id="call-4", backend_outcome=CallOutcome.NOT_BOOKED),
    ]

    report = build_cost_report(calls)

    assert report.booking_success_rate == 2 / 4


@pytest.mark.integration
def test_ac_001_36_report_is_exposed_over_http_and_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """AC-001-36: report is exposed over http and cli."""
    db_url = f"sqlite:///{tmp_path / 'report.db'}"
    monkeypatch.setenv("RECEPTIONIST_DATABASE_URL", db_url)
    monkeypatch.setenv("RECEPTIONIST_OWNER_PHONE", "+13055550199")
    seed_calls(db_url, three_calls())

    with running_app(tmp_path, database_url=db_url) as rig:
        http_payload = _check_http(rig.client)
    cli_payload = _check_cli(capsys)

    assert cli_payload == http_payload


def _check_http(client: TestClient) -> dict[str, Any]:
    response = client.get("/v1/reports/cost")
    assert response.status_code == 200
    payload: dict[str, Any] = response.json()
    assert payload["calls"] == 3
    assert payload["totalMinutes"] == 6.0
    assert payload["totalCostMinorUnits"] == 210
    assert payload["averageCostPerMinuteMinorUnits"] == 210 / 6.0
    assert payload["bookingSuccessRate"] == 2 / 3
    return payload


def _check_cli(capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    exit_code = main(["report"])
    assert exit_code == 0
    cli_payload: dict[str, Any] = json.loads(capsys.readouterr().out)
    return cli_payload
