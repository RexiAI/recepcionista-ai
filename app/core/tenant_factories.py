"""Provider factories: a registry of ``provider name -> builder``, no if/elif chains."""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from typing import Generic, TypeVar
from zoneinfo import ZoneInfo

from app.adapters.calendar.calcom import CalcomCalendarGateway
from app.adapters.calendar.calendly import CalendlyCalendarGateway
from app.adapters.calendar.http_client import ResilientHttpClient
from app.adapters.calendar.in_memory import InMemoryCalendarGateway
from app.adapters.messaging.in_memory import InMemoryMessagingGateway
from app.adapters.messaging.meta_cloud import MetaCloudMessagingGateway
from app.adapters.sms.in_memory import InMemorySmsGateway
from app.adapters.voice.in_memory import InMemoryVoicePlatform
from app.adapters.voice.selfhosted.platform import SelfHostedVoicePlatform
from app.core.tenant_config import TenantConfig
from app.domain.errors import TenantConfigError
from app.domain.ports import CalendarGateway, MessagingGateway, SmsGateway, VoicePlatform

PortT = TypeVar("PortT")
Builder = Callable[[TenantConfig], PortT]


class ProviderFactory(Generic[PortT]):
    """Builds one port for a tenant from the provider name its config selects."""

    def __init__(self, kind: str, provider_of: Callable[[TenantConfig], str | None]) -> None:
        self._kind = kind
        self._provider_of = provider_of
        self._builders: dict[str, Builder[PortT]] = {}

    def register(self, name: str, builder: Builder[PortT]) -> None:
        if name in self._builders:
            raise ValueError(f"{self._kind} provider {name!r} is already registered")
        self._builders[name] = builder

    def is_registered(self, name: str) -> bool:
        return name in self._builders

    def build(self, config: TenantConfig) -> PortT:
        name = self._provider_of(config)
        builder = self._builders.get(name) if name is not None else None
        if builder is None:
            raise TenantConfigError(
                f"tenant {config.tenant_id!r}: no {self._kind} provider {name!r} registered"
            )
        return builder(config)


def _in_memory_calendar(config: TenantConfig) -> CalendarGateway:
    return InMemoryCalendarGateway(
        slot_length=timedelta(minutes=config.slots.slot_length_minutes),
        timezone=ZoneInfo(config.timezone),
    )


def _api_key(config: TenantConfig) -> str:
    """The calendar secret, read once at build time (the loader already checked it is set)."""
    name = config.calendar.api_key_env or ""
    value = os.environ.get(name)
    if not value:
        raise TenantConfigError(
            f"tenant {config.tenant_id!r}: calendar.api_key_env: env var {name} is unset or empty"
        )
    return value


def _calcom_calendar(config: TenantConfig) -> CalendarGateway:
    return CalcomCalendarGateway(config, _api_key(config), ResilientHttpClient())


def _calendly_calendar(config: TenantConfig) -> CalendarGateway:
    return CalendlyCalendarGateway(config, _api_key(config), ResilientHttpClient())


def _in_memory_messaging(config: TenantConfig) -> MessagingGateway:
    return InMemoryMessagingGateway()


def _meta_cloud_messaging(config: TenantConfig) -> MessagingGateway:
    name = config.whatsapp.access_token_env or ""
    token = os.environ.get(name)
    if not token:
        raise TenantConfigError(
            f"tenant {config.tenant_id!r}: whatsapp.access_token_env: env var {name} is unset"
        )
    return MetaCloudMessagingGateway(config, token)


def _in_memory_sms(config: TenantConfig) -> SmsGateway:
    return InMemorySmsGateway(country=config.country)


def _in_memory_voice(config: TenantConfig) -> VoicePlatform:
    return InMemoryVoicePlatform()


def _selfhosted_voice(config: TenantConfig) -> VoicePlatform:
    return SelfHostedVoicePlatform()


def calendar_factory() -> ProviderFactory[CalendarGateway]:
    return ProviderFactory("calendar", lambda c: c.calendar.provider)


def messaging_factory() -> ProviderFactory[MessagingGateway]:
    return ProviderFactory("messaging", lambda c: c.whatsapp.provider)


def sms_factory() -> ProviderFactory[SmsGateway]:
    # No schema key selects an SMS provider yet; every tenant uses the in_memory one.
    return ProviderFactory("sms", lambda c: "in_memory")


def voice_factory() -> ProviderFactory[VoicePlatform]:
    return ProviderFactory("voice", lambda c: c.voice.provider if c.voice else None)


@dataclass(frozen=True)
class Factories:
    """The three provider factories a tenant container is built from."""

    calendar: ProviderFactory[CalendarGateway]
    messaging: ProviderFactory[MessagingGateway]
    voice: ProviderFactory[VoicePlatform]
    sms: ProviderFactory[SmsGateway]


def default_factories() -> Factories:
    """Factories with every provider this build ships registered."""
    factories = Factories(calendar_factory(), messaging_factory(), voice_factory(), sms_factory())
    factories.calendar.register("in_memory", _in_memory_calendar)
    factories.calendar.register("calcom", _calcom_calendar)
    factories.calendar.register("calendly", _calendly_calendar)
    factories.messaging.register("in_memory", _in_memory_messaging)
    factories.messaging.register("meta_cloud", _meta_cloud_messaging)
    factories.voice.register("in_memory", _in_memory_voice)
    factories.voice.register("selfhosted", _selfhosted_voice)
    factories.sms.register("in_memory", _in_memory_sms)
    return factories
