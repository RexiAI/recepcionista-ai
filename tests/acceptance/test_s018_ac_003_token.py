"""Spec 018 AC-003 (scenarios AC-018-15 .. 18) — user page token."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import text

from app.domain.result import Ok
from app.services.tenant_users import TenantUserService, token_sha256
from tests.support.admin import admin_rig
from tests.support.tenant_users import (
    TOKEN,
    app_store,
    seed_user,
    user_store,
    user_url,
)


def test_ac_018_15_only_the_hash_is_stored(tmp_path: Path) -> None:
    from tests.support.whatsapp import wa_rig

    with wa_rig(tmp_path) as rig, user_store(tmp_path) as store:
        created = TenantUserService(store).create(rig.tenant, "Ana", "+34600111222")
        assert isinstance(created, Ok)
        raw = created.value.token
        stored = store.get("t1", created.value.user.id)
        columns = store._session.execute(text("select * from tenant_user")).one()  # noqa: SLF001

    assert stored is not None and stored.page_token_sha256 == token_sha256(raw)
    assert raw not in [str(c) for c in columns]


def test_ac_018_16_valid_token_opens_the_page(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        user = seed_user(rig)

        assert rig.client.get(user_url(user)).status_code == 200


@pytest.mark.parametrize("token", ["wrong", None])
def test_ac_018_17_wrong_or_missing_token_is_404(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, token: str | None
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        user = seed_user(rig)

        assert rig.client.get(user_url(user, token=token)).status_code == 404


def test_ac_018_18_token_cannot_cross_tenants(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        user = seed_user(rig, "acme")

        assert rig.client.get(user_url(user, tenant_id="noadm")).status_code == 404
        with app_store(rig) as store:
            assert store.get("noadm", user.id) is None
    assert TOKEN
