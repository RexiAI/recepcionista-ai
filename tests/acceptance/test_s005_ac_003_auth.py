"""Spec 005 AC-003 — admin authentication."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import Settings
from app.core.container import build_container
from app.core.tenant_loader import load_tenants
from app.domain.admin_catalog import ES
from app.domain.errors import TenantConfigError
from app.main import create_app
from app.services.admin_auth import COOKIE_NAME
from tests.support.admin import ADMIN_PASSWORD, AdminRig, admin_rig, tenant_yaml

LOGIN = "/v1/admin/acme/login"


def test_s005_ac_003_01_correct_password_logs_in(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        response = rig.login()

    cookie = response.headers["set-cookie"].lower()
    assert response.status_code == 303 and response.headers["location"] == "/v1/admin/acme"
    assert "httponly" in cookie and "secure" in cookie and "samesite=strict" in cookie


def test_s005_ac_003_02_wrong_password_and_unknown_tenant_indistinguishable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        wrong = rig.client.post(LOGIN, data={"password": "nope"})
        unknown = rig.client.post("/v1/admin/nope/login", data={"password": "nope"})

    assert wrong.status_code == unknown.status_code == 401
    assert wrong.text == unknown.text


def test_s005_ac_003_03_no_session_redirects_to_login(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        missing = rig.client.get("/v1/admin/acme")
        rig.client.cookies.set("admin_session", "tampered")
        tampered = rig.client.get("/v1/admin/acme")
        rig.client.cookies.clear()
        rig.login()
        rig.clock.advance(hours=8, seconds=1)
        expired = rig.client.get("/v1/admin/acme")

    for response in (missing, tampered, expired):
        assert response.status_code == 303
        assert response.headers["location"] == "/v1/admin/acme/login"


def test_s005_ac_003_04_cross_tenant_session_forbidden(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    texts = {"acme": tenant_yaml(), "other": tenant_yaml("other", n=3)}
    with admin_rig(tmp_path, monkeypatch, texts) as rig:
        rig.login()

        response = rig.client.get("/v1/admin/other")

    assert response.status_code == 403


def test_s005_ac_003_05_session_secret_missing_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("RECEPTIONIST_ADMIN_SESSION_SECRET", raising=False)
    monkeypatch.setenv("ACME_ADMIN_HASH", "x")
    directory = tmp_path / "t"
    directory.mkdir()
    (directory / "acme.yml").write_text(tenant_yaml(), encoding="utf-8")
    settings = Settings(_env_file=None, tenants_dir=str(directory))

    with pytest.raises(TenantConfigError, match="RECEPTIONIST_ADMIN_SESSION_SECRET"):
        create_app(settings=settings, container=build_container(settings, load_tenants(directory)))


def lock_out(rig: AdminRig) -> None:
    for _ in range(5):
        assert rig.login(password="wrong").status_code == 401


def test_s005_ac_003_06_login_lockout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        lock_out(rig)
        locked = rig.login()
        rig.clock.advance(minutes=15, seconds=1)
        later = rig.login()

    assert locked.status_code == 429
    assert later.status_code == 303


def test_s005_ac_003_07_logout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        rig.login()
        logout = rig.client.post("/v1/admin/acme/logout", headers={"origin": "https://testserver"})
        after = rig.client.get("/v1/admin/acme")

    assert logout.status_code == 303
    assert after.status_code == 303 and after.headers["location"] == LOGIN
    cookie = logout.headers["set-cookie"].lower()
    assert cookie.startswith(f"{COOKIE_NAME}=")
    assert "max-age=0" in cookie or "expires=thu, 01 jan 1970" in cookie


def test_s005_ac_003_08_login_page_bilingual(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch, {"acme": tenant_yaml(locale="es-ES")}) as rig:
        form = rig.client.get(LOGIN)
        failed = rig.client.post(LOGIN, data={"password": "nope"})

    assert ES.sign_in_field in form.text and ES.sign_in in form.text
    assert failed.status_code == 401 and ES.login_failed in failed.text


def test_s005_ac_003_09_tenant_without_admin_block_has_no_admin_page(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        wrong = rig.client.post(LOGIN, data={"password": "nope"})
        no_admin = rig.client.post("/v1/admin/noadm/login", data={"password": ADMIN_PASSWORD})

    assert no_admin.status_code == 401
    assert no_admin.text == wrong.text
