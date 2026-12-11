"""A tenant user's own page, reached with its private token: menu, test send, calendar choice."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse

from app.api.deps import ContainerDep, SettingsDep, TenantUserServiceDep, TenantUserStoreDep
from app.api.errors import ApiError
from app.api.routers.admin.common import PREFIX, origin_allowed, read_form
from app.api.user_pages import ACTION_FIELDS, CalendarPanel, UserPageView, render_user_page
from app.core.container import Container
from app.core.tenants import TenantContainer
from app.domain.admin_catalog import AdminStrings, admin_strings
from app.domain.result import Err
from app.domain.tenant_user import TenantUser
from app.domain.user_menu import MenuOption
from app.services.inbox import csrf_token, valid_csrf
from app.services.tenant_users import send_menu

router = APIRouter(prefix=PREFIX + "/users/{user_id}", tags=["admin"])
Token = Annotated[str | None, Query(max_length=200)]
REJECTED = 422


def _csrf(user: TenantUser) -> str:
    return csrf_token(user.page_token_sha256, f"user:{user.id}")


def _open(
    container: Container,
    service: TenantUserServiceDep,
    tenant_id: str,
    user_id: int,
    token: str | None,
) -> tuple[TenantContainer, TenantUser]:
    tenant = container.tenants.by_tenant_id(tenant_id)
    user = service.open_page(tenant_id, user_id, token) if tenant else None
    if tenant is None or user is None:
        raise ApiError(404, "NOT_FOUND", "not found")
    return tenant, user


def _panel(container: Container, tenant: TenantContainer) -> CalendarPanel:
    source = container.user_calendars.event_types(tenant.config)
    if source is None:
        return CalendarPanel("not_connected")
    listed = source.list_event_types()
    return CalendarPanel("error") if isinstance(listed, Err) else CalendarPanel("ok", listed.value)


def _view(
    container: Container, tenant: TenantContainer, user: TenantUser, token: str
) -> UserPageView:
    return UserPageView(user, token, _csrf(user), _panel(container, tenant))


def _respond(
    strings: AdminStrings,
    view: UserPageView,
    *,
    status: int = 200,
    notice: str | None = None,
    error: str | None = None,
) -> HTMLResponse:
    shown = UserPageView(view.user, view.token, view.csrf, view.calendar, notice, error)
    return HTMLResponse(render_user_page(strings, shown), status_code=status)


def _guard_post(
    request: Request, settings: SettingsDep, user: TenantUser, form: dict[str, list[str]]
) -> None:
    provided = form.get("csrf", [None])[0]
    if not origin_allowed(request, settings) or not valid_csrf(
        user.page_token_sha256, f"user:{user.id}", provided
    ):
        raise ApiError(403, "INVALID_CSRF", "invalid form token")


@router.get("", response_class=HTMLResponse)
def user_page(
    tenant_id: str,
    user_id: int,
    container: ContainerDep,
    service: TenantUserServiceDep,
    token: Token = None,
) -> HTMLResponse:
    tenant, user = _open(container, service, tenant_id, user_id, token)
    strings = admin_strings(tenant.config.locale)
    return _respond(strings, _view(container, tenant, user, token or ""))


@router.post("/menu", response_class=HTMLResponse)
async def save_menu(
    tenant_id: str,
    user_id: int,
    request: Request,
    container: ContainerDep,
    settings: SettingsDep,
    service: TenantUserServiceDep,
    store: TenantUserStoreDep,
    token: Token = None,
) -> HTMLResponse:
    tenant, user = _open(container, service, tenant_id, user_id, token)
    form = await read_form(request)
    _guard_post(request, settings, user, form)
    strings = admin_strings(tenant.config.locale)
    options = [
        MenuOption(option_id, form.get(name, [""])[0])
        for name, option_id in ACTION_FIELDS
        if form.get(name, [""])[0].strip()
    ]
    failed = service.save_menu(user, form.get("body", [""])[0], options)
    fresh = store.get(tenant_id, user_id) or user
    view = _view(container, tenant, fresh, token or "")
    if failed is not None:
        return _respond(strings, view, status=REJECTED, error=strings.menu_error(failed.value))
    return _respond(strings, view, notice=strings.menu_saved)


@router.post("/test-send", response_class=HTMLResponse)
async def test_send(
    tenant_id: str,
    user_id: int,
    request: Request,
    container: ContainerDep,
    settings: SettingsDep,
    service: TenantUserServiceDep,
    token: Token = None,
) -> HTMLResponse:
    tenant, user = _open(container, service, tenant_id, user_id, token)
    _guard_post(request, settings, user, await read_form(request))
    strings = admin_strings(tenant.config.locale)
    view = _view(container, tenant, user, token or "")
    if send_menu(tenant, user):
        return _respond(strings, view, notice=strings.test_sent)
    return _respond(strings, view, status=502, error=strings.test_not_sent)


@router.post("/calendar", response_class=HTMLResponse)
async def choose_event_type(
    tenant_id: str,
    user_id: int,
    request: Request,
    container: ContainerDep,
    settings: SettingsDep,
    service: TenantUserServiceDep,
    store: TenantUserStoreDep,
    token: Token = None,
) -> HTMLResponse:
    tenant, user = _open(container, service, tenant_id, user_id, token)
    form = await read_form(request)
    _guard_post(request, settings, user, form)
    strings = admin_strings(tenant.config.locale)
    view = _view(container, tenant, user, token or "")
    chosen = next(
        (i for i in view.calendar.event_types if i.uri == form.get("event_type", [""])[0]), None
    )
    if chosen is None:
        return _respond(strings, view, status=REJECTED, error=strings.err_calendly_choice)
    store.update_calendly(tenant_id, user_id, chosen.uri, chosen.scheduling_url)
    fresh = _view(container, tenant, store.get(tenant_id, user_id) or user, token or "")
    return _respond(strings, fresh, notice=strings.calendly_selected)
