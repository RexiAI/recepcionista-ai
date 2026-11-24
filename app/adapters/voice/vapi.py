"""Vapi end-of-call adapter — a documented stub.

Vapi is **not** the vendor carrying live demo traffic (human-gate resolution 1:
Retell ships first). It implements the same ``VoicePlatform`` port and normalizes
payloads, so a Vapi call and the equivalent Retell call produce an equal
``EndOfCallEvent`` (AC-001-09) and switching vendors later is a wiring change.

Accepted payload subset (Vapi reports seconds, USD, camelCase, ISO timestamps)::

    {
      "message": {
        "type": "end-of-call-report",
        "call": {
          "id": "call-abc-123",
          "durationSeconds": 125,
          "languages": ["en-US", "es-US"],
          "outcome": "booked",
          "endedAt": "2026-11-24T14:00:00Z",
          "cost": 0.34
        }
      }
    }
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.adapters.voice.normalize import (
    RawEndOfCall,
    build_event,
    parse_payload,
    usd_to_minor_units,
)
from app.domain.ports import EndOfCallResult
from app.domain.result import Err


class _VapiCall(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(min_length=1)
    duration_seconds: int = Field(alias="durationSeconds", ge=0)
    languages: list[str] = Field(min_length=1)
    outcome: str = Field(min_length=1)
    ended_at: datetime = Field(alias="endedAt")
    cost: float | None = None


class _VapiMessage(BaseModel):
    call: _VapiCall


class _VapiPayload(BaseModel):
    message: _VapiMessage


def _to_raw(call: _VapiCall) -> RawEndOfCall:
    return RawEndOfCall(
        call_id=call.id,
        duration_seconds=call.duration_seconds,
        detected_languages=list(call.languages),
        outcome=call.outcome,
        ended_at=call.ended_at,
        cost_minor_units=usd_to_minor_units(call.cost),
    )


class VapiVoicePlatform:
    """Normalizes Vapi's end-of-call report into an ``EndOfCallEvent``."""

    vendor: str = "vapi"

    def normalize_end_of_call(self, payload: Mapping[str, Any]) -> EndOfCallResult:
        parsed = parse_payload(_VapiPayload, payload)
        if isinstance(parsed, Err):
            return parsed
        return build_event(_to_raw(parsed.value.message.call))
