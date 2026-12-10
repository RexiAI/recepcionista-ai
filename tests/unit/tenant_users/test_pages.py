"""Page rendering: escaping of every dynamic value and catalogue-only labels."""

from __future__ import annotations

from app.api.user_pages import CalendarPanel, UserPageView, render_user_page, render_users_section
from app.domain.admin_catalog import EN, ES
from app.domain.conversation import MENU_CITA
from app.domain.tenant_user import EventType, TenantUser
from app.domain.user_menu import Menu, MenuOption

EVIL = '"><script>alert(1)</script>'


def user(name: str = EVIL, body: str = EVIL, label: str = EVIL) -> TenantUser:
    menu = Menu(body, (MenuOption(MENU_CITA, label),))
    return TenantUser(1, "t<1>", name, "+34600111222", menu, "h" * 64)


def test_users_section_escapes_name_and_error_and_link() -> None:
    html = render_users_section(EN, "t1", [user()], "csrf", error=EVIL, created=(1, EVIL))

    assert "<script>" not in html and "&lt;script&gt;" in html


def test_user_page_escapes_menu_event_types_and_messages() -> None:
    panel = CalendarPanel("ok", [EventType(EVIL, EVIL, EVIL)])
    view = UserPageView(user(), EVIL, EVIL, panel, notice=EVIL, error=EVIL)

    html = render_user_page(EN, view)

    assert "<script>" not in html and "alert(1)" in html


def test_user_page_uses_the_spanish_catalogue() -> None:
    view = UserPageView(user("Ana", "Hola", "Cita"), "t", "c", CalendarPanel("not_connected"))

    html = render_user_page(ES, view)

    assert ES.save_menu in html and ES.calendly_not_connected in html and "Save menu" not in html


def test_error_codes_map_to_catalogue_messages() -> None:
    assert EN.menu_error("empty_body") == EN.err_menu_body
    assert EN.menu_error("label_too_long") == EN.err_menu_label
    assert EN.menu_error("too_many_options") == EN.err_menu_options
    assert EN.user_error("duplicate_phone") == EN.err_duplicate_phone
    assert EN.user_error("other") == EN.err_generic
