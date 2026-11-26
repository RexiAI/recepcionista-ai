"""Acceptance test AC-001-10 (migrated to the in_memory payload) — typed parse error."""

from __future__ import annotations

from app.adapters.voice.in_memory import InMemoryVoicePlatform
from app.domain.result import Err
from tests.support.payloads import end_of_call


def test_ac_001_10_malformed_payload_yields_a_typed_parse_error() -> None:
    """AC-001-10: malformed payload yields a typed parse error."""
    result = InMemoryVoicePlatform().normalize_end_of_call(end_of_call(call_id=None))

    assert isinstance(result, Err), "in_memory silently accepted a payload without a call id"
    assert result.error.field == "call_id"
