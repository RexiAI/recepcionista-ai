"""The FastAPI application factory."""

from __future__ import annotations

import asyncio
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from sqlmodel import Session
from starlette.middleware.base import RequestResponseEndpoint

from app.adapters.voice.selfhosted.media_pipeline import MediaDeps, default_media_deps
from app.adapters.voice.selfhosted.media_session import configure_pipecat_logging
from app.api.errors import register_exception_handlers
from app.api.routers import (
    admin,
    calls,
    health,
    inbox,
    meta_webhooks,
    reports,
    twilio_webhooks,
    voice_media,
    webhooks,
)
from app.core.config import Settings, load_settings
from app.core.container import Container, build_container
from app.core.db import engine_for
from app.core.logging import configure_logging, new_trace_id, set_trace_id
from app.domain.errors import TenantConfigError
from app.repositories.conversation_store import ConversationStore
from app.services.admin_auth import SESSION_KEY_VAR, AdminAuth
from app.services.retention import PURGE_INTERVAL_SECONDS, RetentionService, purge_loop


def _purge_message_log(app: FastAPI) -> int:
    """Delete message-log entries past the retention window, in their own session."""
    settings: Settings = app.state.settings
    container: Container = app.state.container
    with Session(engine_for(settings.database_url)) as session:
        retention = RetentionService(
            ConversationStore(session), settings.message_log_retention_days, container.clock
        )
        return retention.purge()


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Configure logging, make sure the schema exists, purge now and then every 24 h."""
    configure_logging()
    configure_pipecat_logging()
    settings: Settings = app.state.settings
    engine_for(settings.database_url)
    _purge_message_log(app)
    schedule = asyncio.create_task(
        purge_loop(lambda: _purge_message_log(app), PURGE_INTERVAL_SECONDS)
    )
    try:
        yield
    finally:
        schedule.cancel()


async def _trace_id_middleware(request: Request, call_next: RequestResponseEndpoint) -> Response:
    """Bind a trace id for every request so log lines correlate."""
    set_trace_id(request.headers.get("x-request-id") or new_trace_id())
    return await call_next(request)


def _admin_auth(config: Settings, adapters: Container) -> AdminAuth:
    """Fail closed: a tenant with an admin block needs the session secret to start."""
    secret = config.admin_session_secret
    if not secret:
        if any(t.config.admin for t in adapters.tenants.all()):
            raise TenantConfigError(
                f"{SESSION_KEY_VAR} must be set: a tenant enables the admin page"
            )
        secret = secrets.token_hex(32)  # no admin tenant: sessions can never be issued anyway
    return AdminAuth(secret, adapters.clock)


def create_app(
    settings: Settings | None = None,
    container: Container | None = None,
    media: MediaDeps | None = None,
) -> FastAPI:
    """Build an app. Tests pass their own settings and adapters."""
    config = settings if settings is not None else load_settings()
    adapters = container if container is not None else build_container(config)

    app = FastAPI(title="receptionist-ai", version="0.1.0", lifespan=_lifespan)
    app.state.settings = config
    app.state.container = adapters
    app.state.media = media if media is not None else default_media_deps()
    app.state.admin_auth = _admin_auth(config, adapters)

    app.middleware("http")(_trace_id_middleware)
    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(calls.router, prefix="/v1")
    app.include_router(webhooks.router, prefix="/v1")
    app.include_router(reports.router, prefix="/v1")
    app.include_router(twilio_webhooks.router)
    app.include_router(voice_media.router)
    app.include_router(meta_webhooks.router)
    app.include_router(inbox.router)
    app.include_router(admin.router)
    return app


app = create_app()
