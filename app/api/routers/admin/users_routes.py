"""Admin: create a tenant user (list and form live on the settings page)."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app.api.deps import ContainerDep, SettingsDep, TenantUserServiceDep, TenantUserStoreDep
from app.api.errors import ApiError
from app.api.routers.admin.common import (
    PREFIX,
    AuthDep,
    origin_allowed,
    owned,
    read_form,
    session_for,
    users_html,
)
from app.api.routers.admin.settings_routes import admin_page
from app.domain.admin_catalog import admin_strings
from app.domain.result import Err

router = APIRouter(prefix=PREFIX, tags=["admin"])
INVALID_INPUT_STATUS = 422


@router.post("/users", response_class=HTMLResponse)
async def create_user(
    tenant_id: str,
    request: Request,
    container: ContainerDep,
    settings: SettingsDep,
    auth: AuthDep,
    service: TenantUserServiceDep,
    store: TenantUserStoreDep,
) -> HTMLResponse:
    session = session_for(request, tenant_id, auth)
    tenant = owned(container, tenant_id)
    form = await read_form(request)
    if not origin_allowed(request, settings) or not auth.valid_csrf(
        session, form.get("csrf", [None])[0]
    ):
        raise ApiError(403, "INVALID_CSRF", "invalid form token")
    csrf = auth.csrf_token(session)
    created = service.create(tenant, form.get("name", [""])[0], form.get("phone", [""])[0])
    if isinstance(created, Err):
        message = admin_strings(tenant.config.locale).user_error(created.error.value)
        listing = users_html(tenant, store, csrf, error=message)
        return admin_page(tenant, settings, csrf, status=INVALID_INPUT_STATUS, users=listing)
    shown = (created.value.user.id, created.value.token)
    return admin_page(tenant, settings, csrf, users=users_html(tenant, store, csrf, created=shown))
