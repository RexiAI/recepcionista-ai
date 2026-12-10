"""Spec 018 AC-002 (scenarios AC-018-07 .. 14) — menu value object."""

from __future__ import annotations

from pathlib import Path

from app.domain.conversation import MENU_CITA, MENU_OTRO, MENU_RESERVA
from app.domain.message_catalog import SPANISH
from app.domain.result import Err, Ok
from app.domain.tenant_user import UserError  # noqa: F401
from app.domain.user_menu import MenuError, MenuOption, build_menu, default_menu
from tests.support.tenant_users import PHONE, user_store

CITA = MenuOption(MENU_CITA, "Cita")


def test_ac_018_07_valid_menu_three_options() -> None:
    options = [CITA, MenuOption(MENU_RESERVA, "Reserva"), MenuOption(MENU_OTRO, "Otro")]

    result = build_menu("Hola", options)

    assert isinstance(result, Ok)
    assert [o.id for o in result.value.options] == [MENU_CITA, MENU_RESERVA, MENU_OTRO]


def rejected(body: str, options: list[MenuOption], expected: MenuError) -> None:
    assert build_menu(body, options) == Err(expected)


def test_ac_018_08_empty_body_rejected() -> None:
    rejected("  ", [CITA], MenuError.EMPTY_BODY)


def test_ac_018_09_zero_options_rejected() -> None:
    rejected("Hola", [], MenuError.NO_OPTIONS)


def test_ac_018_10_four_options_rejected() -> None:
    rejected("Hola", [CITA, CITA, CITA, CITA], MenuError.TOO_MANY_OPTIONS)


def test_ac_018_11_unknown_action_rejected() -> None:
    rejected("Hola", [MenuOption("menu:pizza", "Pizza")], MenuError.UNKNOWN_ACTION)


def test_ac_018_12_duplicate_action_rejected() -> None:
    options = [MenuOption(MENU_CITA, "A"), MenuOption(MENU_CITA, "B")]
    rejected("Hola", options, MenuError.DUPLICATE_ACTION)


def test_ac_018_13_empty_label_rejected() -> None:
    rejected("Hola", [MenuOption(MENU_CITA, " ")], MenuError.EMPTY_LABEL)


def test_ac_018_14_new_user_gets_catalog_default_menu(tmp_path: Path) -> None:
    expected = default_menu(SPANISH)
    with user_store(tmp_path) as store:
        created = store.create("t1", "Ana", PHONE, expected, "d" * 64)

    assert isinstance(created, Ok)
    menu = created.value.menu
    assert menu.body == SPANISH.menu_body
    assert [(o.id, o.label) for o in menu.options] == [
        (MENU_CITA, SPANISH.menu_cita),
        (MENU_RESERVA, SPANISH.menu_reserva),
        (MENU_OTRO, SPANISH.menu_otro),
    ]
