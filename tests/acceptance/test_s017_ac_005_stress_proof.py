"""Spec 017 AC-017-17 .. AC-017-21: the stress-proof harness."""

from __future__ import annotations

import os
import re
import subprocess
import sys

import pytest

from tests.support.deploy import ROOT

SCRIPT = ROOT / "scripts/stress_tests.py"
CHEAP = "tests/unit/test_s008_e2e_harness.py::test_s008_ac_008_04_run_id_shape_and_uniqueness"
MISSING = "tests/unit/test_s008_e2e_harness.py::test_s017_does_not_exist"
TARGET_35 = (
    "tests/acceptance/test_s011_ac_008_e2e_hygiene.py"
    "::test_s011_ac_011_35_missing_credentials_skip_with_reason"
)
TARGET_14 = (
    "tests/acceptance/test_s009_ac_005_public_endpoints.py"
    "::test_s009_ac_009_14_unauthenticated_upgrade_is_rejected_by_the_app"
)


def run_script(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )


def test_s017_ac_017_17_list_targets_prints_the_two_named_node_ids() -> None:
    result = run_script("--list-targets")

    assert result.returncode == 0
    assert result.stdout.splitlines() == [TARGET_35, TARGET_14]


def test_s017_ac_017_18_passing_matrix_exits_zero_with_a_count() -> None:
    result = run_script("--runs", "2", "--workers", "2", "--load", "0", CHEAP)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "2/2" in result.stdout


def test_s017_ac_017_19_failing_run_exits_nonzero_and_names_the_target() -> None:
    result = run_script("--runs", "1", "--workers", "1", "--load", "0", MISSING)

    assert result.returncode != 0
    assert MISSING in result.stdout
    assert "not found" in result.stdout or "ERROR" in result.stdout


@pytest.mark.parametrize(
    ("option", "value"),
    [("--runs", "0"), ("--workers", "0"), ("--load", "-1")],
)
def test_s017_ac_017_20_invalid_dimensions_exit_two(option: str, value: str) -> None:
    result = run_script(option, value)

    assert result.returncode == 2
    assert option in result.stderr


def test_s017_ac_017_21_load_burners_are_stopped_on_exit() -> None:
    result = run_script("--runs", "1", "--workers", "1", "--load", "1", CHEAP)

    assert result.returncode == 0, result.stdout + result.stderr
    match = re.search(r"load pids: (\d+)", result.stdout)
    assert match is not None
    pid = int(match.group(1))
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)
