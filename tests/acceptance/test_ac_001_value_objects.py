"""Acceptance tests for AC-001-01, AC-001-02, AC-001-03 — domain value objects."""

from __future__ import annotations

import pytest

from app.domain.enums import Language, Urgency
from app.domain.errors import DomainValidationError
from tests.support.builders import make_details


def test_ac_001_01_constructs_valid_caller_details() -> None:
    """AC-001-01: constructs valid caller details."""
    details = make_details()

    assert details.name == "Pat Rivera"
    assert details.callback_phone == "+13055550100"
    assert details.service_address == "1200 Biscayne Blvd, Miami FL"
    assert details.problem_description == "the kitchen faucet is dripping"
    assert details.urgency is Urgency.SOON
    assert details.preferred_language is Language.EN
    assert details.preferred_time_window == ""


def test_ac_001_02_rejects_empty_required_field() -> None:
    """AC-001-02: rejects empty required field."""
    with pytest.raises(DomainValidationError) as excinfo:
        make_details(callback_phone="")

    assert excinfo.value.field == "callback_phone"


def test_ac_001_03_rejects_unknown_enum_value() -> None:
    """AC-001-03: rejects unknown enum value."""
    with pytest.raises(DomainValidationError) as language_error:
        Language.parse("FR")

    assert language_error.value.field == "language"

    with pytest.raises(DomainValidationError) as urgency_error:
        Urgency.parse("SOMETIME")

    assert urgency_error.value.field == "urgency"
