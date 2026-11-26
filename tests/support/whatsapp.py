"""Fixtures for the missed-call WhatsApp follow-up (spec 006): fakes, builders, signed payloads."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.adapters.messaging.in_memory import InMemoryMessagingGateway
from app.adapters.sms.in_memory import InMemorySmsGateway
from app.core.config import Settings
from app.core.container import build_container
from app.core.tenant_config import TenantConfig
from app.core.tenants import TenantContainer, TenantRegistry
from app.domain.caller import CallerDetails
from app.domain.errors import CalendarError, CalendarErrorKind
from app.domain.events import Slot
from app.domain.ports import CalendarBookResult, CalendarSlotsResult
from app.domain.result import Err, Ok
from app.main import create_app
from app.repositories.whatsapp_store import WhatsappStore
from tests.support.builders import es_followup, make_tenant_data
from tests.support.db import make_engine

MADRID = ZoneInfo("Europe/Madrid")
NOW = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)
CALLER = "+34600000001"
OWNER = "+34600000009"
TELEPHONY_NUMBER = "+34910000001"
PHONE_NUMBER_ID = "111"
TWILIO_TOKEN = "twilio-token"
BASE_URL = "https://example.test"
VERIFY_TOKEN = "vt"
APP_SECRET = "app-secret"
DISPLAY_FORMAT = "%d/%m %H:%M"


def wa_data(**overrides: Any) -> dict[str, Any]:
    """Raw data of a Spanish whatsapp_followup tenant with two staff and a 90-follow-up plan."""
    plan = {
        "id": "es_whatsapp_30",
        "voice_minutes_per_month": 0,
        "whatsapp_followups_per_month": 90,
    }
    values: dict[str, Any] = {
        "tenant_id": "t1",
        "display_name": "Peluquería Sol",
        "plan": plan,
        "telephony": {"phone_number": TELEPHONY_NUMBER},
        "whatsapp": {
            "provider": "in_memory",
            "phone_number_id": PHONE_NUMBER_ID,
            "app_secret_env": "WA_APP_SECRET",
            "templates": {"missed_call_followup": "missed_call_v1"},
        },
        "staff": [
            {"name": "Ana", "provider_id": "ana"},
            {"name": "Luis", "provider_id": "luis"},
        ],
        "slots": {
            "max_options": 3,
            "slot_length_minutes": 60,
            "booking_horizon_days": 7,
            "display_format": DISPLAY_FORMAT,
        },
        "owner_phone": OWNER,
    }
    values.update(overrides)
    return make_tenant_data(**es_followup(**values))


def slot(day: int, hour: int, staff: str = "ana") -> Slot:
    start = datetime(2026, 12, day, hour, 0, tzinfo=MADRID)
    return Slot(start=start, end=start + timedelta(hours=1), staff_id=staff)


class FakeCalendar:
    """A staff-aware calendar fake that records bookings."""

    def __init__(self) -> None:
        self.slots: list[Slot] = []
        self.list_error: CalendarError | None = None
        self.book_error: CalendarError | None = None
        self.booked: list[tuple[Slot, CallerDetails]] = []

    def list_free_slots(
        self, start: datetime, end: datetime, staff_id: str | None = None
    ) -> CalendarSlotsResult:
        if self.list_error is not None:
            return Err(self.list_error)
        return Ok([s for s in self.slots if staff_id is None or s.staff_id == staff_id])

    def book(self, slot: Slot, details: CallerDetails) -> CalendarBookResult:
        if self.book_error is not None:
            return Err(self.book_error)
        self.booked.append((slot, details))
        return Ok(f"evt-{len(self.booked)}")


def taken() -> CalendarError:
    return CalendarError(CalendarErrorKind.SLOT_TAKEN, "slot is no longer free")


@dataclass
class WaRig:
    """A tenant wired to fakes plus the store and a movable clock."""

    tenant: TenantContainer
    calendar: FakeCalendar
    messaging: InMemoryMessagingGateway
    sms: InMemorySmsGateway
    store: WhatsappStore
    now: datetime = NOW
    clock: Callable[[], datetime] = field(init=False)

    def __post_init__(self) -> None:
        self.clock = lambda: self.now

    def retenant(self, **overrides: Any) -> TenantContainer:
        """Rebuild the tenant container with config ``overrides`` applied to the raw data."""
        config = TenantConfig.model_validate(wa_data(**overrides))
        self.tenant = replace(self.tenant, config=config)
        return self.tenant

    def with_config(self, **update: Any) -> TenantContainer:
        """Swap config fields without re-validation (e.g. ``contact_mode='ai_voice'``)."""
        config = self.tenant.config.model_copy(update=update)
        self.tenant = replace(self.tenant, config=config)
        return self.tenant

    def with_messaging(self, messaging: Any) -> TenantContainer:
        self.tenant = replace(self.tenant, messaging=messaging)
        return self.tenant


def build_rig(store: WhatsappStore, **overrides: Any) -> WaRig:
    config = TenantConfig.model_validate(wa_data(**overrides))
    calendar = FakeCalendar()
    messaging = InMemoryMessagingGateway()
    sms = InMemorySmsGateway(country="ES")
    tenant = TenantContainer(
        config=config, calendar=calendar, messaging=messaging, sms=sms, voice=None
    )
    return WaRig(tenant, calendar, messaging, sms, store)


@contextmanager
def wa_rig(tmp_path: Path, **overrides: Any) -> Iterator[WaRig]:
    engine = make_engine(f"sqlite:///{tmp_path / 'wa.db'}")
    with Session(engine) as session:
        yield build_rig(WhatsappStore(session), **overrides)
    engine.dispose()


# --- HTTP rig -------------------------------------------------------------------


def twilio_signature(url: str, params: dict[str, str], token: str) -> str:
    payload = url + "".join(f"{k}{params[k]}" for k in sorted(params))
    digest = hmac.new(token.encode(), payload.encode(), "sha1").digest()
    return base64.b64encode(digest).decode()


def meta_signature(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


@dataclass
class HttpRig:
    client: TestClient
    wa: WaRig


@contextmanager
def wa_app(
    tmp_path: Path,
    *,
    twilio_token: str | None = TWILIO_TOKEN,
    verify_token: str | None = VERIFY_TOKEN,
    base_url: str | None = BASE_URL,
    **overrides: Any,
) -> Iterator[HttpRig]:
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'app.db'}",
        webhook_secret="s",
        twilio_auth_token=twilio_token,
        meta_verify_token=verify_token,
        public_base_url=base_url,
    )
    engine = make_engine(settings.database_url)
    with Session(engine) as session:
        yield from _serve(settings, build_rig(WhatsappStore(session), **overrides))
    engine.dispose()


def _serve(settings: Settings, rig: WaRig) -> Iterator[HttpRig]:
    configs = {"t1": rig.tenant.config}
    container = replace(
        build_container(settings, configs),
        tenants=TenantRegistry([rig.tenant]),
        clock=lambda: rig.now,
    )
    app = create_app(settings=settings, container=container)
    with TestClient(app) as client:
        yield HttpRig(client, rig)


def post_twilio(
    client: TestClient,
    path: str,
    params: dict[str, str],
    *,
    token: str = TWILIO_TOKEN,
    signature: str | None = None,
) -> Any:
    sig = signature if signature is not None else twilio_signature(BASE_URL + path, params, token)
    return client.post(
        path,
        content=urlencode(params),
        headers={"content-type": "application/x-www-form-urlencoded", "x-twilio-signature": sig},
    )


def meta_payload(
    *,
    wamid: str = "w1",
    reply_id: str | None = "see_slots",
    phone_number_id: str = PHONE_NUMBER_ID,
    sender: str = "34600000001",
    name: str | None = "María",
    kind: str = "interactive",
) -> dict[str, Any]:
    message: dict[str, Any] = {"id": wamid, "from": sender, "type": kind}
    if kind == "interactive":
        message["interactive"] = {"type": "button_reply", "button_reply": {"id": reply_id}}
    elif kind == "button":
        message["button"] = {"payload": reply_id, "text": "x"}
    else:
        message["text"] = {"body": "hola"}
    value: dict[str, Any] = {
        "metadata": {"phone_number_id": phone_number_id},
        "messages": [message],
    }
    if name is not None:
        value["contacts"] = [{"wa_id": sender, "profile": {"name": name}}]
    return {"entry": [{"changes": [{"value": value}]}]}


def post_meta(
    client: TestClient, payload: dict[str, Any], *, secret: str = APP_SECRET, sig: str | None = None
) -> Any:
    body = json.dumps(payload).encode()
    headers = {
        "content-type": "application/json",
        "x-hub-signature-256": sig if sig is not None else meta_signature(body, secret),
    }
    return client.post("/v1/webhooks/meta", content=body, headers=headers)
