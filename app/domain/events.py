"""Calendar- and voice-neutral value objects."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.domain.enums import CallOutcome, Language
from app.domain.errors import DomainValidationError


@dataclass(frozen=True)
class Slot:
    """A bookable calendar window."""

    start: datetime
    end: datetime
    staff_id: str | None = None

    def __post_init__(self) -> None:
        if self.end <= self.start:
            raise DomainValidationError("slot", "end must be after start")


@dataclass(frozen=True)
class BusyPeriod:
    """A window the calendar already has something in."""

    start: datetime
    end: datetime


@dataclass(frozen=True)
class EndOfCallEvent:
    """A vendor-neutral end-of-call report.

    Every voice adapter normalizes into this shape, so the end-of-call handler
    and every other consumer stay vendor-agnostic (10-tasks.md task 4).
    """

    call_id: str
    duration_seconds: int
    detected_languages: tuple[Language, ...]
    outcome: CallOutcome
    ended_at: datetime
    called_number: str
    cost_minor_units: int | None = None
