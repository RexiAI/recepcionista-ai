"""The FastAPI application factory."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from starlette.middleware.base import RequestResponseEndpoint

from app.api.errors import register_exception_handlers
from app.api.routers import calls, health, meta_webhooks, reports, twilio_webhooks, webhooks
from app.core.config import Settings, load_settings
from app.core.container import Container, build_container
from app.core.db import engine_for
from app.core.logging import configure_logging, new_trace_id, set_trace_id


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Configure logging and make sure the schema exists."""
    configure_logging()
    settings: Settings = app.state.settings
    engine_for(settings.database_url)
    yield


async def _trace_id_middleware(request: Request, call_next: RequestResponseEndpoint) -> Response:
    """Bind a trace id for every request so log lines correlate."""
    set_trace_id(request.headers.get("x-request-id") or new_trace_id())
    return await call_next(request)


def create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI:
    """Build an app. Tests pass their own settings and adapters."""
    config = settings if settings is not None else load_settings()
    adapters = container if container is not None else build_container(config)

    app = FastAPI(title="receptionist-ai", version="0.1.0", lifespan=_lifespan)
    app.state.settings = config
    app.state.container = adapters

    app.middleware("http")(_trace_id_middleware)
    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(calls.router, prefix="/v1")
    app.include_router(webhooks.router, prefix="/v1")
    app.include_router(reports.router, prefix="/v1")
    app.include_router(twilio_webhooks.router)
    app.include_router(meta_webhooks.router)
    return app


app = create_app()
