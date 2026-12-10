"""Shared admin-route plumbing: dependencies, session/ownership guards, on-disk config."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated
from urllib.parse import parse_qs, quote, urlsplit

from fastapi import Depends, HTTPException, Request

from app.api.admin_pages import BASE
from app.api.deps import ContainerDep, SettingsDep
from app.api.errors import ApiError
from app.api.user_pages import render_users_section
from app.core.tenant_config import TenantConfig
from app.core.tenants import TenantContainer
from app.domain.admin_catalog import admin_strings
from app.repositories.tenant_users import SqliteTenantUserStore
from app.services.admin_auth import COOKIE_NAME, AdminAuth, AdminSession
from app.services.admin_settings import read_config

PREFIX = f"{BASE}/{{tenant_id}}"


def get_auth(request: Request) -> AdminAuth:
    auth: AdminAuth = request.app.state.admin_auth
    return auth


AuthDep = Annotated[AdminAuth, Depends(get_auth)]


def admin_tenant(container: ContainerDep, tenant_id: str) -> TenantContainer | None:
    tenant = container.tenants.by_tenant_id(tenant_id)
    return tenant if tenant is not None and tenant.config.admin is not None else None


def session_for(request: Request, tenant_id: str, auth: AdminAuth) -> AdminSession:
    """303 to login without a valid session, 403 for another tenant's session."""
    session = auth.read(request.cookies.get(COOKIE_NAME))
    if session is None:
        raise HTTPException(303, headers={"location": f"{BASE}/{quote(tenant_id)}/login"})
    if session.tenant_id != tenant_id:
        raise ApiError(403, "FORBIDDEN", "forbidden")
    return session


def owned(container: ContainerDep, tenant_id: str) -> TenantContainer:
    tenant = admin_tenant(container, tenant_id)
    if tenant is None:
        raise ApiError(404, "NOT_FOUND", "not found")
    return tenant


def tenant_file(settings: SettingsDep, tenant_id: str) -> Path:
    return Path(settings.tenants_dir) / f"{tenant_id}.yml"


def current(settings: SettingsDep, tenant: TenantContainer) -> TenantConfig:
    """The values on disk (what the form shows); the loaded config if the file is unreadable."""
    return read_config(tenant_file(settings, tenant.config.tenant_id)) or tenant.config


def origin_allowed(request: Request, settings: SettingsDep) -> bool:
    """Exact-origin match on ``Origin`` (``Referer`` as fallback); neither header ⇒ refuse."""
    expected = settings.public_base_url or f"{request.url.scheme}://{request.url.netloc}"
    sent = request.headers.get("origin")
    if sent is None and (referer := request.headers.get("referer")):
        parts = urlsplit(referer)
        sent = f"{parts.scheme}://{parts.netloc}"
    return sent is not None and sent == expected.rstrip("/")


async def read_form(request: Request) -> dict[str, list[str]]:
    body = (await request.body()).decode("utf-8", errors="replace")
    return parse_qs(body, keep_blank_values=True)


def users_html(
    tenant: TenantContainer,
    store: SqliteTenantUserStore,
    csrf: str,
    *,
    error: str | None = None,
    created: tuple[int, str] | None = None,
) -> str:
    tenant_id = tenant.config.tenant_id
    strings = admin_strings(tenant.config.locale)
    listed = store.list_by_tenant(tenant_id)
    return render_users_section(strings, tenant_id, listed, csrf, error=error, created=created)
