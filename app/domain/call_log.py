"""The persisted call log entry (domain shape; persistence maps to/from it)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.domain.enums import CallOutcome, Language
from app.domain.events import EndOfCallEvent


@dataclass(frozen=True)
class CallLogEntry:
    """One call as the report reads it."""

    call_id: str
    duration_seconds: int
    detected_languages: tuple[Language, ...]
    outcome: CallOutcome
    cost_minor_units: int | None
    recorded_at: datetime
    backend_outcome: CallOutcome | None = None

    @classmethod
    def from_event(
        cls, event: EndOfCallEvent, backend_outcome: CallOutcome | None = None
    ) -> CallLogEntry:
        """Map a normalized end-of-call event onto a log entry."""
        return cls(
            call_id=event.call_id,
            duration_seconds=event.duration_seconds,
            detected_languages=event.detected_languages,
            outcome=event.outcome,
            cost_minor_units=event.cost_minor_units,
            recorded_at=event.ended_at,
            backend_outcome=backend_outcome,
        )
