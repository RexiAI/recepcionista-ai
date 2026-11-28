"""Spec 008 harness behaviour that needs no credential: env gating, run ids, readiness, probe."""

from __future__ import annotations

import logging
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import httpx
import pytest

from tests.e2e import harness
from tests.e2e.harness import (
    calcom_access_probe,
    cancel_quietly,
    launch,
    new_run_id,
    require_live_voice_env,
    require_missed_call_env,
    wait_ready,
)
from tests.e2e.support import require_env

STT, LLM = "RECEPTIONIST_STT_API_KEY", "RECEPTIONIST_LLM_API_KEY"


def test_s008_ac_008_01_missing_credential_skips_naming_the_variable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(STT, raising=False)
    monkeypatch.delenv("E2E_REQUIRED", raising=False)
    monkeypatch.setenv(LLM, "sentinel-value-123")
    with pytest.raises(pytest.skip.Exception) as skipped:
        require_env(STT, LLM)
    assert skipped.value.msg == f"missing env var(s): {STT}"
    assert "sentinel-value-123" not in skipped.value.msg


def test_s008_ac_008_02_e2e_required_turns_skip_into_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(STT, raising=False)
    monkeypatch.setenv("E2E_REQUIRED", "1")
    with pytest.raises(pytest.fail.Exception) as failed:
        require_env(STT)
    assert failed.value.msg == f"missing env var(s): {STT}"


def test_s008_ac_008_04_run_id_shape_and_uniqueness() -> None:
    first, second = new_run_id(), new_run_id()
    assert re.fullmatch(r"e2e-[0-9a-f]{12}", first) and re.fullmatch(r"e2e-[0-9a-f]{12}", second)
    assert first != second


def test_s008_ac_008_05_readiness_is_polled_not_slept() -> None:
    answers = iter([503, 503, 200])
    pauses: list[float] = []
    now = iter(range(100))

    def get(url: str) -> Any:
        return httpx.Response(next(answers))

    wait_ready("http://x/health", 30, get=get, clock=lambda: float(next(now)), pause=pauses.append)
    assert pauses == [harness.POLL_INTERVAL, harness.POLL_INTERVAL]
    sleeps = re.findall(r"time\.sleep\(([\d.]+)\)", Path(harness.__file__).read_text("utf-8"))
    assert all(float(s) <= 0.25 for s in sleeps)
    assert harness.POLL_INTERVAL == 0.25


def test_s008_ac_008_06_not_ready_raises_with_url_and_stops_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    started: list[subprocess.Popen[bytes]] = []
    real_popen = subprocess.Popen

    def spy(*args: Any, **kwargs: Any) -> subprocess.Popen[bytes]:
        proc = real_popen(*args, **kwargs)
        started.append(proc)
        return proc

    monkeypatch.setattr(subprocess, "Popen", spy)
    url = "http://127.0.0.1:9/health"
    sleeper = [sys.executable, "-c", "import time; time.sleep(60)"]
    with pytest.raises(TimeoutError, match=re.escape(url)):
        with launch(sleeper, {}, url, tmp_path / "s.log", deadline_s=0.6):
            pytest.fail("must not become ready")
    assert started and started[0].poll() is not None


def probe_with(status: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("RECEPTIONIST_CALENDAR_API_KEY", "k")
    monkeypatch.setenv("E2E_CALCOM_EVENT_TYPE_ID", "1")
    monkeypatch.delenv("E2E_REQUIRED", raising=False)
    report = tmp_path / "reports" / "access.txt"
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(status, json={})))
    try:
        calcom_access_probe(report, client)
    except pytest.skip.Exception as skipped:
        assert skipped.msg == f"Cal.com API not available on this plan (HTTP {status})"
    return report


def test_s008_ac_008_10_denied_plan_skips_and_records(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    report = probe_with(403, tmp_path, monkeypatch)
    lines = report.read_text("utf-8").splitlines()
    assert len(lines) == 1 and lines[0].endswith("calcom-api-access denied HTTP 403")


def test_s008_ac_008_11_allowed_plan_records_access(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    report = probe_with(200, tmp_path, monkeypatch)
    lines = report.read_text("utf-8").splitlines()
    assert len(lines) == 1 and lines[0].endswith("calcom-api-access allowed")


def test_s008_ac_008_15_cancel_failure_warns_and_does_not_raise(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def failing(booking_id: str) -> None:
        raise RuntimeError("provider down")

    with caplog.at_level(logging.WARNING):
        cancel_quietly(failing, "uid-42")
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1 and "uid-42" in warnings[0].getMessage()


def test_s008_ac_008_21_missed_call_flow_skips_naming_messaging_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("RECEPTIONIST_MESSAGING_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("E2E_REQUIRED", raising=False)
    with pytest.raises(pytest.skip.Exception) as skipped:
        require_missed_call_env()
    assert skipped.value.msg is not None
    assert "RECEPTIONIST_MESSAGING_ACCESS_TOKEN" in skipped.value.msg


def test_s008_ac_008_30_live_call_skips_naming_public_base_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("E2E_PUBLIC_BASE_URL", raising=False)
    monkeypatch.delenv("E2E_REQUIRED", raising=False)
    with pytest.raises(pytest.skip.Exception) as skipped:
        require_live_voice_env()
    assert skipped.value.msg is not None
    assert "E2E_PUBLIC_BASE_URL" in skipped.value.msg
