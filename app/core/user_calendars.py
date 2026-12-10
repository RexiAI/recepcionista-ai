"""How a tenant user's own calendar is reached: event-type listing and a booking gateway."""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass

from app.adapters.calendar.calendly import CalendlyCalendarGateway
from app.adapters.calendar.calendly_event_types import CalendlyEventTypes
from app.adapters.calendar.http_client import ResilientHttpClient
from app.core.tenant_config import TenantConfig
from app.domain.ports import CalendarGateway, EventTypeSource


def _credential(config: TenantConfig) -> str | None:
    """The Calendly secret of the tenant, or ``None`` when it is not a connected Calendly tenant."""
    if config.calendar.provider != "calendly" or not config.calendar.api_key_env:
        return None
    return os.environ.get(config.calendar.api_key_env) or None


def _event_types(config: TenantConfig) -> EventTypeSource | None:
    key = _credential(config)
    return CalendlyEventTypes(key, ResilientHttpClient()) if key else None


def _gateway(config: TenantConfig) -> CalendarGateway | None:
    key = _credential(config)
    return CalendlyCalendarGateway(config, key, ResilientHttpClient()) if key else None


@dataclass(frozen=True)
class UserCalendars:
    """``event_types`` lists a tenant's event types; ``gateway`` books against a derived config."""

    event_types: Callable[[TenantConfig], EventTypeSource | None] = _event_types
    gateway: Callable[[TenantConfig], CalendarGateway | None] = _gateway
