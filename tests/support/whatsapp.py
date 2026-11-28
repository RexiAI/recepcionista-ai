"""Fixtures for the missed-call WhatsApp follow-up (spec 006): fakes, builders, signed payloads."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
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
from app.domain.ports import CalendarBookResult, CalendarCancelResult, CalendarSlotsResult
from app.domain.result import Err, Ok
from app.main import create_app
from app.repositories.conversation_store import ConversationStore
from app.repositories.whatsapp_store import WhatsappStore
from tests.support.builders import es_followup, make_tenant_data
from tests.support.db import make_engine

MADRID = ZoneInfo("Europe/Madrid")
NOW = datetime(2026, 11, 30, 9, 0, tzinfo=UTC)
CALLER = "+34600000001"
OWNER = "+34600000009"
TELEPHONY_NUMBER = "+34910000001"
PHONE_NUMBER_ID = "111"
TELEPHONY_TOKEN = "twilio-token"
BASE_URL = "https://example.test"
VERIFY_TOKEN = "vt"
APP_SECRET = "app-secret"
DISPLAY_FORMAT = "preset:es"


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
    """A staff-aware calendar fake that records bookings and cancels."""

    def __init__(self) -> None:
        self.slots: list[Slot] = []
        self.list_error: CalendarError | None = None
        self.book_error: CalendarError | None = None
        self.cancel_error: CalendarError | None = None
        self.booked: list[tuple[Slot, CallerDetails]] = []
        self.cancels: list[str] = []
        # Spec 014: a booking-link tenant must never reach the calendar, so callers assert no list.
        self.listed: list[str | None] = []

    def list_free_slots(
        self, start: datetime, end: datetime, staff_id: str | None = None
    ) -> CalendarSlotsResult:
        self.listed.append(staff_id)
        if self.list_error is not None:
            return Err(self.list_error)
        return Ok([s for s in self.slots if staff_id is None or s.staff_id == staff_id])

    def book(self, slot: Slot, details: CallerDetails) -> CalendarBookResult:
        if self.book_error is not None:
            return Err(self.book_error)
        self.booked.append((slot, details))
        return Ok(f"evt-{len(self.booked)}")

    def cancel(self, booking_ref: str) -> CalendarCancelResult:
        self.cancels.append(booking_ref)
        if self.cancel_error is not None:
            return Err(self.cancel_error)
        return Ok(None)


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
    conversations: ConversationStore
    session: Session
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


def build_rig(session: Session, **overrides: Any) -> WaRig:
    config = TenantConfig.model_validate(wa_data(**overrides))
    calendar = FakeCalendar()
    messaging = InMemoryMessagingGateway()
    sms = InMemorySmsGateway(country="ES")
    tenant = TenantContainer(
        config=config, calendar=calendar, messaging=messaging, sms=sms, voice=None
    )
    return WaRig(
        tenant=tenant,
        calendar=calendar,
        messaging=messaging,
        sms=sms,
        store=WhatsappStore(session),
        conversations=ConversationStore(session),
        session=session,
    )


@contextmanager
def wa_rig(tmp_path: Path, **overrides: Any) -> Iterator[WaRig]:
    engine = make_engine(f"sqlite:///{tmp_path / 'wa.db'}")
    with Session(engine) as session:
        yield build_rig(session, **overrides)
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
    others: list[WaRig] = field(default_factory=list)


@contextmanager
def wa_app(
    tmp_path: Path,
    *,
    twilio_token: str | None = TELEPHONY_TOKEN,
    verify_token: str | None = VERIFY_TOKEN,
    app_secret: str | None = APP_SECRET,
    base_url: str | None = BASE_URL,
    extra_tenants: Sequence[dict[str, Any]] = (),
    **overrides: Any,
) -> Iterator[HttpRig]:
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'app.db'}",
        webhook_secret="s",
        telephony_auth_token=twilio_token,
        messaging_verify_token=verify_token,
        messaging_app_secret=app_secret,
        public_base_url=base_url,
    )
    engine = make_engine(settings.database_url)
    with Session(engine) as session:
        others = [build_rig(session, **extra) for extra in extra_tenants]
        yield from _serve(settings, build_rig(session, **overrides), others)
    engine.dispose()


def _serve(settings: Settings, rig: WaRig, others: list[WaRig]) -> Iterator[HttpRig]:
    configs = {r.tenant.config.tenant_id: r.tenant.config for r in [rig, *others]}
    container = replace(
        build_container(settings, configs),
        tenants=TenantRegistry([r.tenant for r in [rig, *others]]),
        clock=lambda: rig.now,
    )
    app = create_app(settings=settings, container=container)
    with TestClient(app) as client:
        yield HttpRig(client, rig, others)


def post_twilio(
    client: TestClient,
    path: str,
    params: dict[str, str],
    *,
    token: str = TELEPHONY_TOKEN,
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


def post_meta_raw(client: TestClient, body: bytes, sig: str | None) -> Any:
    """POST ``body`` byte-for-byte with an optional signature header."""
    headers = {"content-type": "application/json"}
    if sig is not None:
        headers["x-hub-signature-256"] = sig
    return client.post("/v1/webhooks/meta", content=body, headers=headers)


def _wrap(value: dict[str, Any], field: str = "messages") -> dict[str, Any]:
    return {"entry": [{"changes": [{"field": field, "value": value}]}]}


def text_payload(
    text: str = "hola",
    *,
    wamid: str = "w1",
    sender: str = "34600000001",
    phone_number_id: str = PHONE_NUMBER_ID,
) -> dict[str, Any]:
    message = {"id": wamid, "from": sender, "type": "text", "text": {"body": text}}
    return _wrap({"metadata": {"phone_number_id": phone_number_id}, "messages": [message]})


def echo_payload(
    text: str = "hola desde la app",
    *,
    wamid: str = "e1",
    customer: str = "34600000001",
    phone_number_id: str = PHONE_NUMBER_ID,
) -> dict[str, Any]:
    echo = {
        "id": wamid,
        "from": "34910000001",
        "to": customer,
        "type": "text",
        "text": {"body": text},
    }
    value = {"metadata": {"phone_number_id": phone_number_id}, "message_echoes": [echo]}
    return _wrap(value, "smb_message_echoes")


def status_payload(phone_number_id: str = PHONE_NUMBER_ID) -> dict[str, Any]:
    value = {
        "metadata": {"phone_number_id": phone_number_id},
        "statuses": [{"id": "s1", "status": "delivered", "recipient_id": "34600000001"}],
    }
    return _wrap(value)


# --- inbox ----------------------------------------------------------------------

TOKEN_A = "token-a-0123456789abcdef0123456789abcdef"
TOKEN_B = "token-b-0123456789abcdef0123456789abcdef"


def sha(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def inbox_handoff(token: str, **extra: Any) -> dict[str, Any]:
    return {"inbox_token_sha256": sha(token), **extra}


def hand_off(rig: WaRig, phone: str, *, hours_ago: float = 1, tenant_id: str = "t1") -> None:
    from app.domain.conversation import Conversation, ConversationState

    at = rig.now - timedelta(hours=hours_ago)
    rig.conversations.save(Conversation(tenant_id, phone, ConversationState.HANDED_OFF, at, at))


def csrf_for(token: str, phone: str) -> str:
    from app.services.inbox import csrf_token

    return csrf_token(sha(token), phone)
