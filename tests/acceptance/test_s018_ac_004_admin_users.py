"""Spec 018 AC-004 (scenarios AC-018-19 .. 25) — admin page: list and create users."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from app.domain.conversation import MENU_CITA, MENU_OTRO, MENU_RESERVA
from tests.support.admin import ORIGIN, AdminRig, admin_rig
from tests.support.tenant_users import PHONE, app_store, messages_of, seed_user

PAGE = "/v1/admin/acme"
USERS = "/v1/admin/acme/users"


def create(
    rig: AdminRig, data: dict[str, str], *, csrf: str | None = None, origin: str | None = ORIGIN
) -> Any:
    form = {"csrf": csrf if csrf is not None else rig.csrf(), **data}
    headers = {"origin": origin} if origin else {}
    return rig.client.post(USERS, data=form, headers=headers)


def count(rig: AdminRig) -> int:
    with app_store(rig) as store:
        return len(store.list_by_tenant("acme"))


def test_ac_018_19_admin_page_lists_tenant_users(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        seed_user(rig, "acme", "Ana", "+34600111001")
        seed_user(rig, "acme", "Luis", "+34600111002")
        seed_user(rig, "noadm", "Eva", "+34600111003")
        rig.login()

        html = rig.client.get(PAGE).text

    assert "Ana" in html and "Luis" in html and "Eva" not in html


def test_ac_018_20_create_user_sends_default_menu_to_phone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        rig.login()

        response = create(rig, {"name": "Ana", "phone": PHONE})
        sent = messages_of(rig)

        assert response.status_code == 200
        assert count(rig) == 1
    assert [(m.kind, m.to) for m in sent] == [("buttons", PHONE)]
    assert sent[0].body == "How can we help you?"
    assert [b.id for b in sent[0].buttons] == [MENU_CITA, MENU_RESERVA, MENU_OTRO]


def assert_create_forbidden(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, csrf: str | None, origin: str
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        rig.login()

        response = create(rig, {"name": "Ana", "phone": PHONE}, csrf=csrf, origin=origin)

        assert response.status_code == 403
        assert count(rig) == 0
        assert messages_of(rig) == []


def test_ac_018_21_missing_csrf_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert_create_forbidden(tmp_path, monkeypatch, "bad", ORIGIN)


def test_ac_018_22_foreign_origin_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert_create_forbidden(tmp_path, monkeypatch, None, "https://evil.example")


def test_ac_018_23_invalid_input_rerenders_without_creating(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        rig.login()

        response = create(rig, {"name": "Ana", "phone": "abc"})

        assert 400 <= response.status_code < 500
        assert "The phone is not valid" in response.text
        assert count(rig) == 0
        assert messages_of(rig) == []


def test_ac_018_24_name_is_html_escaped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        seed_user(rig, "acme", "<script>x</script>")
        rig.login()

        html = rig.client.get(PAGE).text

    assert "&lt;script&gt;" in html and "<script>x</script>" not in html


def test_ac_018_25_unauthenticated_create_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        existing = rig.client.post(PAGE, data={"csrf": "x"}, headers={"origin": ORIGIN})
        response = rig.client.post(
            USERS, data={"name": "Ana", "phone": PHONE}, headers={"origin": ORIGIN}
        )

        assert (response.status_code, response.headers.get("location")) == (
            existing.status_code,
            existing.headers.get("location"),
        )
        assert count(rig) == 0
