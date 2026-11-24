"""Acceptance tests for AC-002-30 to AC-002-34 — success rate from backend outcome."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.cli import main
from app.domain.enums import CallOutcome
from app.services.report import build_cost_report
from tests.support.builders import make_entry
from tests.support.db import seed_calls
from tests.support.rig import running_app

BOOKED = CallOutcome.BOOKED
NOT_BOOKED = CallOutcome.NOT_BOOKED


def test_ac_002_30_vendor_booked_with_backend_not_booked_is_not_a_success() -> None:
    """AC-002-30: vendor "booked" with backend NOT_BOOKED is not a success."""
    entries = [
        make_entry(call_id=f"c{n}", outcome=BOOKED, backend_outcome=NOT_BOOKED) for n in (1, 2)
    ]

    report = build_cost_report(entries)

    assert report.booking_success_rate == 0.0
    assert report.calls_without_outcome == 0


def test_ac_002_31_rate_uses_backend_outcome() -> None:
    """AC-002-31: rate uses backend outcome."""
    entries = [
        make_entry(call_id="c1", outcome=NOT_BOOKED, backend_outcome=BOOKED),
        make_entry(call_id="c2", backend_outcome=NOT_BOOKED),
    ]

    assert build_cost_report(entries).booking_success_rate == 0.5


def test_ac_002_32_calls_without_backend_outcome_excluded_from_denominator() -> None:
    """AC-002-32: calls without backend outcome are excluded from the denominator."""
    entries = [
        make_entry(call_id="c1", backend_outcome=BOOKED),
        make_entry(call_id="c2"),
        make_entry(call_id="c3"),
    ]

    report = build_cost_report(entries)

    assert report.booking_success_rate == 1.0
    assert report.calls_without_outcome == 2
    assert report.calls == 3


def test_ac_002_33_no_backend_outcomes_yields_zero_rate() -> None:
    """AC-002-33: no backend outcomes at all yields a zero rate."""
    report = build_cost_report([make_entry(call_id="c1"), make_entry(call_id="c2")])

    assert report.booking_success_rate == 0.0
    assert report.calls_without_outcome == 2


@pytest.mark.integration
def test_ac_002_34_http_and_cli_show_identical_numbers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """AC-002-34: HTTP and CLI show identical numbers."""
    db_url = f"sqlite:///{tmp_path / 'report.db'}"
    monkeypatch.setenv("RECEPTIONIST_DATABASE_URL", db_url)
    monkeypatch.setenv("RECEPTIONIST_OWNER_PHONE", "+13055550199")
    seed_calls(
        db_url,
        [
            make_entry(call_id="c1", backend_outcome=BOOKED),
            make_entry(call_id="c2", backend_outcome=NOT_BOOKED),
            make_entry(call_id="c3"),
        ],
    )

    with running_app(tmp_path, database_url=db_url) as rig:
        http_payload = rig.client.get("/v1/reports/cost").json()
    assert main(["report"]) == 0
    cli_payload = json.loads(capsys.readouterr().out)

    assert cli_payload == http_payload
    assert http_payload["callsWithoutOutcome"] == 1
    assert http_payload["bookingSuccessRate"] == 0.5
