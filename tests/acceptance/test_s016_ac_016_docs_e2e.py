"""Acceptance tests for spec 016 AC-016-38 .. AC-016-40 — docs and e2e coverage."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RECORD = ROOT / "docs" / "research" / "calendar-provider-access.md"
README = ROOT / "README.md"
E2E = ROOT / "tests" / "e2e" / "test_s016_cancel_booking.py"
CALCOM_CANCEL_URL = "https://cal.com/docs/api-reference/v2/bookings/cancel-a-booking"
CALENDLY_CANCEL_URL = (
    "https://developer.calendly.com/api-docs/calendly-api/"
    "scheduled-events/create-scheduled-event-cancellation"
)
API_KEY_VARS = (
    "RECEPTIONIST_CALENDAR_API_KEY",
    "RECEPTIONIST_CALENDAR_API_KEY_SECONDARY",
)


def test_s016_ac_016_38_provider_record_cites_both_cancel_endpoints() -> None:
    section = RECORD.read_text("utf-8").split("\n## Cancellation", 1)[1]

    assert CALCOM_CANCEL_URL in section
    assert CALENDLY_CANCEL_URL in section
    calcom, calendly = section.split("### Calendly", 1)
    for body, path, body_key, success in (
        (calcom, "/v2/bookings/", "cancellationReason", "200"),
        (calendly, "/scheduled_events/", "reason", "201"),
    ):
        assert "POST" in body
        assert path in body
        assert body_key in body
        assert success in body


def test_s016_ac_016_39_readme_states_the_unconfirmed_booking_rule() -> None:
    section = README.read_text("utf-8").split("## Calendar providers", 1)[1].split("\n## ", 1)[0]

    assert "cancelled" in section
    assert "abandoned" in section
    assert "confirmation was never spoken" in section
    assert "no new environment variable" in section
    assert "no new YAML key" in section


def test_s016_ac_016_40_e2e_tests_skip_naming_the_missing_variables() -> None:
    env = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("RECEPTIONIST_", "E2E_"))
    }

    done = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            str(E2E.relative_to(ROOT)),
            "-m",
            "e2e",
            "-rs",
            "-o",
            "addopts=",
            "-p",
            "no:cacheprovider",
        ],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    skipped = [line for line in done.stdout.splitlines() if line.startswith("SKIPPED")]
    assert done.returncode == 0, done.stdout + done.stderr
    assert skipped
    assert all("missing env var(s):" in line for line in skipped)
    assert any(API_KEY_VARS[0] in line for line in skipped)
    assert any(API_KEY_VARS[1] in line for line in skipped)
