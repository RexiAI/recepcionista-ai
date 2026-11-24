"""Retell AI end-of-call adapter — the concrete voice vendor for the demo.

Accepted payload subset (Retell reports milliseconds, cents, and BCP-47 tags)::

    {
      "event": "call_ended",
      "call": {
        "call_id": "call-abc-123",
        "duration_ms": 125000,
        "languages": ["en-US", "es-US"],
        "outcome": "booked",
        "end_timestamp": 1763992800000,
        "call_cost": {"combined_cost": 34}
      }
    }

``call_cost`` is optional: a vendor that does not report cost yields a null cost
(human-gate resolution 6). A payload missing a required field yields a typed
``VoiceParseError``, never a defaulted event.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field

from app.adapters.voice.normalize import (
    RawEndOfCall,
    build_event,
    parse_payload,
)
from app.domain.ports import EndOfCallResult
from app.domain.result import Err


class _RetellCost(BaseModel):
    combined_cost: int | None = None


class _RetellCall(BaseModel):
    call_id: str = Field(min_length=1)
    duration_ms: int = Field(ge=0)
    languages: list[str] = Field(min_length=1)
    outcome: str = Field(min_length=1)
    end_timestamp: int
    call_cost: _RetellCost | None = None


class _RetellPayload(BaseModel):
    call: _RetellCall


def _to_raw(call: _RetellCall) -> RawEndOfCall:
    cost = call.call_cost.combined_cost if call.call_cost is not None else None
    return RawEndOfCall(
        call_id=call.call_id,
        duration_seconds=call.duration_ms // 1000,
        detected_languages=list(call.languages),
        outcome=call.outcome,
        ended_at=datetime.fromtimestamp(call.end_timestamp / 1000, tz=timezone.utc),
        cost_minor_units=cost,
    )


class RetellVoicePlatform:
    """Normalizes Retell's end-of-call webhook into an ``EndOfCallEvent``."""

    vendor: str = "retell"

    def normalize_end_of_call(self, payload: Mapping[str, Any]) -> EndOfCallResult:
        parsed = parse_payload(_RetellPayload, payload)
        if isinstance(parsed, Err):
            return parsed
        return build_event(_to_raw(parsed.value.call))
