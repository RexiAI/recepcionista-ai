"""Builders for the admin-created-user tests (spec 018)."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx
from sqlmodel import Session

from app.adapters.calendar.calendly import CalendlyCalendarGateway
from app.adapters.calendar.calendly_event_types import CalendlyEventTypes
from app.adapters.messaging.in_memory import SentMessage
from app.core.db import engine_for
from app.core.user_calendars import UserCalendars
from app.domain.message_catalog import SPANISH
from app.domain.result import Ok
from app.domain.tenant_user import TenantUser
from app.domain.user_menu import Menu, default_menu
from app.repositories.tenant_users import SqliteTenantUserStore
from app.services.tenant_users import token_sha256
from tests.support.admin import ORIGIN, AdminRig
from tests.support.calendar_stubs import make_http
from tests.support.dates import future_day
from tests.support.db import make_engine

PHONE = "+34600111222"
DEFAULT = default_menu(SPANISH)


@contextmanager
def user_store(tmp_path: Path) -> Iterator[SqliteTenantUserStore]:
    engine = make_engine(f"sqlite:///{tmp_path / 'users.db'}")
    with Session(engine) as session:
        yield SqliteTenantUserStore(session)
    engine.dispose()


def add_user(
    store: SqliteTenantUserStore,
    tenant_id: str = "t1",
    name: str = "Ana",
    phone: str = PHONE,
    menu: Menu = DEFAULT,
    digest: str = "d" * 64,
) -> TenantUser:
    created = store.create(tenant_id, name, phone, menu, digest)
    assert isinstance(created, Ok)
    return created.value


# --- HTTP rig (admin app) --------------------------------------------------------

TOKEN = "raw-user-token-0123456789"
EVENT_URI = "https://api.calendly.com/event_types/E1"
EVENT_URL = "https://calendly.com/acme/30min"
ME_URI = "https://api.calendly.com/users/ME"
CSRF_FIELD = re.compile(r'name="csrf" value="([^"]+)"')


class CalendlyStub:
    """An ``httpx`` handler that answers the read-only Calendly endpoints and records requests."""

    def __init__(self, status: int = 200, body: str | None = None) -> None:
        self.status = status
        self.body = body
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.body is not None:
            return httpx.Response(self.status, text=self.body)
        if request.url.path == "/users/me":
            return httpx.Response(200, json={"resource": {"uri": ME_URI}})
        if request.url.path == "/event_types":
            item = {"name": "30min", "uri": EVENT_URI, "scheduling_url": EVENT_URL}
            return httpx.Response(200, json={"collection": [item]})
        if request.url.path == "/event_type_available_times":
            start = {"start_time": f"{future_day()}T09:00:00.000000Z"}
            return httpx.Response(200, json={"collection": [start]})
        return httpx.Response(
            201, json={"resource": {"uri": "https://api.calendly.com/invitees/I"}}
        )

    @property
    def methods(self) -> set[str]:
        return {r.method for r in self.requests}


def calendars_over(stub: CalendlyStub) -> UserCalendars:
    return UserCalendars(
        event_types=lambda config: CalendlyEventTypes("k", make_http(stub)),
        gateway=lambda config: CalendlyCalendarGateway(config, "k", make_http(stub)),
    )


def connect_calendly(rig: AdminRig, stub: CalendlyStub | None) -> None:
    """Replace the app's calendar access; ``None`` means no credential is configured."""
    app = rig.client.app
    calendars = calendars_over(stub) if stub else UserCalendars(lambda c: None, lambda c: None)
    app.state.container = replace(app.state.container, user_calendars=calendars)  # type: ignore[attr-defined]


@contextmanager
def app_store(rig: AdminRig) -> Iterator[SqliteTenantUserStore]:
    url = rig.client.app.state.settings.database_url  # type: ignore[attr-defined]
    with Session(engine_for(url)) as session:
        yield SqliteTenantUserStore(session)


def messages_of(rig: AdminRig, tenant_id: str = "acme") -> list[SentMessage]:
    tenant = rig.client.app.state.container.tenants.by_tenant_id(tenant_id)  # type: ignore[attr-defined]
    return list(tenant.messaging.messages)


def seed_user(
    rig: AdminRig,
    tenant_id: str = "acme",
    name: str = "Ana",
    phone: str = PHONE,
    menu: Menu = DEFAULT,
) -> TenantUser:
    with app_store(rig) as store:
        return add_user(store, tenant_id, name, phone, menu, token_sha256(TOKEN))


def user_url(user: TenantUser, tenant_id: str = "acme", token: str | None = TOKEN) -> str:
    suffix = f"?token={token}" if token is not None else ""
    return f"/v1/admin/{tenant_id}/users/{user.id}{suffix}"


def page_csrf(rig: AdminRig, user: TenantUser) -> str:
    found = CSRF_FIELD.search(rig.client.get(user_url(user)).text)
    assert found is not None
    return found.group(1)


def post_user(
    rig: AdminRig,
    user: TenantUser,
    action: str,
    data: dict[str, str],
    *,
    csrf: str | None = None,
    origin: str | None = ORIGIN,
) -> Any:
    form = {"csrf": csrf if csrf is not None else page_csrf(rig, user), **data}
    headers = {"origin": origin} if origin else {}
    return rig.client.post(
        f"{user_url(user, token=None)}/{action}?token={TOKEN}", data=form, headers=headers
    )
