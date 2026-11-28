"""Spec 008 Task 8: the scheduled E2E workflow, checked statically."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/ci-e2e.yml"
CONTRACT = (
    "RECEPTIONIST_TELEPHONY_ACCOUNT_SID RECEPTIONIST_TELEPHONY_AUTH_TOKEN RECEPTIONIST_STT_API_KEY "
    "RECEPTIONIST_TTS_CREDENTIALS RECEPTIONIST_LLM_API_KEY RECEPTIONIST_MESSAGING_APP_SECRET "
    "RECEPTIONIST_MESSAGING_ACCESS_TOKEN RECEPTIONIST_CALENDAR_API_KEY "
    "RECEPTIONIST_CALENDAR_API_KEY_SECONDARY E2E_RECIPIENT_PHONE E2E_MESSAGING_PHONE_NUMBER_ID "
    "E2E_MESSAGING_FOLLOWUP_TEMPLATE E2E_CALCOM_EVENT_TYPE_ID E2E_CALENDLY_EVENT_TYPE_URI "
    "E2E_TELEPHONY_FROM_NUMBER E2E_VOICE_NUMBER E2E_PUBLIC_BASE_URL"
).split()


def load() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load(WORKFLOW.read_text("utf-8"))
    return data


def steps() -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = load()["jobs"]["e2e"]["steps"]
    return steps


def test_s008_ac_008_33_triggers_are_schedule_and_manual_only() -> None:
    data = load()
    triggers: Any = data.get("on", data.get(True))  # type: ignore[call-overload]
    assert set(triggers) == {"schedule", "workflow_dispatch"}
    assert data["permissions"] == {"contents": "read"}


def test_s008_ac_008_34_actions_pinned_to_shas() -> None:
    lines = [ln for ln in WORKFLOW.read_text("utf-8").splitlines() if "uses:" in ln]
    assert lines
    for line in lines:
        assert re.search(r"@[0-9a-f]{40} # v\d", line), line
    checkout = next(s for s in steps() if "checkout" in s.get("uses", ""))
    assert checkout["with"]["submodules"] is True


def test_s008_ac_008_35_secrets_reach_the_job_only_via_env() -> None:
    env = load()["jobs"]["e2e"]["env"]
    for name in CONTRACT:
        assert env[name] == "${{ secrets." + name + " }}"
    assert env["E2E_REQUIRED"] == "${{ vars.E2E_REQUIRED }}"
    assert not [s for s in steps() if "secrets." in s.get("run", "")]


def test_s008_ac_008_36_no_secrets_is_a_clean_skip() -> None:
    gate = next(s for s in steps() if s.get("id") == "gate")
    assert "$GITHUB_STEP_SUMMARY" in gate["run"]
    guarded = [s for s in steps() if "pytest" in s.get("run", "")]
    assert guarded and all("has_secrets == 'true'" in s["if"] for s in guarded)


def test_s008_ac_008_37_command_and_artifacts() -> None:
    runs = [s["run"] for s in steps() if "run" in s]
    assert "uv run pytest -m e2e tests/e2e --junitxml=reports/e2e-junit.xml" in runs
    uploads = [s for s in steps() if "upload-artifact" in s.get("uses", "")]
    assert any(s["if"] == "failure()" and s["with"]["path"] == "reports/" for s in uploads)
    assert any(
        "reports/e2e-provider-access.txt" in s["with"]["path"] and "always()" in s["if"]
        for s in uploads
    )
