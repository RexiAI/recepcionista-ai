"""A user's WhatsApp reply-button menu: a body and 1-3 options, validated once here."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from app.domain.conversation import MENU_CITA, MENU_IDS, MENU_OTRO, MENU_RESERVA
from app.domain.message_catalog import Messages
from app.domain.messaging import MAX_BUTTONS, Button
from app.domain.result import Err, Ok

MAX_BODY_LENGTH = 1024
MAX_LABEL_LENGTH = 20


class MenuError(str, Enum):
    EMPTY_BODY = "empty_body"
    BODY_TOO_LONG = "body_too_long"
    NO_OPTIONS = "no_options"
    TOO_MANY_OPTIONS = "too_many_options"
    UNKNOWN_ACTION = "unknown_action"
    DUPLICATE_ACTION = "duplicate_action"
    EMPTY_LABEL = "empty_label"
    LABEL_TOO_LONG = "label_too_long"
    DUPLICATE_LABEL = "duplicate_label"


@dataclass(frozen=True)
class MenuOption:
    id: str
    label: str


@dataclass(frozen=True)
class Menu:
    body: str
    options: tuple[MenuOption, ...]

    def buttons(self) -> list[Button]:
        return [Button(o.id, o.label) for o in self.options]

    def label_of(self, option_id: str) -> str:
        return next((o.label for o in self.options if o.id == option_id), "")


MenuResult = Ok[Menu] | Err[MenuError]


def _option_error(option: MenuOption, seen: set[str], labels: set[str]) -> MenuError | None:
    if option.id not in MENU_IDS:
        return MenuError.UNKNOWN_ACTION
    if option.id in seen:
        return MenuError.DUPLICATE_ACTION
    if not option.label:
        return MenuError.EMPTY_LABEL
    if len(option.label) > MAX_LABEL_LENGTH:
        return MenuError.LABEL_TOO_LONG
    if option.label in labels:
        return MenuError.DUPLICATE_LABEL
    return None


def _count_error(body: str, count: int) -> MenuError | None:
    if not body:
        return MenuError.EMPTY_BODY
    if len(body) > MAX_BODY_LENGTH:
        return MenuError.BODY_TOO_LONG
    if count == 0:
        return MenuError.NO_OPTIONS
    return MenuError.TOO_MANY_OPTIONS if count > MAX_BUTTONS else None


def build_menu(body: str, options: list[MenuOption]) -> MenuResult:
    """Trim, then apply the reply-button limits: 1-3 buttons, label <=20, body <=1024."""
    text = body.strip()
    cleaned = [MenuOption(o.id, o.label.strip()) for o in options]
    if (failed := _count_error(text, len(cleaned))) is not None:
        return Err(failed)
    seen: set[str] = set()
    labels: set[str] = set()
    for option in cleaned:
        if (failed := _option_error(option, seen, labels)) is not None:
            return Err(failed)
        seen.add(option.id)
        labels.add(option.label)
    return Ok(Menu(text, tuple(cleaned)))


def default_menu(texts: Messages) -> Menu:
    """The catalogue menu every phone gets until a user's own menu is saved."""
    return Menu(
        texts.menu_body,
        (
            MenuOption(MENU_CITA, texts.menu_cita),
            MenuOption(MENU_RESERVA, texts.menu_reserva),
            MenuOption(MENU_OTRO, texts.menu_otro),
        ),
    )
