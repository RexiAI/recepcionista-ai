"""Fixtures for the self-hosted voice platform (spec 010): tenant data, fakes, a call rig."""

from __future__ import annotations

import copy
import os
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.adapters.messaging.in_memory import InMemoryMessagingGateway
from app.adapters.sms.in_memory import InMemorySmsGateway
from app.core.config import Settings
from app.core.container import build_container
from app.core.tenant_config import TenantConfig
from app.core.tenants import TenantContainer, TenantRegistry
from app.main import create_app
from app.repositories.call_sessions import InMemoryCallSessionStore
from tests.support.builders import make_tenant_data
from tests.support.dates import future_slot
from tests.support.db import make_engine
from tests.support.rig import TEST_SECRET
from tests.support.whatsapp import BASE_URL, TELEPHONY_TOKEN, FakeCalendar

MADRID = ZoneInfo("Europe/Madrid")
VOICE_NUMBER = "+34910000002"
OWNER = "+34612345678"
CALLER = "+34600000001"
SELFHOSTED_TOKEN_ENV = "S010_TELEPHONY_AUTH_TOKEN"
TENANT_TELEPHONY_TOKEN = "tenant-twilio-token"
MEDIA_URL = "wss://voice.example.test/media"
SECRET_ENV = {
    "S010_TELEPHONY_ACCOUNT_SID": "AC-secret-sid-value",
    SELFHOSTED_TOKEN_ENV: TENANT_TELEPHONY_TOKEN,
    "S010_STT_API_KEY": "deepgram-secret-value",
    "S010_LLM_API_KEY": "deepseek-secret-value",
    "S010_LLM_FALLBACK_API_KEY": "groq-secret-value",
    "S010_TTS_CREDENTIALS": "google-secret-value",
}


def selfhosted_block() -> dict[str, Any]:
    return {
        "telephony": {
            "provider": "twilio",
            "account_sid_env": "S010_TELEPHONY_ACCOUNT_SID",
            "auth_token_env": SELFHOSTED_TOKEN_ENV,
        },
        "stt": {"provider": "deepgram", "model": "nova-3", "api_key_env": "S010_STT_API_KEY"},
        "llm": {
            "provider": "deepseek",
            "model": "deepseek-flash",
            "api_key_env": "S010_LLM_API_KEY",
        },
        "tts": {
            "provider": "google",
            "voices": {"es": "es-ES-Neural2-A", "en": "en-US-Neural2-C"},
            "credentials_env": "S010_TTS_CREDENTIALS",
        },
    }


def sh_data(**overrides: Any) -> dict[str, Any]:
    """Raw data of a Spanish ``ai_voice`` tenant on the selfhosted platform (90 min plan)."""
    values: dict[str, Any] = {
        "tenant_id": "sh",
        "country": "ES",
        "locale": "es-ES",
        "timezone": "Europe/Madrid",
        "owner_phone": OWNER,
        "voice": {
            "provider": "selfhosted",
            "phone_number": VOICE_NUMBER,
            "selfhosted": selfhosted_block(),
        },
        "whatsapp": {
            "provider": "in_memory",
            "phone_number_id": "2002",
            "templates": {"missed_call_followup": "missed_call_v1"},
        },
        "plan": {
            "id": "es_whatsapp_voice_60",
            "voice_minutes_per_month": 90,
            "whatsapp_followups_per_month": 30,
        },
    }
    values.update(overrides)
    return make_tenant_data(**values)


def sh_config(**overrides: Any) -> TenantConfig:
    return TenantConfig.model_validate(sh_data(**overrides))


def with_selfhosted(path: str, value: Any) -> dict[str, Any]:
    """``sh_data`` with the dotted key under ``voice.selfhosted`` replaced (None deletes it)."""
    data = sh_data()
    node = data["voice"]["selfhosted"]
    *parents, leaf = path.split(".")
    for part in parents:
        node = node[part]
    if value is None:
        del node[leaf]
    else:
        node[leaf] = value
    return data


