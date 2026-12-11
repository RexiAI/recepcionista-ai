"""Shared dependencies: settings, the app's adapters, the store, the services."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from typing import Annotated, cast

from fastapi import Depends, Request
from sqlmodel import Session

from app.api.errors import ApiError
from app.core.config import Settings
from app.core.container import Container
from app.core.db import engine_for
from app.core.tenants import TenantContainer
from app.domain.ports import CallLogStore
from app.repositories.conversation_store import ConversationStore
from app.repositories.sqlite_call_log import SqliteCallLogStore
from app.repositories.tenant_users import SqliteTenantUserStore
from app.repositories.voice_usage import SqliteVoiceUsageStore
from app.repositories.whatsapp_store import WhatsappStore
from app.services.booking_service import BookingService
from app.services.orchestration import CallOrchestrator
from app.services.tenant_users import TenantUserService
from app.services.voice_usage import VoiceUsageService


def get_settings(request: Request) -> Settings:
    """The settings this app instance was built with."""
    return cast(Settings, request.app.state.settings)


def get_container(request: Request) -> Container:
    """The vendor adapters this app instance was built with."""
    return cast(Container, request.app.state.container)


SettingsDep = Annotated[Settings, Depends(get_settings)]
ContainerDep = Annotated[Container, Depends(get_container)]


def get_call_log_store(settings: SettingsDep) -> Iterator[CallLogStore]:
    """One database session per request."""
    with Session(engine_for(settings.database_url)) as session:
        yield SqliteCallLogStore(session)


CallLogStoreDep = Annotated[CallLogStore, Depends(get_call_log_store)]


def get_whatsapp_store(settings: SettingsDep) -> Iterator[WhatsappStore]:
    """One database session per request for the WhatsApp follow-up state."""
    with Session(engine_for(settings.database_url)) as session:
        yield WhatsappStore(session)


WhatsappStoreDep = Annotated[WhatsappStore, Depends(get_whatsapp_store)]


def get_voice_usage(settings: SettingsDep) -> Iterator[VoiceUsageService]:
    """One database session per request for the monthly AI-voice minute usage."""
    with Session(engine_for(settings.database_url)) as session:
        yield VoiceUsageService(SqliteVoiceUsageStore(session))


VoiceUsageDep = Annotated[VoiceUsageService, Depends(get_voice_usage)]


def get_conversation_store(settings: SettingsDep) -> Iterator[ConversationStore]:
    """One database session per request for the inbound conversation state and message log."""
    with Session(engine_for(settings.database_url)) as session:
        yield ConversationStore(session)


ConversationStoreDep = Annotated[ConversationStore, Depends(get_conversation_store)]


def get_tenant_user_store(settings: SettingsDep) -> Iterator[SqliteTenantUserStore]:
    """One database session per request for the admin-created users."""
    with Session(engine_for(settings.database_url)) as session:
        yield SqliteTenantUserStore(session)


TenantUserStoreDep = Annotated[SqliteTenantUserStore, Depends(get_tenant_user_store)]


def get_tenant_user_service(store: TenantUserStoreDep) -> TenantUserService:
    return TenantUserService(store)


TenantUserServiceDep = Annotated[TenantUserService, Depends(get_tenant_user_service)]


DEFAULT_TENANT_ID = "default"


def get_default_tenant(container: ContainerDep) -> TenantContainer:
    """The tenant the call-flow endpoint serves (it carries no tenant identifier)."""
    tenant = container.tenants.by_tenant_id(DEFAULT_TENANT_ID)
    if tenant is None:
        raise ApiError(404, "UNKNOWN_TENANT", f"no tenant {DEFAULT_TENANT_ID!r} configured")
    return tenant


DefaultTenantDep = Annotated[TenantContainer, Depends(get_default_tenant)]


def get_orchestrator(tenant: DefaultTenantDep, container: ContainerDep) -> CallOrchestrator:
    return CallOrchestrator(
        booking=BookingService(
            calendar=tenant.calendar,
            horizon=timedelta(days=tenant.config.slots.booking_horizon_days),
        ),
        sms=tenant.sms,
        sessions=container.sessions,
        owner_phone=tenant.config.owner_phone,
        clock=container.clock,
    )


OrchestratorDep = Annotated[CallOrchestrator, Depends(get_orchestrator)]
