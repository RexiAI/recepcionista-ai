"""HTML of the users section and of a user's own page: escaped values, catalogue labels."""

from __future__ import annotations

from dataclasses import dataclass, field
from html import escape
from urllib.parse import quote

from app.api.admin_pages import BASE, page
from app.domain.admin_catalog import AdminStrings
from app.domain.conversation import MENU_CITA, MENU_OTRO, MENU_RESERVA
from app.domain.tenant_user import EventType, TenantUser

ACTION_FIELDS = (
    ("label_cita", MENU_CITA),
    ("label_reserva", MENU_RESERVA),
    ("label_otro", MENU_OTRO),
)


def user_path(tenant_id: str, user_id: int) -> str:
    return f"{BASE}/{quote(tenant_id)}/users/{user_id}"


def _hidden(csrf: str) -> str:
    return f'<input type="hidden" name="csrf" value="{escape(csrf)}">'


def _field(label: str, control_id: str, control: str) -> str:
    return f'<div class="field"><label for="{control_id}">{escape(label)}</label>{control}</div>'


def render_users_section(
    strings: AdminStrings,
    tenant_id: str,
    users: list[TenantUser],
    csrf: str,
    *,
    error: str | None = None,
    created: tuple[int, str] | None = None,
) -> str:
    """``created`` is ``(user_id, raw_token)`` of a user created by this very request."""
    items = "".join(f"<li>{escape(u.name)} — {escape(u.phone)}</li>" for u in users)
    listing = f"<ul>{items}</ul>" if items else f"<p>{escape(strings.no_users)}</p>"
    notice = f'<p class="error" role="alert">{escape(error)}</p>' if error else ""
    if created is not None:
        link = f"{user_path(tenant_id, created[0])}?token={quote(created[1])}"
        notice += (
            f'<p class="notice" role="status">{escape(strings.user_link)}: '
            f'<a href="{escape(link)}">{escape(link)}</a></p>'
        )
    form = (
        f'<form method="post" action="{BASE}/{escape(quote(tenant_id))}/users">{_hidden(csrf)}'
        + _field(strings.user_name, "user_name", '<input type="text" id="user_name" name="name">')
        + _field(
            strings.user_phone, "user_phone", '<input type="text" id="user_phone" name="phone">'
        )
        + f'<button type="submit">{escape(strings.add_user)}</button></form>'
    )
    return f"<section><h2>{escape(strings.users_title)}</h2>{notice}{listing}{form}</section>"


@dataclass(frozen=True)
class CalendarPanel:
    """``state`` is ``not_connected``, ``error`` or ``ok`` (then ``event_types`` is the list)."""

    state: str
    event_types: list[EventType] = field(default_factory=list)


@dataclass(frozen=True)
class UserPageView:
    user: TenantUser
    token: str
    csrf: str
    calendar: CalendarPanel
    notice: str | None = None
    error: str | None = None


def _label_fields(strings: AdminStrings, user: TenantUser) -> str:
    return "".join(
        _field(
            getattr(strings, f"action_{name.removeprefix('label_')}"),
            name,
            f'<input type="text" id="{name}" name="{name}" maxlength="20" '
            f'value="{escape(user.menu.label_of(option_id))}">',
        )
        for name, option_id in ACTION_FIELDS
    )


def _menu_form(strings: AdminStrings, view: UserPageView, action: str) -> str:
    body = (
        f'<textarea id="menu_body" name="body" rows="4" maxlength="1024">'
        f"{escape(view.user.menu.body)}</textarea>"
    )
    return (
        f'<form method="post" action="{escape(action)}/menu?token={quote(view.token)}">'
        f"{_hidden(view.csrf)}"
        + _field(strings.menu_body_label, "menu_body", body)
        + f"<p>{escape(strings.action_hint)}</p>{_label_fields(strings, view.user)}"
        + f'<button type="submit">{escape(strings.save_menu)}</button></form>'
    )


def _test_form(strings: AdminStrings, view: UserPageView, action: str) -> str:
    return (
        f'<form method="post" action="{escape(action)}/test-send?token={quote(view.token)}">'
        f'{_hidden(view.csrf)}<button type="submit">{escape(strings.test_send)}</button></form>'
    )


def _choose_form(strings: AdminStrings, view: UserPageView, action: str, item: EventType) -> str:
    chosen = view.user.calendly_event_type_uri == item.uri
    mark = " ✓" if chosen else ""
    return (
        f'<li>{escape(item.name)}{mark}<form method="post" '
        f'action="{escape(action)}/calendar?token={quote(view.token)}">{_hidden(view.csrf)}'
        f'<input type="hidden" name="event_type" value="{escape(item.uri)}">'
        f'<button type="submit">{escape(strings.calendly_choose)}</button></form></li>'
    )


def _calendar(strings: AdminStrings, view: UserPageView, action: str) -> str:
    panel = view.calendar
    if panel.state == "not_connected":
        body = f"<p>{escape(strings.calendly_not_connected)}</p>"
    elif panel.state == "error":
        body = f'<p class="error" role="alert">{escape(strings.calendly_error)}</p>'
    else:
        rows = "".join(_choose_form(strings, view, action, i) for i in panel.event_types)
        body = f"<ul>{rows}</ul>"
    return f"<section><h2>{escape(strings.calendly_title)}</h2>{body}</section>"


def render_user_page(strings: AdminStrings, view: UserPageView) -> str:
    action = user_path(view.user.tenant_id, view.user.id)
    banner = ""
    if view.error:
        banner += f'<p class="error" role="alert">{escape(view.error)}</p>'
    if view.notice:
        banner += f'<p class="notice" role="status">{escape(view.notice)}</p>'
    title = f"{strings.user_page_title}: {view.user.name}"
    body = (
        banner
        + _menu_form(strings, view, action)
        + _test_form(strings, view, action)
        + _calendar(strings, view, action)
    )
    return page(strings, title, body)
