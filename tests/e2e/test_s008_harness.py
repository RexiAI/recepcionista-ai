"""Spec 008 Task 1 on the live fixtures: run ids differ per test (needs no credential)."""

from __future__ import annotations

import re

import pytest

pytestmark = pytest.mark.e2e
SEEN: list[str] = []


@pytest.mark.parametrize("attempt", [1, 2])
def test_s008_ac_008_04_run_id_unique_per_test(run_id: str, attempt: int) -> None:
    assert re.fullmatch(r"e2e-[0-9a-f]{12}", run_id)
    assert run_id not in SEEN
    SEEN.append(run_id)
