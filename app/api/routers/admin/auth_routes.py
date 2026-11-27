"""Admin login/logout routes."""

from __future__ import annotations

import os
from urllib.parse import parse_qs, quote

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from app.api.admin_pages import BASE, render_login
from app.api.deps import ContainerDep
from app.api.routers.admin.common import PREFIX, AuthDep, admin_tenant
from app.domain.admin_catalog import admin_strings
from app.services.admin_auth import COOKIE_NAME, SESSION_TTL

router = APIRouter(prefix=PREFIX, tags=["admin"])
COOKIE_PATH = BASE


@router.get("/login", response_class=HTMLResponse)
def login_form(tenant_id: str, container: ContainerDep) -> str:
    tenant = admin_tenant(container, tenant_id)
    return render_login(admin_strings(tenant.config.locale if tenant else None))


async def _password(request: Request) -> str:
    body = (await request.body()).decode("utf-8", errors="replace")
    return parse_qs(body, keep_blank_values=True).get("password", [""])[0]


@router.post("/login")
async def login(
    tenant_id: str, request: Request, container: ContainerDep, auth: AuthDep
) -> Response:
    tenant = admin_tenant(container, tenant_id)
    strings = admin_strings(tenant.config.locale if tenant else None)
    if auth.locked(tenant_id):
        return HTMLResponse(render_login(strings, strings.locked), status_code=429)
    env_name = tenant.config.admin.password_hash_env if tenant and tenant.config.admin else None
    stored = os.environ.get(env_name) if env_name else None
    if not auth.password_ok(stored, await _password(request)):
        auth.record_failure(tenant_id)
        return HTMLResponse(render_login(strings, strings.login_failed), status_code=401)
    auth.clear_failures(tenant_id)
    response = RedirectResponse(f"{BASE}/{quote(tenant_id)}", status_code=303)
    response.set_cookie(
        COOKIE_NAME,
        auth.issue(tenant_id),
        max_age=int(SESSION_TTL.total_seconds()),
        httponly=True,
        secure=True,
        samesite="strict",
        path=COOKIE_PATH,
    )
    return response


@router.post("/logout")
def logout(tenant_id: str) -> Response:
    response = RedirectResponse(f"{BASE}/{quote(tenant_id)}/login", status_code=303)
    response.delete_cookie(COOKIE_NAME, path=COOKIE_PATH)
    return response
