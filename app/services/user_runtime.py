"""Runtime side of tenant users: which tenant view and menu an inbound phone gets."""

from __future__ import annotations

from dataclasses import replace

from app.core.tenant_config import StaffMember
from app.core.tenants import TenantContainer
from app.core.user_calendars import UserCalendars
from app.domain.tenant_user import TenantUser


def tenant_for_user(
    tenant: TenantContainer, user: TenantUser, calendars: UserCalendars
) -> TenantContainer:
    """The tenant books into the user's own event type when one is chosen and reachable."""
    uri = user.calendly_event_type_uri
    if not uri:
        return tenant
    staff = StaffMember(name=user.name, provider_id=f"user-{user.id}", event_type_id=uri)
    config = tenant.config.model_copy(update={"staff": (staff,)})
    gateway = calendars.gateway(config)
    return tenant if gateway is None else replace(tenant, config=config, calendar=gateway)
