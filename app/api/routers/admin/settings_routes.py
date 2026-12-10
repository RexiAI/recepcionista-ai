"""Admin settings page: show and save the tenant's editable settings."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, Response

from app.api.admin_pages import render_settings
from app.api.deps import ContainerDep, SettingsDep, TenantUserStoreDep
from app.api.errors import ApiError
from app.api.routers.admin.common import (
    PREFIX,
    AuthDep,
    current,
    origin_allowed,
    owned,
    read_form,
    session_for,
    tenant_file,
    users_html,
)
from app.core.tenants import TenantContainer
from app.domain.admin_catalog import AdminStrings, admin_strings
from app.domain.result import Err
from app.domain.slot_format import ROW_TITLE_TOO_LONG
from app.services.admin_settings import SAVE_FAILED, SaveError, save_settings, unknown_fields

router = APIRouter(prefix=PREFIX, tags=["admin"])


def _form_error(strings: AdminStrings, error: SaveError) -> tuple[str, str | None, str]:
    message = {
        "max_options": strings.err_max_options,
        "staff": strings.err_staff,
        "contact_mode": strings.err_contact_mode,
    }.get(error.field, strings.err_generic)
    if error.field == "display_format":
        message = (
            strings.err_row_title
            if error.code == ROW_TITLE_TOO_LONG
            else strings.err_display_format
        )
    if error.code == SAVE_FAILED:
        message = strings.err_save_failed
    return error.field, error.code, message


def admin_page(
    tenant: TenantContainer,
    settings: SettingsDep,
    csrf: str,
    *,
    restart: bool = False,
    error: SaveError | None = None,
    status: int = 200,
    users: str = "",
) -> HTMLResponse:
    strings = admin_strings(tenant.config.locale)
    file_config = current(settings, tenant)
    shown = restart or file_config != tenant.config
    form_error = _form_error(strings, error) if error else None
    html = render_settings(strings, file_config, csrf, restart=shown, error=form_error, extra=users)
    return HTMLResponse(html, status_code=status)


@router.get("", response_class=HTMLResponse)
def settings_page(
    tenant_id: str,
    request: Request,
    container: ContainerDep,
    settings: SettingsDep,
    auth: AuthDep,
    users: TenantUserStoreDep,
) -> HTMLResponse:
    session = session_for(request, tenant_id, auth)
    tenant, csrf = owned(container, tenant_id), auth.csrf_token(session)
    return admin_page(tenant, settings, csrf, users=users_html(tenant, users, csrf))


@router.post("")
async def save(
    tenant_id: str,
    request: Request,
    container: ContainerDep,
    settings: SettingsDep,
    auth: AuthDep,
    users: TenantUserStoreDep,
) -> Response:
    session = session_for(request, tenant_id, auth)
    tenant = owned(container, tenant_id)
    form = await read_form(request)
    if not origin_allowed(request, settings) or not auth.valid_csrf(
        session, form.get("csrf", [None])[0]
    ):
        raise ApiError(403, "INVALID_CSRF", "invalid form token")
    if unknown_fields(form):
        raise ApiError(400, "UNKNOWN_FIELD", "unknown form field")
    csrf = auth.csrf_token(session)
    listing = users_html(tenant, users, csrf)
    result = save_settings(tenant_file(settings, tenant_id), form)
    if isinstance(result, Err):
        status = 500 if result.error.code == SAVE_FAILED else 422
        return admin_page(tenant, settings, csrf, error=result.error, status=status, users=listing)
    return admin_page(tenant, settings, csrf, restart=True, users=listing)
