"""Results the call flow produces, plus the urgency classification it starts from."""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.caller import CallerDetails
from app.domain.enums import CallOutcome
from app.domain.errors import CalendarError, SmsError
from app.domain.events import Slot


@dataclass(frozen=True)
class Classification:
    """The urgency decision, plus the safety instruction a gas emergency carries."""

    is_emergency: bool
    safety_instruction: str | None = None


@dataclass(frozen=True)
class BookingAttempt:
    """What the booking service could do with the available slots."""

    status: CallOutcome
    slot: Slot | None = None
    event_id: str | None = None
    error: CalendarError | None = None


@dataclass(frozen=True)
class CallResult:
    """The outcome of one call, from the booking and the classification."""

    status: CallOutcome
    details: CallerDetails
    event_id: str | None = None
    slot: Slot | None = None
    is_emergency: bool = False
    safety_instruction: str | None = None
    booking_error: CalendarError | None = None
    notification_error: SmsError | None = None
