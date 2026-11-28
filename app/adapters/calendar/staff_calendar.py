"""Shared behaviour of the staff-aware provider calendars (Cal.com, Calendly).

Subclasses only say how to fetch one staff member's slots and how to create one
booking; range checks, staff resolution, merging, attendee identity and error
mapping live here once.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from app.adapters.calendar.attendee import Attendee, build_attendee
from app.adapters.calendar.http_client import ResilientHttpClient
from app.core.tenant_config import TenantConfig
from app.domain.caller import CallerDetails
from app.domain.errors import CalendarError, CalendarErrorKind
from app.domain.events import Slot
from app.domain.ports import CalendarBookResult, CalendarCancelResult, CalendarSlotsResult
from app.domain.result import Err, Ok

log = logging.getLogger(__name__)

UNAVAILABLE = CalendarError(CalendarErrorKind.UNAVAILABLE, "calendar provider unavailable")
SLOT_TAKEN = CalendarError(CalendarErrorKind.SLOT_TAKEN, "slot is no longer free")
CANCEL_FAILED = CalendarError(CalendarErrorKind.CANCEL_FAILED, "the provider did not cancel")
UNKNOWN_BOOKING = CalendarError(CalendarErrorKind.UNKNOWN_BOOKING, "unknown booking reference")
# Static on purpose: the reason reaches the provider, so it must carry no caller data.
CANCELLATION_REASON = "Cancelled: the caller did not confirm the booking."

Response = Ok[httpx.Response] | Err[CalendarError]


def parse_utc(raw: str) -> datetime:
    """An ISO-8601 instant as a timezone-aware UTC datetime (``Z`` ok on Python 3.10)."""
    parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    return parsed.astimezone(UTC)


def iso_z(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


class StaffCalendarGateway(ABC):
    """A ``CalendarGateway`` over a hosted scheduling API, one event type per staff member."""

    def __init__(self, config: TenantConfig, api_key: str, http: ResilientHttpClient) -> None:
        self._config = config
        self._api_key = api_key
        self._http = http
        self._slot_length = timedelta(minutes=config.slots.slot_length_minutes)
        self._horizon = timedelta(days=config.slots.booking_horizon_days)
        self._event_types = {m.provider_id: m.event_type_id or "" for m in config.staff}

    def list_free_slots(
        self, start: datetime, end: datetime, staff_id: str | None = None
    ) -> CalendarSlotsResult:
        if end <= start or end - start > self._horizon:
            return Err(CalendarError(CalendarErrorKind.INVALID_RANGE, "range outside horizon"))
        staff = [staff_id] if staff_id is not None else list(self._event_types)
        if any(s not in self._event_types for s in staff):
            return Err(CalendarError(CalendarErrorKind.UNKNOWN_STAFF, "unknown staff member"))
        slots: list[Slot] = []
        for member in staff:
            fetched = self._fetch_slots(member, self._event_types[member], start, end)
            if isinstance(fetched, Err):
                return fetched
            slots.extend(fetched.value)
        return Ok(sorted(slots, key=lambda s: (s.start, s.staff_id or "")))

    def book(self, slot: Slot, details: CallerDetails) -> CalendarBookResult:
        event_type = self._event_types.get(slot.staff_id or "")
        if event_type is None:
            return Err(CalendarError(CalendarErrorKind.UNKNOWN_STAFF, "slot has no known staff"))
        attendee = build_attendee(details, self._config.calendar.booking_email_domain or "")
        if isinstance(attendee, Err):
            return attendee
        return self._create_booking(event_type, slot, attendee.value)

    def cancel(self, booking_ref: str) -> CalendarCancelResult:
        """Cancel a provider booking; a blank reference never leaves this process."""
        if not booking_ref.strip():
            return Err(UNKNOWN_BOOKING)
        return self._cancel(booking_ref)

    @abstractmethod
    def _fetch_slots(
        self, staff_id: str, event_type: str, start: datetime, end: datetime
    ) -> CalendarSlotsResult: ...

    @abstractmethod
    def _create_booking(
        self, event_type: str, slot: Slot, attendee: Attendee
    ) -> CalendarBookResult: ...

    @abstractmethod
    def _cancel(self, booking_ref: str) -> CalendarCancelResult: ...

    @abstractmethod
    def _is_slot_taken(self, response: httpx.Response) -> bool: ...

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._api_key}"}

    def _cancel_send(
        self, url: str, *, headers: Mapping[str, str], json: dict[str, str]
    ) -> CalendarCancelResult:
        """One logical cancellation request; every failure is a value and one WARNING.

        The warning names the tenant, the upstream status and the error kind — never the
        booking reference or the upstream body, which may carry customer data.
        """
        result = self._http.request("POST", url, headers=headers, json=json)
        if isinstance(result, Err):
            return self._cancel_failed(result.error.status)
        response = result.value
        if response.is_success:
            return Ok(None)
        if response.status_code == 404:
            return self._cancel_failed(404, CalendarErrorKind.UNKNOWN_BOOKING)
        return self._cancel_failed(response.status_code)

    def _cancel_failed(
        self, status: int | None, kind: CalendarErrorKind = CalendarErrorKind.CANCEL_FAILED
    ) -> Err[CalendarError]:
        log.warning(
            "booking cancel failed: tenant=%s status=%s kind=%s",
            self._config.tenant_id,
            "none" if status is None else status,
            kind.value,
        )
        error = UNKNOWN_BOOKING if kind is CalendarErrorKind.UNKNOWN_BOOKING else CANCEL_FAILED
        return Err(error)

    def _send(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str],
        params: Mapping[str, str] | None = None,
        json: Any = None,
        detect_taken: bool = False,
    ) -> Response:
        """Send one request; every failure becomes a static-detail ``CalendarError``."""
        result = self._http.request(method, url, headers=headers, params=params, json=json)
        if isinstance(result, Err):
            log.error(
                "calendar upstream failed: status=%s body=%s",
                result.error.status,
                result.error.body,
            )
            return Err(UNAVAILABLE)
        response = result.value
        if response.is_success:
            return Ok(response)
        if detect_taken and self._is_slot_taken(response):
            return Err(SLOT_TAKEN)
        log.error(
            "calendar upstream rejected: status=%s body=%s", response.status_code, response.text
        )
        return Err(UNAVAILABLE)

    @staticmethod
    def _unparsable(error: Exception) -> Err[CalendarError]:
        log.error("calendar upstream body unparsable: %s", type(error).__name__)
        return Err(UNAVAILABLE)
