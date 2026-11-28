"""Spec 008 Task 6: the admin page against a live uvicorn server (no credential needed)."""

from __future__ import annotations

import re

import httpx
import pytest
import yaml

from tests.e2e.conftest import LiveServer

pytestmark = pytest.mark.e2e
COOKIE = "admin_session"
RESTART = "Reinicio necesario para aplicar los cambios"


def login(server: LiveServer, password: str) -> httpx.Response:
    url = f"{server.base_url}/v1/admin/{server.tenant_id}/login"
    return httpx.post(url, data={"password": password}, follow_redirects=False)


def session_cookie(response: httpx.Response) -> str | None:
    """The cookie value from Set-Cookie (it is ``Secure``, so a plain-http jar would drop it)."""
    return response.cookies.get(COOKIE)


def page(server: LiveServer, cookie: str) -> httpx.Response:
    return httpx.get(f"{server.base_url}/v1/admin/{server.tenant_id}", cookies={COOKIE: cookie})


def test_s008_ac_008_26_login_with_right_password(live_server: LiveServer) -> None:
    response = login(live_server, live_server.password)
    cookie = session_cookie(response)
    assert cookie
    assert page(live_server, cookie).status_code == 200


def test_s008_ac_008_27_wrong_password_gets_no_session(live_server: LiveServer) -> None:
    response = login(live_server, live_server.password + "x")
    assert session_cookie(response) is None
    anonymous = httpx.get(f"{live_server.base_url}/v1/admin/{live_server.tenant_id}")
    assert anonymous.status_code != 200


def test_s008_ac_008_28_saving_settings_rewrites_yaml(live_server: LiveServer) -> None:
    cookie = session_cookie(login(live_server, live_server.password))
    assert cookie
    csrf = re.search(r'name="csrf" value="([^"]+)"', page(live_server, cookie).text)
    assert csrf is not None
    form = {
        "csrf": csrf.group(1),
        "max_options": "4",
        "display_format": "preset:es",
        "visible_staff": ["ana"],
    }
    response = httpx.post(
        f"{live_server.base_url}/v1/admin/{live_server.tenant_id}",
        data=form,
        cookies={COOKIE: cookie},
        headers={"origin": live_server.base_url},
    )
    saved = yaml.safe_load(live_server.tenant_file.read_text(encoding="utf-8"))
    assert response.status_code == 200 and RESTART in response.text
    assert saved["slots"]["max_options"] == 4
