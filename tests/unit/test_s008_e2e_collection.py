"""Spec 008: E2E tests are excluded by default and collected under ``-m e2e``."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
S008 = re.compile(r"^def (test_s008_\w+)", re.MULTILINE)


def collect(*args: str) -> str:
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return done.stdout


@pytest.fixture(scope="module")
def e2e_ids() -> str:
    return collect("-o", "addopts=--strict-markers", "-m", "e2e", "-q", "tests/e2e")


def test_s008_ac_008_03_e2e_excluded_from_default_run(e2e_ids: str) -> None:
    default = collect("-q")
    assert "tests/e2e/" not in default
    wanted = {
        name
        for path in (ROOT / "tests/e2e").glob("test_s008_*.py")
        for name in S008.findall(path.read_text("utf-8"))
    }
    collected = {name for name in re.findall(r"::(test_s008_\w+)", e2e_ids)}
    assert wanted and wanted <= collected


def test_s008_ac_008_32_spec_011_smoke_tests_collected_with_e2e(e2e_ids: str) -> None:
    for number in ("32", "33", "34"):
        assert f"test_s011_ac_011_{number}" in e2e_ids
    assert "test_s008_" in e2e_ids
