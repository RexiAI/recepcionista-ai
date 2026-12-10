"""Spec 018 AC-005 (scenarios AC-018-26 .. 31) — user page: edit menu and test send."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.domain.conversation import MENU_CITA
from app.domain.user_menu import Menu, MenuOption
from tests.support.admin import admin_rig
from tests.support.tenant_users import (
    app_store,
    messages_of,
    post_user,
    seed_user,
    user_url,
)

HOLA = Menu("Hola", (MenuOption(MENU_CITA, "Cita"),))


def test_ac_018_26_page_shows_current_menu(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        user = seed_user(rig, menu=HOLA)

        html = rig.client.get(user_url(user)).text

    assert "Hola" in html and 'value="Cita"' in html


def test_ac_018_27_save_valid_menu_persists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        user = seed_user(rig, menu=HOLA)

        response = post_user(rig, user, "menu", {"body": "Buenas", "label_cita": "Pedir cita"})

        assert response.status_code == 200
        with app_store(rig) as store:
            stored = store.get("acme", user.id)
    assert stored is not None
    assert stored.menu.body == "Buenas" and stored.menu.label_of(MENU_CITA) == "Pedir cita"


def test_ac_018_28_invalid_save_leaves_menu_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        user = seed_user(rig, menu=HOLA)

        response = post_user(rig, user, "menu", {"body": "  ", "label_cita": "Cita"})

        assert 400 <= response.status_code < 500
        with app_store(rig) as store:
            stored = store.get("acme", user.id)
    assert stored is not None and stored.menu.body == "Hola"


def test_ac_018_29_test_send_uses_stored_menu(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    menu = Menu("Buenas", (MenuOption(MENU_CITA, "Cita"),))
    with admin_rig(tmp_path, monkeypatch) as rig:
        user = seed_user(rig, menu=menu)

        response = post_user(rig, user, "test-send", {})
        sent = messages_of(rig)

    assert response.status_code == 200
    assert [(m.kind, m.to, m.body) for m in sent] == [("buttons", user.phone, "Buenas")]
    assert [(b.id, b.title) for b in sent[0].buttons] == [(MENU_CITA, "Cita")]


@pytest.mark.parametrize("action", ["menu", "test-send"])
def test_ac_018_30_post_without_csrf_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, action: str
) -> None:
    with admin_rig(tmp_path, monkeypatch) as rig:
        user = seed_user(rig, menu=HOLA)

        response = post_user(rig, user, action, {"body": "Nuevo", "label_cita": "X"}, csrf="bad")

        assert response.status_code == 403
        with app_store(rig) as store:
            stored = store.get("acme", user.id)
        assert stored is not None and stored.menu.body == "Hola"
        assert messages_of(rig) == []


def test_ac_018_31_menu_text_is_html_escaped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    menu = Menu("<b>x</b>", (MenuOption(MENU_CITA, "Cita"),))
    with admin_rig(tmp_path, monkeypatch) as rig:
        user = seed_user(rig, menu=menu)

        html = rig.client.get(user_url(user)).text

    assert "&lt;b&gt;x&lt;/b&gt;" in html and "<b>x</b>" not in html
