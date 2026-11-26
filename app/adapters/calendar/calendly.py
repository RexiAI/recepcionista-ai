"""Calendly API v2 calendar gateway (docs/research/calendar-provider-access.md)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import httpx

from app.adapters.calendar.attendee import Attendee
from app.adapters.calendar.staff_calendar import StaffCalendarGateway, iso_z, parse_utc
from app.domain.events import Slot
from app.domain.ports import CalendarBookResult, CalendarSlotsResult
from app.domain.result import Err, Ok

BASE_URL = "https://api.calendly.com"
MAX_WINDOW = timedelta(days=7)


def _windows(start: datetime, end: datetime) -> list[tuple[datetime, datetime]]:
    """Consecutive windows of at most 7 days covering [start, end)."""
    windows: list[tuple[datetime, datetime]] = []
    cursor = start
    while cursor < end:
        windows.append((cursor, min(cursor + MAX_WINDOW, end)))
        cursor += MAX_WINDOW
    return windows


class CalendlyCalendarGateway(StaffCalendarGateway):
    def _fetch_slots(
        self, staff_id: str, event_type: str, start: datetime, end: datetime
    ) -> CalendarSlotsResult:
        starts: dict[datetime, None] = {}
        for window_start, window_end in _windows(start, end):
            fetched = self._fetch_window(event_type, window_start, window_end)
            if isinstance(fetched, Err):
                return fetched
            starts.update(dict.fromkeys(fetched.value))
        return Ok([Slot(s, s + self._slot_length, staff_id) for s in starts])

    def _fetch_window(
        self, event_type: str, start: datetime, end: datetime
    ) -> Ok[list[datetime]] | Err[Any]:
        params = {"event_type": event_type, "start_time": iso_z(start), "end_time": iso_z(end)}
        sent = self._send(
            "GET", f"{BASE_URL}/event_type_available_times", headers=self._headers(), params=params
        )
        if isinstance(sent, Err):
            return sent
        try:
            items: list[dict[str, str]] = sent.value.json()["collection"]
            return Ok([parse_utc(item["start_time"]) for item in items])
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            return self._unparsable(error)

    def _create_booking(
        self, event_type: str, slot: Slot, attendee: Attendee
    ) -> CalendarBookResult:
        # Calendly texts any phone it receives, so the customer phone is never sent (spec 004).
        body: dict[str, Any] = {
            "event_type": event_type,
            "start_time": iso_z(slot.start),
            "invitee": {
                "name": attendee.name,
                "email": attendee.email,
                "timezone": self._config.timezone,
            },
        }
        sent = self._send(
            "POST", f"{BASE_URL}/invitees", headers=self._headers(), json=body, detect_taken=True
        )
        if isinstance(sent, Err):
            return sent
        try:
            return Ok(str(sent.value.json()["resource"]["uri"]))
        except (ValueError, KeyError, TypeError) as error:
            return self._unparsable(error)

    def _is_slot_taken(self, response: httpx.Response) -> bool:
        return response.status_code == 409
