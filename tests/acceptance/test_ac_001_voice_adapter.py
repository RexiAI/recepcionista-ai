"""Acceptance tests for AC-001-09, AC-001-10 — voice platform adapters."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from app.adapters.voice.retell import RetellVoicePlatform
from app.adapters.voice.vapi import VapiVoicePlatform
from app.domain.enums import CallOutcome, Language
from app.domain.ports import VoicePlatform
from app.domain.result import Err, Ok
from tests.support.payloads import (
    COST_MINOR_UNITS,
    DURATION_SECONDS,
    VENDOR_CALL_ID,
    retell_end_of_call,
    vapi_end_of_call,
)


def test_ac_001_09_vendor_payloads_normalize_to_one_event() -> None:
    """AC-001-09: vendor payloads normalize to one event."""
    retell = RetellVoicePlatform().normalize_end_of_call(retell_end_of_call())
    vapi = VapiVoicePlatform().normalize_end_of_call(vapi_end_of_call())

    assert isinstance(retell, Ok)
    assert isinstance(vapi, Ok)

    assert retell.value.call_id == VENDOR_CALL_ID
    assert retell.value.duration_seconds == DURATION_SECONDS
    assert retell.value.cost_minor_units == COST_MINOR_UNITS
    assert retell.value.detected_languages == (Language.EN, Language.ES)
    assert retell.value.outcome is CallOutcome.BOOKED

    assert vapi.value == retell.value


@pytest.mark.parametrize(
    ("adapter", "payload"),
    [
        (RetellVoicePlatform(), retell_end_of_call(call_id=None)),
        (VapiVoicePlatform(), vapi_end_of_call(id=None)),
    ],
    ids=["retell", "vapi"],
)
def test_ac_001_10_malformed_payload_yields_a_typed_parse_error(
    adapter: VoicePlatform, payload: Mapping[str, Any]
) -> None:
    """AC-001-10: malformed payload yields a typed parse error."""
    """AC-001-10: malformed payload yields a typed parse error."""
    result = adapter.normalize_end_of_call(payload)

    assert isinstance(result, Err), (
        f"{adapter.vendor} silently accepted a payload without a call id"
    )
    assert result.error.field in {"call_id", "id"}
