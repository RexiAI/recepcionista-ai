"""Admin settings page: show and save the tenant's editable settings."""

from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, Response

from app.api.admin_pages import render_settings
from app.api.deps import ContainerDep, SettingsDep
from app.api.errors import ApiError
from app.api.routers.admin.common import (
    PREFIX,
    AuthDep,
    current,
    owned,
    session_for,
    tenant_file,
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


def _page(
    tenant: TenantContainer,
    settings: SettingsDep,
    csrf: str,
    *,
    restart: bool = False,
    error: SaveError | None = None,
    status: int = 200,
) -> HTMLResponse:
    strings = admin_strings(tenant.config.locale)
    file_config = current(settings, tenant)
    shown = restart or file_config != tenant.config
    form_error = _form_error(strings, error) if error else None
    html = render_settings(strings, file_config, csrf, restart=shown, error=form_error)
    return HTMLResponse(html, status_code=status)


@router.get("", response_class=HTMLResponse)
def settings_page(
    tenant_id: str, request: Request, container: ContainerDep, settings: SettingsDep, auth: AuthDep
) -> HTMLResponse:
    session = session_for(request, tenant_id, auth)
    return _page(owned(container, tenant_id), settings, auth.csrf_token(session))


def _origin_allowed(request: Request, settings: SettingsDep) -> bool:
    """Exact-origin match on ``Origin`` (``Referer`` as fallback); neither header ⇒ refuse."""
    expected = settings.public_base_url or f"{request.url.scheme}://{request.url.netloc}"
    sent = request.headers.get("origin")
    if sent is None and (referer := request.headers.get("referer")):
        parts = urlsplit(referer)
        sent = f"{parts.scheme}://{parts.netloc}"
    return sent is not None and sent == expected.rstrip("/")


@router.post("")
async def save(
    tenant_id: str, request: Request, container: ContainerDep, settings: SettingsDep, auth: AuthDep
) -> Response:
    session = session_for(request, tenant_id, auth)
    tenant = owned(container, tenant_id)
    form = parse_qs(
        (await request.body()).decode("utf-8", errors="replace"), keep_blank_values=True
    )
    if not _origin_allowed(request, settings) or not auth.valid_csrf(
        session, form.get("csrf", [None])[0]
    ):
        raise ApiError(403, "INVALID_CSRF", "invalid form token")
    if unknown_fields(form):
        raise ApiError(400, "UNKNOWN_FIELD", "unknown form field")
    csrf = auth.csrf_token(session)
    result = save_settings(tenant_file(settings, tenant_id), form)
    if isinstance(result, Err):
        status = 500 if result.error.code == SAVE_FAILED else 422
        return _page(tenant, settings, csrf, error=result.error, status=status)
    return _page(tenant, settings, csrf, restart=True)
