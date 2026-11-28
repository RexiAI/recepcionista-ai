"""In-process app with the real Meta Cloud gateway, recording what the provider accepted."""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi.testclient import TestClient

from app.adapters.messaging.meta_cloud import MetaCloudMessagingGateway
from app.core.config import Settings
from app.core.container import build_container
from app.core.tenant_config import TenantConfig
from app.core.tenants import TenantRegistry
from app.domain.ports import CalendarGateway
from app.main import create_app
from tests.e2e.harness import (
    MESSAGING_SECRET,
    MESSAGING_TOKEN,
    PHONE_NUMBER_ID,
    PUBLIC_BASE,
    RECIPIENT,
    TELEPHONY_TOKEN,
    sign_meta,
    sign_twilio,
)

DIAL_PATH = "/v1/webhooks/twilio/dial-status"
META_PATH = "/v1/webhooks/meta"
log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Sent:
    """One message the Meta Cloud API answered."""

    kind: str
    status: int
    message_id: str
    payload: dict[str, Any]

    @property
    def accepted(self) -> bool:
        return 200 <= self.status < 300 and bool(self.message_id)

    @property
    def interactive_kind(self) -> str:
        return str(self.payload.get("interactive", {}).get("type", ""))


@dataclass
class Recorder:
    sent: list[Sent] = field(default_factory=list)

    def on_response(self, response: httpx.Response) -> None:
        response.read()
        try:
            ident = str(response.json()["messages"][0]["id"])
        except (ValueError, KeyError, IndexError, TypeError):
            ident = ""
        payload = json.loads(response.request.content or b"{}")
        self.sent.append(Sent(str(payload.get("type")), response.status_code, ident, payload))

    def accepted(self, kind: str, interactive: str = "") -> list[Sent]:
        return [
            s
            for s in self.sent
            if s.accepted
            and s.kind == kind
            and (not interactive or s.interactive_kind == interactive)
        ]

    def last_list_row_ids(self) -> list[str]:
        rows = self.accepted("interactive", "list")[-1].payload["interactive"]["action"]
        return [str(row["id"]) for row in rows["sections"][0]["rows"]]

    def last_button_ids(self) -> list[str]:
        action = self.accepted("interactive", "button")[-1].payload["interactive"]["action"]
        return [str(b["reply"]["id"]) for b in action["buttons"]]


def reply_message(sender: str, wamid: str, kind: str, reply_id: str) -> dict[str, Any]:
    return {
        "id": wamid,
        "from": sender,
        "type": "interactive",
        "interactive": {"type": kind, kind: {"id": reply_id, "title": reply_id}},
    }


def text_message(sender: str, wamid: str, body: str) -> dict[str, Any]:
    return {"id": wamid, "from": sender, "type": "text", "text": {"body": body}}


@dataclass
class Flow:
    client: TestClient
    recorder: Recorder
    run_id: str
    phone: str
    counter: int = 0

    @property
    def sender(self) -> str:
        return self.phone.removeprefix("+")

    def dial_status(self, status: str = "no-answer", *, signature: str | None = None) -> Any:
        params = {"CallSid": f"CA{self.run_id}", "From": self.phone, "To": _telephony_number()}
        params["DialCallStatus"] = status
        sig = signature or sign_twilio(DIAL_PATH, params, os.environ[TELEPHONY_TOKEN])
        headers = {
            "content-type": "application/x-www-form-urlencoded",
            "x-twilio-signature": sig,
        }
        return self.client.post(DIAL_PATH, content=urlencode(params), headers=headers)

    def meta(self, message: dict[str, Any], *, signature: str | None = None) -> Any:
        value = {
            "metadata": {"phone_number_id": os.environ[PHONE_NUMBER_ID]},
            "contacts": [{"wa_id": self.sender, "profile": {"name": self.run_id}}],
            "messages": [message],
        }
        body = json.dumps({"entry": [{"changes": [{"field": "messages", "value": value}]}]})
        sig = signature or sign_meta(body.encode(), os.environ[MESSAGING_SECRET])
        headers = {"content-type": "application/json", "x-hub-signature-256": sig}
        return self.client.post(META_PATH, content=body.encode(), headers=headers)

    def tap(self, kind: str, reply_id: str) -> Any:
        self.counter += 1
        return self.meta(
            reply_message(self.sender, f"wamid.{self.run_id}.{self.counter}", kind, reply_id)
        )

    def say(self, body: str) -> Any:
        self.counter += 1
        return self.meta(text_message(self.sender, f"wamid.{self.run_id}.{self.counter}", body))


def _telephony_number() -> str:
    return "+34910000001"


@contextmanager
def flow_app(
    tmp_path: Path,
    data: dict[str, Any],
    run_id: str,
    *,
    wrap_calendar: Callable[[CalendarGateway], CalendarGateway] | None = None,
) -> Iterator[Flow]:
    """The real app with real gateways; Meta traffic is recorded through an httpx hook.

    ``wrap_calendar`` decorates the calendar the tenant config built, so a test can record
    (or assert the absence of) calendar calls without changing the provider selection.
    """
    config = TenantConfig.model_validate(data)
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'flow.db'}",
        telephony_auth_token=os.environ[TELEPHONY_TOKEN],
        messaging_app_secret=os.environ[MESSAGING_SECRET],
        public_base_url=PUBLIC_BASE,
    )
    container = build_container(settings, {config.tenant_id: config})
    recorder = Recorder()
    client = httpx.Client(timeout=20, event_hooks={"response": [recorder.on_response]})
    tenant = container.tenants.all()[0]
    gateway = MetaCloudMessagingGateway(config, os.environ[MESSAGING_TOKEN], client)
    calendar = wrap_calendar(tenant.calendar) if wrap_calendar is not None else tenant.calendar
    registry = TenantRegistry([replace(tenant, messaging=gateway, calendar=calendar)])
    with TestClient(
        create_app(settings=settings, container=replace(container, tenants=registry))
    ) as http:
        yield Flow(http, recorder, run_id, os.environ[RECIPIENT])
