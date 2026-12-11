"""WhatsApp reply-button limits (docs/research/booking-providers.md): body, label, uniqueness."""

from __future__ import annotations

from app.domain.conversation import MENU_CITA, MENU_OTRO
from app.domain.result import Err, Ok
from app.domain.user_menu import MenuError, MenuOption, build_menu

CITA = MenuOption(MENU_CITA, "Cita")


def test_body_of_1024_chars_is_accepted_and_1025_rejected() -> None:
    assert isinstance(build_menu("x" * 1024, [CITA]), Ok)
    assert build_menu("x" * 1025, [CITA]) == Err(MenuError.BODY_TOO_LONG)


def test_label_of_20_chars_is_accepted_and_21_rejected() -> None:
    assert isinstance(build_menu("Hola", [MenuOption(MENU_CITA, "x" * 20)]), Ok)
    assert build_menu("Hola", [MenuOption(MENU_CITA, "x" * 21)]) == Err(MenuError.LABEL_TOO_LONG)


def test_duplicate_label_rejected() -> None:
    options = [CITA, MenuOption(MENU_OTRO, "Cita")]

    assert build_menu("Hola", options) == Err(MenuError.DUPLICATE_LABEL)


def test_text_is_trimmed() -> None:
    built = build_menu("  Hola ", [MenuOption(MENU_CITA, " Cita ")])

    assert isinstance(built, Ok)
    assert (built.value.body, built.value.options[0].label) == ("Hola", "Cita")
