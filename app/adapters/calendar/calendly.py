"""Calendly API v2 calendar gateway (docs/research/calendar-provider-access.md).

Cancelling cites both Calendly pages it follows:
<https://developer.calendly.com/api-docs/calendly-api/scheduled-events/create-scheduled-event-cancellation>
(``POST /scheduled_events/{uuid}/cancellation``) and
<https://developer.calendly.com/api-docs/calendly-api/scheduled-events/create-event-invitee>
(an invitee carries the documented ``resource.event`` reference ``book`` returned).
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import SplitResult, urlsplit

import httpx

from app.adapters.calendar.attendee import Attendee
from app.adapters.calendar.staff_calendar import (
    CANCEL_FAILED,
    UNKNOWN_BOOKING,
    StaffCalendarGateway,
    iso_z,
    parse_utc,
)
from app.adapters.calendar.staff_calendar import (
    CANCELLATION_REASON as CANCELLATION_REASON,
)
from app.domain.events import Slot
from app.domain.ports import CalendarBookResult, CalendarCancelResult, CalendarSlotsResult
from app.domain.result import Err, Ok

BASE_URL = "https://api.calendly.com"
HOST = "api.calendly.com"
MAX_WINDOW = timedelta(days=7)
SCHEDULED_EVENT_PATH = re.compile(r"^/scheduled_events/[^/]+$")


def _windows(start: datetime, end: datetime) -> list[tuple[datetime, datetime]]:
    """Consecutive windows of at most 7 days covering [start, end)."""
    windows: list[tuple[datetime, datetime]] = []
    cursor = start
    while cursor < end:
        windows.append((cursor, min(cursor + MAX_WINDOW, end)))
        cursor += MAX_WINDOW
    return windows


def _hosted(ref: str) -> SplitResult | None:
    """The parsed reference when it is an https ``api.calendly.com`` URL with a path."""
    parts = urlsplit(ref)
    if parts.scheme != "https" or parts.netloc != HOST:
        return None
    if parts.query or parts.fragment or not parts.path.strip("/"):
        return None
    return parts


def _scheduled_event(ref: str) -> str | None:
    """``ref`` itself when it names one scheduled event on the documented host."""
    parts = _hosted(ref)
    return ref if parts is not None and SCHEDULED_EVENT_PATH.fullmatch(parts.path) else None


def _invitee_event(response: httpx.Response) -> str | None:
    """The raw ``resource.event`` of an invitee body, or None when the body cannot be read."""
    try:
        raw = response.json()["resource"]["event"]
    except (ValueError, KeyError, TypeError):
        return None
    return raw if isinstance(raw, str) else None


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

    def _cancel(self, booking_ref: str) -> CalendarCancelResult:
        resolved = self._event_uri(booking_ref)
        if isinstance(resolved, Err):
            return resolved
        return self._cancel_send(
            f"{resolved.value}/cancellation",
            headers=self._headers(),
            json={"reason": CANCELLATION_REASON},
        )

    def _event_uri(self, booking_ref: str) -> Ok[str] | Err[Any]:
        """The scheduled-event URI to cancel, resolving a documented invitee reference first."""
        direct = _scheduled_event(booking_ref)
        if direct is not None:
            return Ok(direct)
        if _hosted(booking_ref) is None:
            return Err(UNKNOWN_BOOKING)
        return self._resolve_event(booking_ref)

    def _resolve_event(self, booking_ref: str) -> Ok[str] | Err[Any]:
        fetched = self._http.request("GET", booking_ref, headers=self._headers())
        if isinstance(fetched, Err):
            return Err(CANCEL_FAILED)
        response = fetched.value
        if response.status_code == 404:
            return Err(UNKNOWN_BOOKING)
        if not response.is_success:
            return Err(CANCEL_FAILED)
        event = _invitee_event(response)
        if event is None:
            return Err(CANCEL_FAILED)
        return Ok(event) if _scheduled_event(event) is not None else Err(UNKNOWN_BOOKING)
