"""A person the admin registered under a tenant, with their own menu and optional calendar link."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from app.domain.user_menu import Menu


class UserError(str, Enum):
    EMPTY_NAME = "empty_name"
    INVALID_PHONE = "invalid_phone"
    DUPLICATE_PHONE = "duplicate_phone"


@dataclass(frozen=True)
class TenantUser:
    id: int
    tenant_id: str
    name: str
    phone: str
    menu: Menu
    page_token_sha256: str
    calendly_event_type_uri: str | None = None
    calendly_scheduling_url: str | None = None


@dataclass(frozen=True)
class EventType:
    """One bookable event type of the user's calendar account."""

    name: str
    uri: str
    scheduling_url: str
