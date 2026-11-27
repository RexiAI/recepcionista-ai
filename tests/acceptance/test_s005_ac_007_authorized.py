"""Spec 005 AC-007 — authorized changes to merged tests, fixtures and committed YAML."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from app.core.tenant_config import TenantConfig
from tests.support.whatsapp import wa_data

ROOT = Path(__file__).resolve().parents[2]
STRFTIME_IN_FORMAT = re.compile(r"display_format.*%|DISPLAY_FORMAT = \".*%")


def test_s005_ac_007_01_committed_tenant_files_use_005_semantics() -> None:
    for name in ("default.yml", "example.yml"):
        text = (ROOT / "config/tenants" / name).read_text(encoding="utf-8")
        config = TenantConfig.model_validate(yaml.safe_load(text))
        assert config.slots.display_format == "preset:es"
        assert not re.search(r"^\s*display_format:.*%", text, re.MULTILINE)


def test_s005_ac_007_02_max_options_15_rejected() -> None:
    slots = {
        "max_options": 15,
        "slot_length_minutes": 60,
        "booking_horizon_days": 7,
        "display_format": "preset:es",
    }

    with pytest.raises(ValidationError) as raised:
        TenantConfig.model_validate(wa_data(slots=slots))

    assert ("slots", "max_options") in [e["loc"] for e in raised.value.errors()]


def test_s005_ac_007_03_no_strftime_display_formats_remain() -> None:
    this_file = Path(__file__).resolve()
    files = [*ROOT.joinpath("tests").rglob("*.py"), *ROOT.joinpath("config").rglob("*.yml")]

    hits = [
        f"{path}:{number}"
        for path in files
        if path.resolve() != this_file
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if STRFTIME_IN_FORMAT.search(line)
    ]

    assert hits == []


def test_s005_ac_007_04_property_strategies_within_bounds() -> None:
    for name in ("test_whatsapp_properties.py", "test_tenant_properties.py"):
        text = (ROOT / "tests/property" / name).read_text(encoding="utf-8")
        strategies = re.findall(r"max_options=st\.integers\(([^)]*)\)", text)
        assert strategies
        assert all(max(int(n) for n in re.findall(r"\d+", s)) <= 10 for s in strategies)
