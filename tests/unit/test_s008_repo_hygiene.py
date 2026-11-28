"""Spec 008 Task 2: no real phone number or secret in tracked files."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
VAR = "E2E_RECIPIENT_PHONE"
PLACEHOLDER_PREFIXES = ("+1305555", "+3491000")
PHONE = re.compile(r"\+\d{8,15}")
TEXT_SUFFIXES = {".py", ".md", ".yml", ".yaml", ".txt", ".sh"}
SCANNED = ("tests/e2e", "docs/wiki", ".github/workflows/ci-e2e.yml")


def foreign_numbers(text: str) -> list[str]:
    return [m for m in PHONE.findall(text) if not m.startswith(PLACEHOLDER_PREFIXES)]


def recipient_digits() -> str:
    value = os.environ.get(VAR)
    if not value:
        pytest.skip(f"missing env var(s): {VAR}")
    return value.lstrip("+")


def tracked_files() -> list[Path]:
    listed = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True
    ).stdout
    return [ROOT / name for name in listed.decode().split("\0") if name]


def scanned_files() -> list[Path]:
    found: list[Path] = []
    for entry in SCANNED:
        base = ROOT / entry
        paths = [base] if base.is_file() else sorted(base.rglob("*"))
        found += [p for p in paths if p.is_file() and p.suffix in TEXT_SUFFIXES]
    return found


def test_s008_ac_008_07_recipient_phone_absent_from_tracked_files() -> None:
    digits = recipient_digits().encode()
    offenders = [
        str(p.relative_to(ROOT))
        for p in tracked_files()
        if p.is_file() and digits in p.read_bytes()
    ]
    assert offenders == []


def test_s008_ac_008_08_guard_skips_without_the_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(VAR, raising=False)
    with pytest.raises(pytest.skip.Exception) as skipped:
        recipient_digits()
    assert skipped.value.msg is not None
    assert VAR in skipped.value.msg


def test_s008_ac_008_09_only_placeholder_phone_literals() -> None:
    files = scanned_files()
    assert files
    bad = [
        (str(p.relative_to(ROOT)), m)
        for p in files
        for m in foreign_numbers(p.read_text("utf-8", errors="ignore"))
    ]
    assert bad == []
