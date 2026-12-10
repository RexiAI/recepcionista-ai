"""App-scoped adapters: built once per app, injected where needed.

Held on ``app.state`` rather than in module-level globals, so a test can build an
app with different fakes and nothing leaks between them. Per-tenant adapters live
in the ``TenantRegistry``; only what is shared by every tenant lives here.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.adapters.voice.in_memory import InMemoryVoicePlatform
from app.adapters.voice.selfhosted.platform import SelfHostedVoicePlatform
from app.core.config import Settings
from app.core.tenant_config import TenantConfig
from app.core.tenant_factories import default_factories
from app.core.tenant_loader import load_tenants
from app.core.tenants import TenantRegistry
from app.core.user_calendars import UserCalendars
from app.domain.ports import CallSessionStore, VoicePlatform
from app.repositories.call_sessions import InMemoryCallSessionStore


@dataclass(frozen=True)
class Container:
    """What one app instance runs against."""

    voices: Mapping[str, VoicePlatform]
    tenants: TenantRegistry
    sessions: CallSessionStore
    clock: Callable[[], datetime]
    user_calendars: UserCalendars = field(default_factory=UserCalendars)


def build_container(
    settings: Settings, tenants: Mapping[str, TenantConfig] | None = None
) -> Container:
    """Load tenants (unless given) and wire the default, credential-free adapters.

    A ``TenantConfigError`` here stops the app from starting.
    """
    configs = tenants if tenants is not None else load_tenants()
    return Container(
        voices={"in_memory": InMemoryVoicePlatform(), "selfhosted": SelfHostedVoicePlatform()},
        tenants=TenantRegistry.from_configs(configs, default_factories()),
        sessions=InMemoryCallSessionStore(),
        clock=lambda: datetime.now(tz=UTC),
    )
