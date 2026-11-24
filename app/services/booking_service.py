"""Booking business logic — offers the nearest free slots and books one."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from app.domain.caller import CallerDetails
from app.domain.enums import CallOutcome
from app.domain.errors import CalendarError, CalendarErrorKind
from app.domain.events import Slot
from app.domain.outcomes import BookingAttempt
from app.domain.ports import CalendarGateway, CalendarSlotsResult
from app.domain.result import Err, Ok

log = logging.getLogger(__name__)

# How many options the call offers before falling back to letting the caller pick
# a window (human-gate resolution 4).
MAX_OFFERED_SLOTS = 3


class BookingService:
    """Selects a free slot from the calendar port and books it."""

    def __init__(self, calendar: CalendarGateway, horizon: timedelta) -> None:
        self._calendar = calendar
        self._horizon = horizon

    def list_bookable_slots(self, now: datetime) -> CalendarSlotsResult:
        """The nearest free slots inside the booking horizon, at most three."""
        result = self._calendar.list_free_slots(now, now + self._horizon)
        if isinstance(result, Err):
            return result
        return Ok(result.value[:MAX_OFFERED_SLOTS])

    def book_next_available(self, details: CallerDetails, now: datetime) -> BookingAttempt:
        """Book the nearest free slot, degrading to NOT_BOOKED rather than raising."""
        slots = self.list_bookable_slots(now)
        if isinstance(slots, Err):
            return self._not_booked(slots.error)
        if not slots.value:
            return self._not_booked(
                CalendarError(CalendarErrorKind.UNAVAILABLE, "no free slots in the horizon")
            )

        slot = slots.value[0]
        booked = self._calendar.book(slot, details)
        if isinstance(booked, Err):
            return self._not_booked(booked.error, slot)
        return BookingAttempt(status=CallOutcome.BOOKED, slot=slot, event_id=booked.value)

    @staticmethod
    def _not_booked(error: CalendarError, slot: Slot | None = None) -> BookingAttempt:
        """Every booking failure degrades the same way: log it, report the caller unbooked."""
        log.warning("booking: not booked: %s (%s)", error.kind.value, error.detail)
        return BookingAttempt(status=CallOutcome.NOT_BOOKED, slot=slot, error=error)
