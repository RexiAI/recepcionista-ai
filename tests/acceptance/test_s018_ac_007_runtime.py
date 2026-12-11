"""Spec 018 AC-007 (scenarios AC-018-37 .. 39) — the runtime menu comes from the user record."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

from sqlmodel import Session

from app.core.db import engine_for
from app.domain.conversation import MENU_CITA, MENU_OTRO
from app.domain.message_catalog import SPANISH
from app.domain.user_menu import Menu, MenuOption
from app.repositories.tenant_users import SqliteTenantUserStore
from tests.support.tenant_users import EVENT_URI, CalendlyStub, add_user, calendars_over
from tests.support.whatsapp import CALLER, HttpRig, meta_payload, post_meta, text_payload, wa_app

OTHER = "34600000002"
USER_MENU = Menu("Buenas", (MenuOption(MENU_CITA, "Pedir cita"), MenuOption(MENU_OTRO, "Hablar")))
CALENDAR = {"provider": "in_memory", "booking_email_domain": "book.example.com"}


def register(rig: HttpRig, **extra: Any) -> None:
    """Add the user with phone CALLER to the app's database."""
    url = rig.client.app.state.settings.database_url  # type: ignore[attr-defined]
    with Session(engine_for(url)) as session:
        user = add_user(SqliteTenantUserStore(session), "t1", "Ana", CALLER, USER_MENU)
        if extra.get("event_type"):
            SqliteTenantUserStore(session).update_calendly("t1", user.id, extra["event_type"], "s")


def test_ac_018_37_user_phone_gets_user_menu(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        register(rig)

        post_meta(rig.client, text_payload("hola"))

        sent = rig.wa.messaging.messages
    assert [(m.kind, m.to, m.body) for m in sent] == [("buttons", CALLER, "Buenas")]
    assert [(b.id, b.title) for b in sent[0].buttons] == [
        (MENU_CITA, "Pedir cita"),
        (MENU_OTRO, "Hablar"),
    ]


def test_ac_018_38_non_user_phone_keeps_catalog_menu(tmp_path: Path) -> None:
    with wa_app(tmp_path) as rig:
        register(rig)

        post_meta(rig.client, text_payload("hola", sender=OTHER))

        sent = rig.wa.messaging.messages
    assert [(m.kind, m.to, m.body) for m in sent] == [("buttons", f"+{OTHER}", SPANISH.menu_body)]
    assert [b.title for b in sent[0].buttons] == [
        SPANISH.menu_cita,
        SPANISH.menu_reserva,
        SPANISH.menu_otro,
    ]


def test_ac_018_39_menu_cita_books_with_the_users_event_type(tmp_path: Path) -> None:
    stub = CalendlyStub()
    with wa_app(tmp_path, calendar=CALENDAR) as rig:
        app = rig.client.app
        app.state.container = replace(app.state.container, user_calendars=calendars_over(stub))  # type: ignore[attr-defined]
        register(rig, event_type=EVENT_URI)
        client, sent = rig.client, rig.wa.messaging.messages

        post_meta(client, text_payload("hola", wamid="w1"))
        post_meta(client, meta_payload(wamid="w2", reply_id=MENU_CITA))
        slot_id = sent[-1].rows[0].id
        post_meta(client, meta_payload(wamid="w3", reply_id=slot_id))
        post_meta(client, meta_payload(wamid="w4", reply_id=sent[-1].buttons[0].id))

    gets = [r for r in stub.requests if r.method == "GET" and "available" in r.url.path]
    posts = [r for r in stub.requests if r.method == "POST"]
    assert gets and all(r.url.params["event_type"] == EVENT_URI for r in gets)
    assert len(posts) == 1 and posts[0].url.path == "/invitees"
    assert b'"event_type":"' + EVENT_URI.encode() in posts[0].content.replace(b" ", b"")
