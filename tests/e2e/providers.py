"""Direct provider API clients used only to read bookings back and cancel them (spec 008)."""

from __future__ import annotations

from typing import Any

import httpx

from tests.e2e.harness import CALCOM_BASE

CALCOM_BOOKINGS_VERSION = "2024-08-13"
CALENDLY_BASE = "https://api.calendly.com"
TIMEOUT = 20.0
CANCEL_REASON = "e2e cleanup"


class CalcomApi:
    def __init__(self, key: str) -> None:
        self._http = httpx.Client(timeout=TIMEOUT)
        self._headers = {
            "Authorization": f"Bearer {key}",
            "cal-api-version": CALCOM_BOOKINGS_VERSION,
        }

    def booking(self, uid: str) -> dict[str, Any]:
        response = self._http.get(f"{CALCOM_BASE}/bookings/{uid}", headers=self._headers)
        response.raise_for_status()
        data: dict[str, Any] = response.json()["data"]
        return data

    def cancel(self, uid: str) -> None:
        body = {"cancellationReason": CANCEL_REASON}
        url = f"{CALCOM_BASE}/bookings/{uid}/cancel"
        self._http.post(url, headers=self._headers, json=body).raise_for_status()

    def uids_for(self, email: str) -> list[str]:
        params = {"attendeeEmail": email, "status": "upcoming"}
        response = self._http.get(f"{CALCOM_BASE}/bookings", headers=self._headers, params=params)
        response.raise_for_status()
        return [str(item["uid"]) for item in response.json().get("data", [])]


class CalendlyApi:
    def __init__(self, key: str) -> None:
        self._http = httpx.Client(timeout=TIMEOUT)
        self._headers = {"Authorization": f"Bearer {key}"}

    def _get(self, url: str, params: dict[str, str] | None = None) -> dict[str, Any]:
        response = self._http.get(url, headers=self._headers, params=params)
        response.raise_for_status()
        body: dict[str, Any] = response.json()
        return body

    def invitee(self, uri: str) -> dict[str, Any]:
        resource: dict[str, Any] = self._get(uri)["resource"]
        return resource

    def cancel_event(self, event_uri: str) -> None:
        url = f"{event_uri}/cancellation"
        self._http.post(
            url, headers=self._headers, json={"reason": CANCEL_REASON}
        ).raise_for_status()

    def cancel_invitee(self, invitee_uri: str) -> None:
        self.cancel_event(str(self.invitee(invitee_uri)["event"]))

    def events_for(self, email: str) -> list[str]:
        user = str(self._get(f"{CALENDLY_BASE}/users/me")["resource"]["uri"])
        params = {"user": user, "invitee_email": email, "status": "active"}
        found = self._get(f"{CALENDLY_BASE}/scheduled_events", params)["collection"]
        return [str(event["uri"]) for event in found]
