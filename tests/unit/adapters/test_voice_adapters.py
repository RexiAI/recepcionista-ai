"""Unit tests for vendor adapter parsing boundaries."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any

import pytest

from app.adapters.voice.retell import RetellVoicePlatform
from app.adapters.voice.vapi import VapiVoicePlatform
from app.domain.enums import CallOutcome, Language
from app.domain.ports import VoicePlatform
from app.domain.result import Err, Ok
from tests.support.payloads import retell_end_of_call, vapi_end_of_call


def test_retell_reports_its_vendor_name() -> None:
    assert RetellVoicePlatform().vendor == "retell"


def test_vapi_reports_its_vendor_name() -> None:
    assert VapiVoicePlatform().vendor == "vapi"


@pytest.mark.parametrize(
    ("adapter", "payload"),
    [
        (RetellVoicePlatform(), retell_end_of_call(languages=["fr-FR"])),
        (VapiVoicePlatform(), vapi_end_of_call(languages=["fr-FR"])),
    ],
    ids=["retell", "vapi"],
)
def test_unsupported_language_is_a_parse_error(
    adapter: VoicePlatform, payload: Mapping[str, Any]
) -> None:
    result = adapter.normalize_end_of_call(payload)

    assert isinstance(result, Err)
    assert result.error.field == "detected_languages"


@pytest.mark.parametrize(
    ("adapter", "payload"),
    [
        (RetellVoicePlatform(), retell_end_of_call(outcome="maybe")),
        (VapiVoicePlatform(), vapi_end_of_call(outcome="maybe")),
    ],
    ids=["retell", "vapi"],
)
def test_unknown_outcome_is_a_parse_error(
    adapter: VoicePlatform, payload: Mapping[str, Any]
) -> None:
    result = adapter.normalize_end_of_call(payload)

    assert isinstance(result, Err)
    assert result.error.field == "outcome"


@pytest.mark.parametrize(
    ("adapter", "payload"),
    [
        (RetellVoicePlatform(), retell_end_of_call(languages=[])),
        (VapiVoicePlatform(), vapi_end_of_call(languages=[])),
    ],
    ids=["retell", "vapi"],
)
def test_missing_language_list_is_a_parse_error(
    adapter: VoicePlatform, payload: Mapping[str, Any]
) -> None:
    result = adapter.normalize_end_of_call(payload)

    assert isinstance(result, Err)
    assert result.error.field == "languages"


def test_retell_missing_cost_yields_a_null_cost() -> None:
    payload = retell_end_of_call()
    payload["call"].pop("call_cost")

    result = RetellVoicePlatform().normalize_end_of_call(payload)

    assert isinstance(result, Ok)
    assert result.value.cost_minor_units is None


def test_vapi_missing_cost_yields_a_null_cost() -> None:
    payload = vapi_end_of_call()
    payload["message"]["call"].pop("cost")

    result = VapiVoicePlatform().normalize_end_of_call(payload)

    assert isinstance(result, Ok)
    assert result.value.cost_minor_units is None


def test_vapi_usd_is_converted_to_minor_units_with_half_up_rounding() -> None:
    payload = vapi_end_of_call(cost=1.005)

    result = VapiVoicePlatform().normalize_end_of_call(payload)

    assert isinstance(result, Ok)
    assert result.value.cost_minor_units == 101


def test_retell_negative_duration_is_a_parse_error() -> None:
    result = RetellVoicePlatform().normalize_end_of_call(retell_end_of_call(duration_ms=-1000))

    assert isinstance(result, Err)


def test_not_booked_outcome_is_mapped() -> None:
    payload = retell_end_of_call(outcome="not_booked")

    result = RetellVoicePlatform().normalize_end_of_call(payload)

    assert isinstance(result, Ok)
    assert result.value.outcome is CallOutcome.NOT_BOOKED
    assert result.value.detected_languages == (Language.EN, Language.ES)


def test_vapi_naive_timestamp_is_read_as_utc() -> None:
    payload = vapi_end_of_call(endedAt="2026-11-24T14:00:00")

    result = VapiVoicePlatform().normalize_end_of_call(payload)

    assert isinstance(result, Ok)
    assert result.value.ended_at == datetime(2026, 11, 24, 14, 0, tzinfo=timezone.utc)