def clone(data: dict[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(data)


@contextmanager
def secret_env() -> Iterator[dict[str, str]]:
    """Set every vendor secret env var for the duration of the block."""
    previous = {k: os.environ.get(k) for k in SECRET_ENV}
    os.environ.update(SECRET_ENV)
    try:
        yield dict(SECRET_ENV)
    finally:
        for key, old in previous.items():
            if old is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = old


class NowBox:
    """A settable wall clock; callable, so it plugs in as a ``Callable[[], datetime]``."""

    def __init__(self) -> None:
        self.now = datetime(2026, 11, 30, 9, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


@dataclass
class ShRig:
    client: TestClient
    tenant: TenantContainer
    calendar: FakeCalendar
    messaging: InMemoryMessagingGateway
    sms: InMemorySmsGateway
    sessions: InMemoryCallSessionStore
    session: Session
    clock: Any = field(default_factory=lambda: NowBox())

    @property
    def now(self) -> datetime:
        return self.clock.now  # type: ignore[no-any-return]


@contextmanager
def sh_app(
    tmp_path: Path,
    *,
    media_url: str | None = MEDIA_URL,
    calendar: FakeCalendar | None = None,
    **overrides: Any,
) -> Iterator[ShRig]:
    """The real app with one selfhosted tenant on fakes; tenant Twilio token set in the env."""
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'sh.db'}",
        webhook_secret=TEST_SECRET,
        telephony_auth_token=TELEPHONY_TOKEN,
        public_base_url=BASE_URL,
        voice_media_stream_url=media_url,
    )
    config = sh_config(**overrides)
    calendar = calendar if calendar is not None else FakeCalendar()
    messaging = InMemoryMessagingGateway()
    sms = InMemorySmsGateway(country="ES")
    tenant = TenantContainer(config, calendar, messaging, sms, voice=None)
    sessions = InMemoryCallSessionStore()
    engine = make_engine(settings.database_url)
    with secret_env(), Session(engine) as session:
        base = build_container(settings, {config.tenant_id: config})
        now = NowBox()
        container = replace(base, tenants=TenantRegistry([tenant]), sessions=sessions, clock=now)
        with TestClient(create_app(settings=settings, container=container)) as client:
            yield ShRig(client, tenant, calendar, messaging, sms, sessions, session, now)
    engine.dispose()


def madrid(day: int, hour: int) -> datetime:
    return datetime(2026, 12, day, hour, 0, tzinfo=MADRID)


def one_hour(start: datetime) -> timedelta:
    return start + timedelta(hours=1) - start


# --- LLM fake ---------------------------------------------------------------------

GATE_TIMEOUT_SECONDS = 10.0


class ScriptedLlm:
    """An ``LlmClient`` that replays canned replies and records the messages it was shown.

    With a ``gate`` the reply is held in flight until the test sets it — that is how a test
    barges in while the model is still thinking. The wait is bounded so a stuck test fails
    instead of hanging forever.
    """

    def __init__(self, replies: list[Any], gate: threading.Event | None = None) -> None:
        self._replies = list(replies)
        self._gate = gate
        self.started = threading.Event()
        self.seen: list[list[dict[str, Any]]] = []

    def build_request(self, messages: list[dict[str, Any]]) -> dict[str, Any]:
        return {"messages": messages}

    def complete(self, messages: list[dict[str, Any]]) -> Any:
        self.seen.append(list(messages))
        reply = self._replies.pop(0)
        self.started.set()
        if self._gate is not None and not self._gate.wait(GATE_TIMEOUT_SECONDS):
            raise TimeoutError("the scripted LLM was never released")
        return reply


class FakeClock:
    """A settable monotonic clock in seconds."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def slot_fixture(day: int, hour: int) -> Any:
    from app.domain.events import Slot

    start = future_slot(hour, MADRID, day)
    return Slot(start=start, end=start + timedelta(hours=1))
