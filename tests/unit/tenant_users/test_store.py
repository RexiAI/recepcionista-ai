"""Store behaviour beyond the acceptance scenarios: scoping, updates, menu round-trip."""

from __future__ import annotations

from pathlib import Path

from app.domain.conversation import MENU_CITA
from app.domain.user_menu import Menu, MenuOption
from tests.support.tenant_users import PHONE, add_user, user_store


def test_get_is_scoped_to_the_tenant(tmp_path: Path) -> None:
    with user_store(tmp_path) as store:
        user = add_user(store, "t1")

        assert store.get("t1", user.id) == user
        assert store.get("t2", user.id) is None


def test_get_by_phone_finds_only_within_tenant(tmp_path: Path) -> None:
    with user_store(tmp_path) as store:
        add_user(store, "t1")

        assert store.get_by_phone("t1", PHONE) is not None
        assert store.get_by_phone("t2", PHONE) is None


def test_update_menu_round_trips(tmp_path: Path) -> None:
    menu = Menu("Buenas", (MenuOption(MENU_CITA, "Pedir cita"),))
    with user_store(tmp_path) as store:
        user = add_user(store)

        assert store.update_menu("t1", user.id, menu)
        assert store.get("t1", user.id).menu == menu  # type: ignore[union-attr]


def test_update_calendly_stores_both_fields(tmp_path: Path) -> None:
    with user_store(tmp_path) as store:
        user = add_user(store)
        store.update_calendly("t1", user.id, "uri-1", "https://s.example/x")
        stored = store.get("t1", user.id)

    assert stored is not None
    assert (stored.calendly_event_type_uri, stored.calendly_scheduling_url) == (
        "uri-1",
        "https://s.example/x",
    )


def test_update_of_unknown_user_returns_false(tmp_path: Path) -> None:
    with user_store(tmp_path) as store:
        assert store.update_menu("t1", 99, Menu("a", (MenuOption(MENU_CITA, "b"),))) is False
        assert store.update_calendly("t1", 99, "u", "s") is False
