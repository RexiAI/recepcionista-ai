"""Read-only listing of a Calendly account's event types: ``GET`` requests only (spec 018 D6)."""

from __future__ import annotations

import logging
from typing import Any

from app.adapters.calendar.calendly import BASE_URL
from app.adapters.calendar.http_client import ResilientHttpClient
from app.adapters.calendar.staff_calendar import UNAVAILABLE
from app.domain.errors import CalendarError
from app.domain.result import Err, Ok
from app.domain.tenant_user import EventType

log = logging.getLogger(__name__)

EventTypesResult = Ok[list[EventType]] | Err[CalendarError]


class CalendlyEventTypes:
    def __init__(self, api_key: str, http: ResilientHttpClient) -> None:
        self._api_key = api_key
        self._http = http

    def list_event_types(self) -> EventTypesResult:
        me = self._get(f"{BASE_URL}/users/me", None)
        if isinstance(me, Err):
            return me
        try:
            owner = str(me.value["resource"]["uri"])
        except (KeyError, TypeError):
            return self._unreadable()
        listed = self._get(f"{BASE_URL}/event_types", {"user": owner})
        if isinstance(listed, Err):
            return listed
        return self._parse(listed.value)

    def _get(self, url: str, params: dict[str, str] | None) -> Ok[Any] | Err[CalendarError]:
        headers = {"Authorization": f"Bearer {self._api_key}"}
        sent = self._http.request("GET", url, headers=headers, params=params)
        if isinstance(sent, Err) or not sent.value.is_success:
            # The upstream body is never surfaced: it may echo the credential.
            status = sent.error.status if isinstance(sent, Err) else sent.value.status_code
            log.warning("calendly event types request failed: status=%s", status)
            return Err(UNAVAILABLE)
        try:
            return Ok(sent.value.json())
        except ValueError:
            return self._unreadable()

    @staticmethod
    def _parse(body: Any) -> EventTypesResult:
        try:
            items = [
                EventType(str(i["name"]), str(i["uri"]), str(i["scheduling_url"]))
                for i in body["collection"]
            ]
        except (KeyError, TypeError):
            return CalendlyEventTypes._unreadable()
        return Ok(items)

    @staticmethod
    def _unreadable() -> Err[CalendarError]:
        log.warning("calendly event types body unreadable")
        return Err(UNAVAILABLE)
