"""Unit tests for spec 010 Task 3 — payload normalization and example config."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from app.adapters.voice.selfhosted.platform import SelfHostedVoicePlatform
from app.core.tenant_config import TenantConfig
from app.domain.enums import CallOutcome, Language
from app.domain.result import Err, Ok
from tests.support.payloads import end_of_call

EXAMPLE = Path(__file__).resolve().parents[3] / "config/tenants/example.yml"


def test_s010_payload_fields_land_on_the_event() -> None:
    result = SelfHostedVoicePlatform().normalize_end_of_call(
        end_of_call(detected_languages=["es-ES"], outcome="not_booked")
    )

    assert isinstance(result, Ok)
    assert result.value.detected_languages == (Language.ES,)
    assert result.value.outcome is CallOutcome.NOT_BOOKED
    assert result.value.cost_minor_units is None


@pytest.mark.parametrize(
    "field",
    ["call_id", "called_number", "duration_seconds", "detected_languages", "outcome", "ended_at"],
)
def test_s010_each_missing_field_is_named(field: str) -> None:
    payload: dict[str, Any] = end_of_call(**{field: None})

    result = SelfHostedVoicePlatform().normalize_end_of_call(payload)

    assert isinstance(result, Err) and result.error.field == field


def test_s010_example_yaml_validates() -> None:
    TenantConfig.model_validate(yaml.safe_load(EXAMPLE.read_text(encoding="utf-8")))
