"""Acceptance tests for spec 004 AC-001-01 .. AC-001-04 — provider access record."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RECORD = ROOT / "docs" / "research" / "calendar-provider-access.md"
SECRET_SHAPES = (
    re.compile(r"cal_live_[A-Za-z0-9]{8,}"),
    re.compile(r"\bcal_[A-Za-z0-9]{16,}"),
    re.compile(r"Bearer [A-Za-z0-9._-]{20,}"),
    re.compile(r"eyJ[A-Za-z0-9_-]{20,}"),
)


def section(name: str) -> str:
    text = RECORD.read_text(encoding="utf-8")
    parts = re.split(r"^## ", text, flags=re.MULTILINE)
    matches = [p for p in parts if p.startswith(name)]
    assert len(matches) == 1, f"expected one '## {name}' section"
    return matches[0]


@pytest.mark.parametrize("provider", ["Cal.com", "Calendly"])
def test_ac_001_01_record_has_a_verdict_per_provider(provider: str) -> None:
    body = section(provider)

    assert len(re.findall(r"^Verdict: (AVAILABLE|BLOCKED)$", body, flags=re.MULTILINE)) == 1
    checked = re.search(r"^Checked: (\d{4}-\d{2}-\d{2})$", body, flags=re.MULTILINE)
    assert checked is not None
    date.fromisoformat(checked.group(1))
    assert re.search(r"https://\S+", body)


@pytest.mark.parametrize("provider", ["Cal.com", "Calendly"])
def test_ac_001_02_slot_unavailable_shape_is_recorded(provider: str) -> None:
    body = section(provider)

    match = re.search(r"Slot no longer available: HTTP (\d{3})[^`]*`\{", body)
    assert match is not None


def test_ac_001_03_calendly_free_limit_documented() -> None:
    body = section("Calendly")

    assert "one event type" in body
    assert "multi-staff tenants need a paid plan" in body


def test_ac_001_04_no_secrets_committed() -> None:
    here = Path(__file__).resolve().parent
    files = [RECORD, ROOT / "tests" / "support" / "calendar_stubs.py", *here.glob("*s004*.py")]

    for path in files:
        text = path.read_text(encoding="utf-8")
        for shape in SECRET_SHAPES:
            assert shape.search(text) is None, f"{path.name} matches {shape.pattern}"
