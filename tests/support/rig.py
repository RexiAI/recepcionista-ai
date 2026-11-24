"""A configured app instance plus the fakes it was wired with."""

from __future__ import annotations

import hashlib
import hmac
import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.adapters.calendar.in_memory import InMemoryCalendarGateway
from app.adapters.sms.in_memory import InMemorySmsGateway
from app.adapters.voice.retell import RetellVoicePlatform
from app.adapters.voice.vapi import VapiVoicePlatform
from app.core.config import Settings
from app.core.container import Container
from app.main import create_app
from app.repositories.call_sessions import InMemoryCallSessionStore

TZ = ZoneInfo("America/New_York")
OWNER_PHONE = "+13055550199"
TEST_SECRET = "test-webhook-secret"


@dataclass
class Rig:
    """Everything a test needs to drive the HTTP surface and inspect the fakes."""

    client: TestClient
    settings: Settings
    calendar: InMemoryCalendarGateway
    sms: InMemorySmsGateway
    sessions: InMemoryCallSessionStore


def sign(body: bytes, secret: str) -> str:
    """Compute the webhook signature header value for ``body``."""
    digest = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def post_signed(client: TestClient, path: str, payload: dict[str, Any], secret: str | None) -> Any:
    """POST ``payload`` as JSON, signing the exact bytes sent."""
    body = json.dumps(payload).encode()
    headers = {"content-type": "application/json"}
    if secret is not None:
        headers["x-webhook-signature"] = sign(body, secret)
    return client.post(path, content=body, headers=headers)


@contextmanager
def running_app(
    tmp_path: Path,
    *,
    database_url: str | None = None,
    webhook_secret: str | None = TEST_SECRET,
    owner_phone: str = OWNER_PHONE,
    calendar: InMemoryCalendarGateway | None = None,
    sms: InMemorySmsGateway | None = None,
    now: datetime | None = None,
) -> Iterator[Rig]:
    """Run the real app against in-memory vendors and a temporary SQLite file."""
    settings = Settings(
        _env_file=None,
        database_url=database_url or f"sqlite:///{tmp_path / 'app.db'}",
        owner_phone=owner_phone,
        webhook_secret=webhook_secret,
    )
    calendar_gateway = calendar or InMemoryCalendarGateway(
        slot_length=timedelta(hours=1), timezone=TZ
    )
    sms_gateway = sms or InMemorySmsGateway()
    sessions = InMemoryCallSessionStore()
    container = Container(
        voices={"retell": RetellVoicePlatform(), "vapi": VapiVoicePlatform()},
        calendar=calendar_gateway,
        sms=sms_gateway,
        sessions=sessions,
        clock=lambda: now or datetime.now(tz=timezone.utc),
    )
    app = create_app(settings=settings, container=container)
    with TestClient(app) as client:
        yield Rig(
            client=client,
            settings=settings,
            calendar=calendar_gateway,
            sms=sms_gateway,
            sessions=sessions,
        )
