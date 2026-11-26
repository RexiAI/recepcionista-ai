"""Per-tenant containers and the registry that resolves a tenant from an inbound identifier."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass

from app.core.tenant_config import TenantConfig
from app.core.tenant_factories import Factories
from app.domain.ports import CalendarGateway, MessagingGateway, SmsGateway, VoicePlatform


@dataclass(frozen=True)
class TenantContainer:
    """One tenant's config and the adapters built for it."""

    config: TenantConfig
    calendar: CalendarGateway
    messaging: MessagingGateway
    sms: SmsGateway
    voice: VoicePlatform | None


def build_tenant_container(config: TenantConfig, factories: Factories) -> TenantContainer:
    """Build every adapter for ``config``; a factory failure surfaces here, at startup."""
    return TenantContainer(
        config=config,
        calendar=factories.calendar.build(config),
        messaging=factories.messaging.build(config),
        sms=factories.sms.build(config),
        voice=factories.voice.build(config) if config.voice is not None else None,
    )


def _index(
    items: list[TenantContainer], key: Callable[[TenantContainer], str | None]
) -> dict[str, TenantContainer]:
    """Map each container by ``key``; containers whose key is empty are not indexed."""
    return {k: c for c in items if (k := key(c))}


class TenantRegistry:
    """Resolves a tenant by identifier. A miss is ``None`` — there is no default tenant."""

    def __init__(self, containers: Iterable[TenantContainer]) -> None:
        items = list(containers)
        self._by_id = {c.config.tenant_id: c for c in items}
        self._by_called = _index(
            items, lambda c: c.config.voice.phone_number if c.config.voice else None
        )
        self._by_telephony = _index(
            items, lambda c: c.config.telephony.phone_number if c.config.telephony else None
        )
        self._by_whatsapp = _index(items, lambda c: c.config.whatsapp.phone_number_id)

    @classmethod
    def from_configs(
        cls, configs: Mapping[str, TenantConfig], factories: Factories
    ) -> TenantRegistry:
        return cls(build_tenant_container(c, factories) for c in configs.values())

    def all(self) -> list[TenantContainer]:
        return list(self._by_id.values())

    def by_tenant_id(self, tenant_id: str) -> TenantContainer | None:
        return self._by_id.get(tenant_id)

    def by_called_number(self, number: str) -> TenantContainer | None:
        return self._by_called.get(number)

    def by_telephony_number(self, number: str) -> TenantContainer | None:
        return self._by_telephony.get(number)

    def by_whatsapp_phone_number_id(self, phone_number_id: str) -> TenantContainer | None:
        return self._by_whatsapp.get(phone_number_id)
