"""Spec 018 AC-018-40/41: admin creates a user, the user books through the chosen event type.

Runs against the Calendly sandbox with the in-memory messaging adapter; skipped (with the names
of the missing variables) when the sandbox credentials are absent.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlmodel import Session

from app.core.db import engine_for
from app.domain.conversation import MENU_CITA
from app.domain.whatsapp import InboundMessage
from app.repositories.conversation_store import ConversationStore
from app.repositories.tenant_users import SqliteTenantUserStore
from app.repositories.whatsapp_store import WhatsappStore
from app.services.whatsapp_conversation import InboundConversationService
from app.services.whatsapp_inbound import InboundReplyRouter
from tests.e2e.harness import (
    BOOKING_DOMAIN,
    CALENDAR_KEY_SECONDARY,
    CALENDLY_EVENT,
    RECIPIENT,
    cancel_quietly,
)
from tests.e2e.providers import CalendlyApi
from tests.e2e.support import require_env
from tests.support.admin import ORIGIN, AdminRig, admin_rig, tenant_yaml
from tests.support.tenant_users import messages_of

pytestmark = pytest.mark.e2e


def calendly_yaml(event_type: str) -> str:
    """The admin test tenant, switched to the Calendly sandbox account."""
    text = tenant_yaml()
    text = text.replace(
        "calendar:\n  provider: in_memory\n",
        f"calendar:\n  provider: calendly\n  api_key_env: {CALENDAR_KEY_SECONDARY}\n"
        f"  booking_email_domain: {BOOKING_DOMAIN}\n",
    )
    return text.replace(
        "    provider_id: juan\n", f"    provider_id: juan\n    event_type_id: {event_type}\n"
    ).replace("    provider_id: ana\n", f"    provider_id: ana\n    event_type_id: {event_type}\n")


def customer_says(rig: AdminRig, phone: str, wamid: str, text: str, reply_id: str | None) -> None:
    app = rig.client.app
    tenant = app.state.container.tenants.by_tenant_id("acme")  # type: ignore[attr-defined]
    url = app.state.settings.database_url  # type: ignore[attr-defined]
    with Session(engine_for(url)) as session:
        service = InboundConversationService(
            WhatsappStore(session),
            ConversationStore(session),
            lambda: datetime.now(UTC) + timedelta(hours=1),
            InboundReplyRouter(
                WhatsappStore(session), lambda: datetime.now(UTC) + timedelta(hours=1)
            ),
            SqliteTenantUserStore(session),
            app.state.container.user_calendars,  # type: ignore[attr-defined]
        )
        service.handle(tenant, InboundMessage(wamid, phone, text, reply_id))


@pytest.fixture
def sandbox(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[AdminRig, CalendlyApi, str]]:
    env = require_env(CALENDAR_KEY_SECONDARY, CALENDLY_EVENT, RECIPIENT)
    api = CalendlyApi(env[CALENDAR_KEY_SECONDARY])
    texts = {"acme": calendly_yaml(env[CALENDLY_EVENT])}
    with admin_rig(tmp_path, monkeypatch, texts) as rig:
        yield rig, api, env[RECIPIENT]
        email = f"{env[RECIPIENT].removeprefix('+')}@{BOOKING_DOMAIN}"
        for event in api.events_for(email):
            cancel_quietly(api.cancel_event, event)


def test_ac_018_40_end_to_end_with_calendly_sandbox(
    sandbox: tuple[AdminRig, CalendlyApi, str],
) -> None:
    rig, api, phone = sandbox
    rig.login()
    created = rig.client.post(
        "/v1/admin/acme/users",
        data={"csrf": rig.csrf(), "name": "E2E", "phone": phone},
        headers={"origin": ORIGIN},
    )
    assert created.status_code == 200
    assert [(m.kind, m.to) for m in messages_of(rig)] == [("buttons", phone)]

    customer_says(rig, phone, "e1", "hola", None)
    customer_says(rig, phone, "e2", "Cita", MENU_CITA)
    offered = messages_of(rig)[-1]
    assert offered.kind == "list"
    customer_says(rig, phone, "e3", "slot", offered.rows[0].id)
    customer_says(rig, phone, "e4", "Sí", messages_of(rig)[-1].buttons[0].id)

    email = f"{phone.removeprefix('+')}@{BOOKING_DOMAIN}"
    assert api.events_for(email), "no booking exists in the Calendly sandbox"
