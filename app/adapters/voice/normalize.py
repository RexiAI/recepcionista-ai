"""Shared normalization helpers for vendor adapters.

An adapter parses its payload shape with pydantic, then hands the primitives to
``build_event``, so every voice platform lands on one ``EndOfCallEvent``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from app.domain.enums import CallOutcome, Language
from app.domain.errors import VoiceParseError
from app.domain.events import EndOfCallEvent
from app.domain.ports import EndOfCallResult
from app.domain.result import Err, Ok
from app.domain.timestamps import ensure_utc

_LANGUAGE_BY_PREFIX: dict[str, Language] = {"en": Language.EN, "es": Language.ES}

_OUTCOME_CODES: dict[str, CallOutcome] = {
    "booked": CallOutcome.BOOKED,
    "not_booked": CallOutcome.NOT_BOOKED,
    "not booked": CallOutcome.NOT_BOOKED,
}


@dataclass(frozen=True)
class RawEndOfCall:
    """Vendor-agnostic primitives, before closed-set validation."""

    call_id: str
    duration_seconds: int
    detected_languages: list[str]
    outcome: str
    ended_at: datetime
    called_number: str
    cost_minor_units: int | None


def build_event(raw: RawEndOfCall) -> EndOfCallResult:
    """Validate the primitives into an ``EndOfCallEvent`` or a typed parse error."""
    languages = _to_languages(raw.detected_languages)
    if languages is None:
        return Err(VoiceParseError("detected_languages", "unsupported language tag"))
    outcome = _OUTCOME_CODES.get(_code(raw.outcome))
    if outcome is None:
        return Err(VoiceParseError("outcome", f"unknown outcome {raw.outcome!r}"))
    return Ok(
        EndOfCallEvent(
            call_id=raw.call_id,
            duration_seconds=raw.duration_seconds,
            detected_languages=languages,
            outcome=outcome,
            ended_at=ensure_utc(raw.ended_at),
            called_number=raw.called_number,
            cost_minor_units=raw.cost_minor_units,
        )
    )


def parse_error_from_validation(exc: ValidationError) -> VoiceParseError:
    """Turn a pydantic failure into a typed parse error naming the offending field."""
    details = exc.errors()
    location = details[0]["loc"] if details else ()
    parts = [str(part) for part in location]
    return VoiceParseError(parts[-1] if parts else "payload", "missing or invalid field")


PayloadT = TypeVar("PayloadT", bound=BaseModel)


def parse_payload(
    model: type[PayloadT], payload: Mapping[str, Any]
) -> Ok[PayloadT] | Err[VoiceParseError]:
    """Validate a vendor payload, mapping every validation failure onto a typed error.

    "A bad payload field becomes a ``VoiceParseError`` naming that field" is
    decided in this one place.
    """
    try:
        return Ok(model.model_validate(payload))
    except ValidationError as exc:
        return Err(parse_error_from_validation(exc))


def _code(value: str) -> str:
    return " ".join(value.strip().lower().replace("-", " ").split())


def _to_languages(tags: list[str]) -> tuple[Language, ...] | None:
    languages: list[Language] = []
    for tag in tags:
        language = _LANGUAGE_BY_PREFIX.get(tag.split("-")[0].strip().lower())
        if language is None:
            return None
        languages.append(language)
    return tuple(languages)
