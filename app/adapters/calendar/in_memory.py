"""In-memory calendar gateway standing in for Google Calendar.

Generates slot candidates from the requested range start, drops any that overlap
a busy period, and records what it booked so a test (or the demo) can inspect the
event content. A real Google Calendar adapter implements the same port.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, tzinfo

from app.domain.caller import CallerDetails
from app.domain.errors import CalendarError, CalendarErrorKind
from app.domain.events import BusyPeriod, Slot
from app.domain.ports import CalendarBookResult, CalendarCancelResult, CalendarSlotsResult
from app.domain.rendering import render_event_description
from app.domain.result import Err, Ok


class InMemoryCalendarGateway:
    """A calendar whose busy periods and bookings live in this process."""

    def __init__(
        self,
        slot_length: timedelta,
        timezone: tzinfo,
        *,
        available: bool = True,
        book_failure: CalendarError | None = None,
        cancel_failure: CalendarError | None = None,
    ) -> None:
        self._slot_length = slot_length
        self._timezone = timezone
        self._available = available
        self._book_failure = book_failure
        self._cancel_failure = cancel_failure
        self._busy: list[BusyPeriod] = []
        self._next_id = 1
        self.booked: dict[str, Slot] = {}
        self.descriptions: dict[str, str] = {}

    def add_busy(self, period: BusyPeriod) -> None:
        """Mark a window as already taken."""
        self._busy.append(period)

    def list_free_slots(
        self, start: datetime, end: datetime, staff_id: str | None = None
    ) -> CalendarSlotsResult:
        """Free slots in the range; ``staff_id`` is accepted and ignored (one calendar)."""
        if not self._available:
            return Err(CalendarError(CalendarErrorKind.UNAVAILABLE, "calendar unavailable"))
        if end < start:
            return Err(CalendarError(CalendarErrorKind.INVALID_RANGE, "end must not precede start"))
        return Ok([slot for slot in self._candidates(start, end) if self._is_free(slot)])

    def book(self, slot: Slot, details: CallerDetails) -> CalendarBookResult:
        if not self._available:
            return Err(CalendarError(CalendarErrorKind.UNAVAILABLE, "calendar unavailable"))
        if self._book_failure is not None:
            return Err(self._book_failure)
        if not self._is_free(slot):
            return Err(CalendarError(CalendarErrorKind.SLOT_TAKEN, "slot is no longer free"))

        event_id = f"gcal-event-{self._next_id}"
        self._next_id += 1
        self.booked[event_id] = slot
        self.descriptions[event_id] = render_event_description(details)
        self._busy.append(BusyPeriod(start=slot.start, end=slot.end))
        return Ok(event_id)

    def cancel(self, booking_ref: str) -> CalendarCancelResult:
        """Free a booked window again; an unknown reference is a value, never an exception."""
        if not booking_ref.strip():
            return Err(CalendarError(CalendarErrorKind.UNKNOWN_BOOKING, "blank booking reference"))
        if self._cancel_failure is not None:
            return Err(self._cancel_failure)
        slot = self.booked.get(booking_ref)
        if slot is None:
            return Err(
                CalendarError(CalendarErrorKind.UNKNOWN_BOOKING, "unknown booking reference")
            )
        del self.booked[booking_ref]
        self.descriptions.pop(booking_ref, None)
        period = BusyPeriod(start=slot.start, end=slot.end)
        if period in self._busy:
            self._busy.remove(period)
        return Ok(None)

    def _candidates(self, start: datetime, end: datetime) -> list[Slot]:
        cursor = self._aligned(start)
        slots: list[Slot] = []
        while cursor + self._slot_length <= end:
            slots.append(Slot(start=cursor, end=cursor + self._slot_length))
            cursor += self._slot_length
        return slots

    def _aligned(self, start: datetime) -> datetime:
        """Ceil ``start`` up to the slot grid, so offered slots read as whole slots."""
        step = self._slot_length.total_seconds()
        aligned = math.ceil(start.timestamp() / step) * step
        return datetime.fromtimestamp(aligned, tz=self._timezone)

    def _is_free(self, slot: Slot) -> bool:
        return all(slot.end <= period.start or slot.start >= period.end for period in self._busy)
