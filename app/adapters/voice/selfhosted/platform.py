"""The self-hosted platform's end-of-call payload, normalized like every other voice vendor's."""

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


class SelfHostedVoicePlatform:
    """Normalizes the self-hosted agent's end-of-call report into an ``EndOfCallEvent``."""

    vendor: str = "selfhosted"

    def normalize_end_of_call(self, payload: Mapping[str, Any]) -> EndOfCallResult:
        parsed = parse_payload(_Payload, payload)
        if isinstance(parsed, Err):
            return parsed
        return build_event(RawEndOfCall(**parsed.value.model_dump(), cost_minor_units=None))
