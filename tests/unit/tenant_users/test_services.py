"""Unit tests of the user service, the runtime tenant view, and the read-only Calendly client."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from app.adapters.calendar.calendly_event_types import CalendlyEventTypes
from app.core.user_calendars import UserCalendars
from app.domain.errors import CalendarErrorKind
from app.domain.message_catalog import SPANISH
from app.domain.result import Err, Ok
from app.domain.tenant_user import EventType, UserError
from app.domain.user_menu import MenuError, MenuOption
from app.services.tenant_users import TenantUserService, token_sha256
from app.services.user_runtime import tenant_for_user
from tests.support.calendar_stubs import make_http
from tests.support.tenant_users import (
    EVENT_URI,
    EVENT_URL,
    PHONE,
    CalendlyStub,
    add_user,
    calendars_over,
    user_store,
)
from tests.support.whatsapp import wa_rig


def test_create_returns_the_raw_token_once_and_sends_the_default_menu(tmp_path: Path) -> None:
    with wa_rig(tmp_path) as wa, user_store(tmp_path) as store:
        created = TenantUserService(store).create(wa.tenant, "Ana", PHONE)

        assert isinstance(created, Ok)
        assert created.value.user.page_token_sha256 == token_sha256(created.value.token)
        assert [(m.kind, m.to, m.body) for m in wa.messaging.messages] == [
            ("buttons", PHONE, SPANISH.menu_body)
        ]


def test_create_error_sends_nothing(tmp_path: Path) -> None:
    with wa_rig(tmp_path) as wa, user_store(tmp_path) as store:
        created = TenantUserService(store).create(wa.tenant, "", PHONE)

        assert created == Err(UserError.EMPTY_NAME)
        assert wa.messaging.messages == []


def test_open_page_needs_the_exact_token(tmp_path: Path) -> None:
    with user_store(tmp_path) as store:
        user = add_user(store, digest=token_sha256("secret"))
        service = TenantUserService(store)

        assert service.open_page("t1", user.id, "secret") == user
        assert service.open_page("t1", user.id, "secreT") is None
        assert service.open_page("t1", user.id, "") is None
        assert service.open_page("t1", 999, "secret") is None


def test_save_menu_reports_the_error_and_keeps_the_stored_menu(tmp_path: Path) -> None:
    with user_store(tmp_path) as store:
        user = add_user(store)
        service = TenantUserService(store)

        failed = service.save_menu(user, "Hola", [MenuOption("menu:x", "X")])

        assert failed is MenuError.UNKNOWN_ACTION
        assert store.get("t1", user.id) == user


def test_tenant_view_is_unchanged_without_an_event_type(tmp_path: Path) -> None:
    with wa_rig(tmp_path) as wa, user_store(tmp_path) as store:
        user = add_user(store)

        assert tenant_for_user(wa.tenant, user, calendars_over(CalendlyStub())) is wa.tenant


def test_tenant_view_is_unchanged_when_no_gateway_is_reachable(tmp_path: Path) -> None:
    with wa_rig(tmp_path) as wa, user_store(tmp_path) as store:
        user = replace(add_user(store), calendly_event_type_uri=EVENT_URI)

        assert (
            tenant_for_user(wa.tenant, user, UserCalendars(lambda c: None, lambda c: None))
            is wa.tenant
        )


def test_tenant_view_books_into_the_users_event_type(tmp_path: Path) -> None:
    with wa_rig(tmp_path) as wa, user_store(tmp_path) as store:
        user = replace(add_user(store), calendly_event_type_uri=EVENT_URI)

        view = tenant_for_user(wa.tenant, user, calendars_over(CalendlyStub()))

        assert [(m.provider_id, m.event_type_id) for m in view.config.staff] == [
            (f"user-{user.id}", EVENT_URI)
        ]
        assert view.calendar is not wa.calendar and view.messaging is wa.messaging


def test_event_types_are_listed_with_get_only() -> None:
    stub = CalendlyStub()

    listed = CalendlyEventTypes("k", make_http(stub)).list_event_types()

    assert listed == Ok([EventType("30min", EVENT_URI, EVENT_URL)])
    assert stub.methods == {"GET"}
    assert stub.requests[1].url.params["user"] == "https://api.calendly.com/users/ME"


@pytest.mark.parametrize("body", ["not json", '{"resource": {}}', '{"collection": [{}]}'])
def test_unreadable_upstream_body_is_an_unavailable_error(body: str) -> None:
    listed = CalendlyEventTypes("k", make_http(CalendlyStub(200, body))).list_event_types()

    assert isinstance(listed, Err) and listed.error.kind is CalendarErrorKind.UNAVAILABLE


def test_upstream_failure_status_is_an_unavailable_error_without_the_body() -> None:
    listed = CalendlyEventTypes(
        "k", make_http(CalendlyStub(401, "token abc123"))
    ).list_event_types()

    assert isinstance(listed, Err) and "abc123" not in repr(listed)


def test_default_calendars_need_a_calendly_tenant_with_a_credential(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calendars = UserCalendars()
    with wa_rig(tmp_path) as wa:
        in_memory = wa.tenant.config
        calendly = in_memory.model_copy(
            update={
                "calendar": in_memory.calendar.model_copy(
                    update={"provider": "calendly", "api_key_env": "SPEC018_KEY"}
                )
            }
        )
        monkeypatch.delenv("SPEC018_KEY", raising=False)
        assert calendars.event_types(in_memory) is None and calendars.event_types(calendly) is None
        monkeypatch.setenv("SPEC018_KEY", "k")
        assert calendars.event_types(in_memory) is None
        assert (
            calendars.event_types(calendly) is not None and calendars.gateway(calendly) is not None
        )
