"""Vendor-neutral voice adapter: the payload shape this backend defines itself.

Accepted payload (top-level keys)::

    {
      "call_id": "call-abc-123",
      "called_number": "+15551230000",
      "duration_seconds": 125,
      "detected_languages": ["en-US", "es-US"],
      "outcome": "booked",
      "ended_at": "2026-11-24T14:00:00Z",
      "cost_minor_units": 34
    }

``cost_minor_units`` is optional. A missing or invalid field yields a typed
``VoiceParseError`` naming it, never a defaulted event.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.adapters.voice.normalize import RawEndOfCall, build_event, parse_payload
from app.domain.e164 import E164_PATTERN
from app.domain.ports import EndOfCallResult
from app.domain.result import Err


class _Payload(BaseModel):
    call_id: str = Field(min_length=1)
    called_number: str = Field(pattern=E164_PATTERN)
    duration_seconds: int = Field(ge=0)
    detected_languages: list[str] = Field(min_length=1)
    outcome: str = Field(min_length=1)
    ended_at: datetime
    cost_minor_units: int | None = None


class InMemoryVoicePlatform:
    """Normalizes the vendor-neutral end-of-call payload into an ``EndOfCallEvent``."""

    vendor: str = "in_memory"

    def normalize_end_of_call(self, payload: Mapping[str, Any]) -> EndOfCallResult:
        parsed = parse_payload(_Payload, payload)
        if isinstance(parsed, Err):
            return parsed
        return build_event(RawEndOfCall(**parsed.value.model_dump()))
