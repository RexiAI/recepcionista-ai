"""Stubs and recorded shapes for the calendar-provider adapters (spec 004).

No test reaches a real provider: HTTP goes through ``httpx.MockTransport`` and the
response bodies below are the shapes recorded in
``docs/research/calendar-provider-access.md``. No credential appears here.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx

from app.adapters.calendar.http_client import ResilientHttpClient
from app.core.tenant_config import TenantConfig
from tests.support.builders import make_tenant_data
from tests.support.dates import future_day

SLOT_DAY = future_day()
EMAIL_DOMAIN = "book.example.com"
CALENDAR_EVENT_TYPE = "12345"
CALENDLY_EVENT_TYPE = "https://api.calendly.com/event_types/ABC"
API_KEY = "test-key-value"

CALENDAR_SLOTS_OK = {
    "status": "success",
    "data": {
        SLOT_DAY: [
            {"start": f"{SLOT_DAY}T09:00:00.000Z"},
            {"start": f"{SLOT_DAY}T09:30:00.000Z"},
        ]
    },
}
CALENDAR_BOOKING_OK = {"status": "success", "data": {"uid": "bk_1"}}
CALCOM_SLOT_TAKEN = {
    "status": "error",
    "error": {"message": "User either already has booking at this time or is not available"},
}
CALENDLY_TIMES_OK = {
    "collection": [
        {
            "status": "available",
            "invitees_remaining": 1,
            "start_time": f"{SLOT_DAY}T09:00:00.000000Z",
            "scheduling_url": f"https://calendly.com/example/30min/{SLOT_DAY}T09:00:00Z",
        }
    ]
}
CALENDLY_INVITEE_OK = {"resource": {"uri": "https://api.calendly.com/invitees/INV1"}}
CALENDLY_SLOT_TAKEN = {
    "title": "Conflict",
    "message": "The requested time is no longer available.",
}
CALENDLY_PAYMENT_REQUIRED = {
    "title": "Invalid Argument",
    "message": "Event types that require payment cannot be scheduled via the API.",
}

Reply = httpx.Response | Exception


def json_reply(status: int, body: Any, headers: dict[str, str] | None = None) -> httpx.Response:
    return httpx.Response(status, json=body, headers=headers)


class Recorder:
    """An ``httpx`` transport that replays scripted replies and records requests."""

    def __init__(self, *replies: Reply) -> None:
        self._replies = list(replies)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        reply = self._replies.pop(0) if len(self._replies) > 1 else self._replies[0]
        if isinstance(reply, Exception):
            raise reply
        return reply

    def body(self, index: int = 0) -> dict[str, Any]:
        parsed: dict[str, Any] = json.loads(self.requests[index].content)
        return parsed


def make_http(
    recorder: Callable[[httpx.Request], httpx.Response],
    sleeps: list[float] | None = None,
) -> ResilientHttpClient:
    """A resilient client over ``recorder`` that never really sleeps."""
    log = sleeps if sleeps is not None else []
    return ResilientHttpClient(
        transport=httpx.MockTransport(recorder), sleep=log.append, jitter=lambda: 0.0
    )


def provider_tenant(provider: str, **overrides: Any) -> TenantConfig:
    event_type = CALENDAR_EVENT_TYPE if provider == "calcom" else CALENDLY_EVENT_TYPE
    data = make_tenant_data(
        timezone="Europe/Madrid",
        calendar={
            "provider": provider,
            "api_key_env": "CALENDAR_API_KEY_ACME",
            "booking_email_domain": EMAIL_DOMAIN,
        },
        staff=[{"name": "Ana", "provider_id": "ana", "event_type_id": event_type}],
    )
    data["slots"].update(slot_length_minutes=30, booking_horizon_days=10)
    data.update(overrides)
    return TenantConfig.model_validate(data)
