"""Conversation state and message-log value objects of the inbound WhatsApp flow (spec 007)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

MENU_CITA = "menu:cita"
MENU_RESERVA = "menu:reserva"
MENU_OTRO = "menu:otro"
MENU_IDS = frozenset({MENU_CITA, MENU_RESERVA, MENU_OTRO})


class ConversationState(str, Enum):
    IDLE = "idle"
    AWAITING_CHOICE = "awaiting_choice"
    HANDED_OFF = "handed_off"


class MessageDirection(str, Enum):
    CUSTOMER = "customer"
    OWNER_ECHO = "owner_echo"
    OWNER_REPLY = "owner_reply"


@dataclass(frozen=True)
class Conversation:
    """One customer's conversation with one tenant."""

    tenant_id: str
    phone: str
    state: ConversationState = ConversationState.IDLE
    handed_off_at: datetime | None = None
    last_activity_at: datetime | None = None


@dataclass(frozen=True)
class LoggedMessage:
    """One line of the inbox message log."""

    direction: MessageDirection
    text: str
    timestamp: datetime
    wamid: str
