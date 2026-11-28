"""Spec 011 Task 8: e2e suite hygiene (AC-011-35, AC-011-39)."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
E2E = ROOT / "tests/e2e"
VENDOR_NAMES = re.compile(r"DEEPGRAM_|DEEPSEEK_|GOOGLE_|TWILIO_|GROQ_")


def test_s011_ac_011_35_missing_credentials_skip_with_reason() -> None:
    env = {k: v for k, v in os.environ.items() if not k.startswith("RECEPTIONIST_")}
    run = subprocess.run(  # noqa: S603 - fixed argv, no shell
        [sys.executable, "-m", "pytest", str(E2E), "-m", "e2e", "-rs", "-p", "no:cacheprovider"],
        capture_output=True,
        text=True,
        env=env,
        cwd=ROOT,
        check=False,
    )
    assert run.returncode == 0, run.stdout + run.stderr
    skipped = [line for line in run.stdout.splitlines() if line.startswith("SKIPPED")]
    named = re.compile(r"missing env var\(s\): [A-Z][A-Z0-9_]*")
    assert skipped and all(named.search(line) for line in skipped)
    assert any("RECEPTIONIST_STT_API_KEY" in line for line in skipped)


def test_s011_ac_011_39_e2e_tests_use_only_role_based_env_names() -> None:
    hits = [
        f"{path.relative_to(ROOT)}: {match}"
        for path in E2E.rglob("*.py")
        for match in VENDOR_NAMES.findall(path.read_text(encoding="utf-8"))
    ]
    assert hits == []
