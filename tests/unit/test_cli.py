"""Unit tests for the CLI surface."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.cli import main


def test_missing_command_is_a_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 2
    assert "usage" in capsys.readouterr().err.lower()


def test_unknown_command_is_a_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["teleport"]) == 2
    assert "usage" in capsys.readouterr().err.lower()


def test_report_on_an_empty_database_prints_zeros(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("RECEPTIONIST_DATABASE_URL", f"sqlite:///{tmp_path / 'cli.db'}")

    assert main(["report"]) == 0

    payload = json.loads(capsys.readouterr().out)
    assert payload["calls"] == 0
    assert payload["totalMinutes"] == 0.0
    assert payload["bookingSuccessRate"] == 0.0
