"""WhatsApp-style messaging value objects and the limits every adapter must enforce."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

MAX_BUTTONS = 3
MAX_LIST_ROWS = 10


class MessagingErrorCode(str, Enum):
    """Why a message could not be sent."""

    NO_BUTTONS = "NO_BUTTONS"
    TOO_MANY_BUTTONS = "TOO_MANY_BUTTONS"
    NO_ROWS = "NO_ROWS"
    TOO_MANY_ROWS = "TOO_MANY_ROWS"
    DELIVERY_FAILED = "DELIVERY_FAILED"
    UPSTREAM_REJECTED = "UPSTREAM_REJECTED"
    UPSTREAM_UNAVAILABLE = "UPSTREAM_UNAVAILABLE"


@dataclass(frozen=True)
class MessagingError:
    """A messaging port failure — never an exception."""

    code: MessagingErrorCode
    detail: str = ""


@dataclass(frozen=True)
class Button:
    """A quick-reply button."""

    id: str
    title: str


@dataclass(frozen=True)
class ListRow:
    """One selectable row of a list message."""

    id: str
    title: str
    description: str = ""


def validate_buttons(buttons: Sequence[Button]) -> MessagingError | None:
    """The shared button-count rule, applied before any send."""
    if not buttons:
        return MessagingError(MessagingErrorCode.NO_BUTTONS, "at least one button required")
    if len(buttons) > MAX_BUTTONS:
        return MessagingError(MessagingErrorCode.TOO_MANY_BUTTONS, f"at most {MAX_BUTTONS}")
    return None


def validate_rows(rows: Sequence[ListRow]) -> MessagingError | None:
    """The shared list-row-count rule, applied before any send."""
    if not rows:
        return MessagingError(MessagingErrorCode.NO_ROWS, "at least one row required")
    if len(rows) > MAX_LIST_ROWS:
        return MessagingError(MessagingErrorCode.TOO_MANY_ROWS, f"at most {MAX_LIST_ROWS}")
    return None
