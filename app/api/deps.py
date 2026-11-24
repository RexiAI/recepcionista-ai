"""Shared dependencies: settings, the app's adapters, the store, the services."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from typing import Annotated, cast

from fastapi import Depends, Request
from sqlmodel import Session

from app.core.config import Settings
from app.core.container import Container
from app.core.db import engine_for
from app.domain.ports import CallLogStore
from app.repositories.sqlite_call_log import SqliteCallLogStore
from app.services.booking_service import BookingService
from app.services.end_of_call import EndOfCallHandler
from app.services.orchestration import CallOrchestrator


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


def get_booking_service(settings: SettingsDep, container: ContainerDep) -> BookingService:
    return BookingService(
        calendar=container.calendar,
        horizon=timedelta(days=settings.booking_horizon_days),
    )


def get_orchestrator(settings: SettingsDep, container: ContainerDep) -> CallOrchestrator:
    return CallOrchestrator(
        booking=get_booking_service(settings, container),
        sms=container.sms,
        sessions=container.sessions,
        owner_phone=settings.owner_phone,
        clock=container.clock,
    )


def get_end_of_call_handler(
    settings: SettingsDep, store: CallLogStoreDep, container: ContainerDep
) -> EndOfCallHandler:
    return EndOfCallHandler(logs=store, sms=container.sms, owner_phone=settings.owner_phone)


OrchestratorDep = Annotated[CallOrchestrator, Depends(get_orchestrator)]
EndOfCallHandlerDep = Annotated[EndOfCallHandler, Depends(get_end_of_call_handler)]
