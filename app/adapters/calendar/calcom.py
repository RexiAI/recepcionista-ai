"""Cal.com API v2 calendar gateway (docs/research/calendar-provider-access.md).

Cancelling cites <https://cal.com/docs/api-reference/v2/bookings/cancel-a-booking>:
``POST /v2/bookings/{bookingUid}/cancel`` with ``cal-api-version: 2026-02-25``.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from urllib.parse import quote

import httpx

from app.adapters.calendar.attendee import Attendee
from app.adapters.calendar.staff_calendar import (
    CANCELLATION_REASON as CANCELLATION_REASON,
)
from app.adapters.calendar.staff_calendar import (
    StaffCalendarGateway,
    iso_z,
    parse_utc,
)
from app.domain.events import Slot
from app.domain.ports import CalendarBookResult, CalendarCancelResult, CalendarSlotsResult
from app.domain.result import Err, Ok

BASE_URL = "https://api.cal.com/v2"
SLOTS_VERSION = "2024-09-04"
BOOKINGS_VERSION = "2024-08-13"
CANCEL_VERSION = "2026-02-25"
_TAKEN_MARKERS = ("already has booking", "not available")


class CalcomCalendarGateway(StaffCalendarGateway):
    def _fetch_slots(
        self, staff_id: str, event_type: str, start: datetime, end: datetime
    ) -> CalendarSlotsResult:
        params = {
            "eventTypeId": event_type,
            "start": iso_z(start),
            "end": iso_z(end),
            "timeZone": "UTC",
        }
        headers = {**self._headers(), "cal-api-version": SLOTS_VERSION}
        sent = self._send("GET", f"{BASE_URL}/slots", headers=headers, params=params)
        if isinstance(sent, Err):
            return sent
        try:
            days: dict[str, list[dict[str, str]]] = sent.value.json()["data"]
            starts = [parse_utc(item["start"]) for day in days.values() for item in day]
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            return self._unparsable(error)
        return Ok([Slot(s, s + self._slot_length, staff_id) for s in starts])

    def _create_booking(
        self, event_type: str, slot: Slot, attendee: Attendee
    ) -> CalendarBookResult:
        body: dict[str, Any] = {
            "eventTypeId": int(event_type),
            "start": iso_z(slot.start),
            "attendee": {
                "name": attendee.name,
                "email": attendee.email,
                "timeZone": self._config.timezone,
            },
            "bookingFieldsResponses": {"notes": attendee.notes},
        }
        headers = {**self._headers(), "cal-api-version": BOOKINGS_VERSION}
        sent = self._send(
            "POST", f"{BASE_URL}/bookings", headers=headers, json=body, detect_taken=True
        )
        if isinstance(sent, Err):
            return sent
        try:
            return Ok(str(sent.value.json()["data"]["uid"]))
        except (ValueError, KeyError, TypeError) as error:
            return self._unparsable(error)

    def _is_slot_taken(self, response: httpx.Response) -> bool:
        text = response.text.lower()
        return response.status_code in (400, 409) and any(m in text for m in _TAKEN_MARKERS)

    def _cancel(self, booking_ref: str) -> CalendarCancelResult:
        url = f"{BASE_URL}/bookings/{quote(booking_ref, safe='')}/cancel"
        headers = {**self._headers(), "cal-api-version": CANCEL_VERSION}
        return self._cancel_send(
            url, headers=headers, json={"cancellationReason": CANCELLATION_REASON}
        )
