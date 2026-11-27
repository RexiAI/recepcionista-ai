"""The Twilio Media Streams WebSocket: handshake checks, then the call's pipeline."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from collections.abc import Mapping
from typing import Any, cast

from fastapi import APIRouter, WebSocket
from sqlmodel import Session
from starlette.websockets import WebSocketDisconnect

from app.adapters.voice.selfhosted.media_pipeline import (
    CallContext,
    CallServices,
    MediaDeps,
    build_call_services,
    selfhosted_secret_envs,
)
from app.adapters.voice.selfhosted.media_session import run_media_call
from app.core.config import Settings
from app.core.container import Container
from app.core.db import engine_for
from app.core.tenants import TenantContainer
from app.core.webhook_signatures import valid_twilio_signature
from app.domain.errors import TenantConfigError
from app.repositories.sqlite_call_log import SqliteCallLogStore
from app.repositories.voice_usage import SqliteVoiceUsageStore
from app.services.media_call import CallEnd, EndOfCallPorts
from app.services.voice_usage import VoiceUsageService

log = logging.getLogger(__name__)

MEDIA_PATH = "/v1/voice/media-stream"
SIGNATURE_HEADER = "x-twilio-signature"
POLICY_VIOLATION = 1008

router = APIRouter(tags=["voice"])


async def _read_start(websocket: WebSocket) -> dict[str, Any] | None:
    """The Twilio ``start`` message, skipping ``connected``; None when the socket closes first."""
    while True:
        try:
            raw = await websocket.receive_text()
        except WebSocketDisconnect:
            return None
        message = _parse(raw)
        if message.get("event") == "start":
            return message


def _parse(raw: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw)
    except ValueError:
        return {}
    return cast(dict[str, Any], parsed) if isinstance(parsed, dict) else {}


async def _start_within_timeout(websocket: WebSocket, deps: MediaDeps) -> dict[str, Any] | None:
    reader = asyncio.ensure_future(_read_start(websocket))
    timer = asyncio.ensure_future(deps.sleep(deps.start_timeout_seconds))
    await asyncio.wait({reader, timer}, return_when=asyncio.FIRST_COMPLETED)
    timer.cancel()
    if not reader.done():
        reader.cancel()
        return None
    return reader.result()


def _tenant_id(start: Mapping[str, Any]) -> str:
    custom = (start.get("start") or {}).get("customParameters") or {}
    return str(custom.get("tenant_id", ""))


def _selfhosted_tenant(container: Container, start: Mapping[str, Any]) -> TenantContainer | None:
    tenant_id = _tenant_id(start)
    tenant = container.tenants.by_tenant_id(tenant_id) if tenant_id else None
    voice = tenant.config.voice if tenant else None
    return tenant if voice is not None and voice.selfhosted is not None else None


def _signature_ok(websocket: WebSocket, tenant: TenantContainer, settings: Settings) -> bool:
    voice = tenant.config.voice
    block = voice.selfhosted if voice else None
    token = os.environ.get(block.telephony.auth_token_env, "") if block else ""
    if not token or not settings.voice_media_stream_url:
        return False
    provided = websocket.headers.get(SIGNATURE_HEADER)
    return valid_twilio_signature(settings.voice_media_stream_url, {}, token, provided)


def _missing_secrets(ctx: CallContext, deps: MediaDeps) -> list[str]:
    return [name for name in selfhosted_secret_envs(ctx, deps) if not os.environ.get(name)]


async def _reject(websocket: WebSocket, reason: str) -> None:
    log.warning("media stream rejected: %s", reason)
    await websocket.close(code=POLICY_VIOLATION)


@router.websocket(MEDIA_PATH)
async def media_stream(websocket: WebSocket) -> None:
    """Accept Twilio's stream, verify who is calling, then run the voice pipeline."""
    await websocket.accept()
    state = websocket.app.state
    settings: Settings = state.settings
    container: Container = state.container
    deps: MediaDeps = state.media
    start = await _start_within_timeout(websocket, deps)
    if start is None:
        await _reject(websocket, "no start message")
        return
    tenant = _selfhosted_tenant(container, start)
    if tenant is None:
        await _reject(websocket, "unknown or non-selfhosted tenant")
    elif not _signature_ok(websocket, tenant, settings):
        await _reject(websocket, "invalid or missing signature")
    else:
        await _serve(websocket, tenant, start, container, settings, deps)


async def _serve(
    websocket: WebSocket,
    tenant: TenantContainer,
    start: Mapping[str, Any],
    container: Container,
    settings: Settings,
    deps: MediaDeps,
) -> None:
    params = start["start"]
    ctx = CallContext(tenant, params.get("callSid", ""), params.get("streamSid", ""))
    services = _services_or_none(ctx, deps)
    if services is None:
        await websocket.close(code=POLICY_VIOLATION)
        return
    started = deps.clock()
    with Session(engine_for(settings.database_url)) as db:
        ports = EndOfCallPorts(
            container.sessions,
            SqliteCallLogStore(db),
            VoiceUsageService(SqliteVoiceUsageStore(db)),
            deps.clock,
            container.clock,
        )
        end = CallEnd(tenant, services.session, ctx.call_id, started, ports)
        await run_media_call(websocket, ctx, services, end)


def _services_or_none(ctx: CallContext, deps: MediaDeps) -> CallServices | None:
    """The call's services, or None (already logged) when config or secrets make it unservable."""
    missing = _missing_secrets(ctx, deps)
    if missing:
        log.error("media stream refused: env var(s) unset or empty: %s", ", ".join(missing))
        return None
    try:
        return build_call_services(ctx, deps)
    except TenantConfigError as exc:
        log.error("media stream refused: %s", exc)
        return None
