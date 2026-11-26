"""A configured app instance plus the fakes it was wired with."""

from __future__ import annotations

import hashlib
import hmac
import json
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.adapters.calendar.in_memory import InMemoryCalendarGateway
from app.adapters.sms.in_memory import InMemorySmsGateway
from app.core.config import Settings
from app.core.container import build_container
from app.core.tenant_config import TenantConfig
from app.core.tenant_factories import default_factories
from app.core.tenants import TenantContainer, TenantRegistry, build_tenant_container
from app.main import create_app
from app.repositories.call_sessions import InMemoryCallSessionStore
from tests.support.builders import make_tenant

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


def _calendar_override(
    tenant: TenantContainer, calendar: InMemoryCalendarGateway
) -> dict[str, Any]:
    return {"calendar": calendar} if tenant.config.tenant_id == "default" else {}


@contextmanager
def running_app(
    tmp_path: Path,
    *,
    database_url: str | None = None,
    webhook_secret: str | None = TEST_SECRET,
    owner_phone: str = OWNER_PHONE,
    tenants: Mapping[str, TenantConfig] | None = None,
    calendar: InMemoryCalendarGateway | None = None,
    sms: InMemorySmsGateway | None = None,
    now: datetime | None = None,
) -> Iterator[Rig]:
    """Run the real app against in-memory vendors and a temporary SQLite file."""
    settings = Settings(
        _env_file=None,
        database_url=database_url or f"sqlite:///{tmp_path / 'app.db'}",
        webhook_secret=webhook_secret,
    )
    configs = tenants or {"default": make_tenant(tenant_id="default", owner_phone=owner_phone)}
    calendar_gateway = calendar or InMemoryCalendarGateway(
        slot_length=timedelta(hours=1), timezone=TZ
    )
    sms_gateway = sms or InMemorySmsGateway()
    factories = default_factories()
    containers = [build_tenant_container(c, factories) for c in configs.values()]
    containers = [
        replace(c, sms=sms_gateway, **_calendar_override(c, calendar_gateway)) for c in containers
    ]
    container = replace(build_container(settings, configs), tenants=TenantRegistry(containers))
    sessions = InMemoryCallSessionStore()
    container = replace(
        container,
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
