"""Runs one call's pipeline over the Twilio media WebSocket until it ends."""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from collections.abc import Callable
from typing import Any

from fastapi import WebSocket
from loguru import logger
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport
from pipecat.workers.runner import WorkerRunner
from starlette.websockets import WebSocketState

from app.adapters.voice.selfhosted.media_pipeline import (
    TELEPHONY_SAMPLE_RATE,
    CallContext,
    CallServices,
    build_pipeline,
)
from app.services.media_call import CallEnd

log = logging.getLogger(__name__)

STOP_EVENT = "stop"
_PIPECAT_LOG_LEVEL = "WARNING"


def configure_pipecat_logging() -> None:
    """Pipecat logs through loguru at DEBUG (transcripts included); keep only warnings."""
    logger.remove()
    logger.add(sys.stderr, level=_PIPECAT_LOG_LEVEL)


class StopAwareSocket:
    """A WebSocket that reports Twilio's ``stop`` event; everything else is delegated."""

    def __init__(self, websocket: WebSocket, on_stop: Callable[[], None]) -> None:
        self._websocket = websocket
        self._on_stop = on_stop

    def __getattr__(self, name: str) -> Any:
        return getattr(self._websocket, name)

    async def receive(self) -> Any:
        message = await self._websocket.receive()
        if _is_stop(message.get("text")):
            self._on_stop()
        return message


def _is_stop(text: str | None) -> bool:
    if not text or STOP_EVENT not in text:
        return False
    try:
        return bool(json.loads(text).get("event") == STOP_EVENT)
    except (ValueError, AttributeError):
        return False


async def run_media_call(
    websocket: WebSocket, ctx: CallContext, services: CallServices, end: CallEnd
) -> None:
    """Run the pipeline until Twilio stops the stream or the socket drops; always end the call."""
    holder: dict[str, PipelineWorker] = {}

    def stop() -> None:
        asyncio.get_running_loop().create_task(holder["worker"].cancel(reason="twilio stop"))

    transport = FastAPIWebsocketTransport(
        StopAwareSocket(websocket, stop),  # type: ignore[arg-type]
        FastAPIWebsocketParams(
            audio_in_enabled=True, audio_out_enabled=True, serializer=services.serializer
        ),
    )
    holder["worker"] = _worker(ctx, services, transport)

    @transport.event_handler("on_client_disconnected")  # type: ignore[untyped-decorator]
    async def _on_disconnect(_transport: Any, _client: Any) -> None:
        await holder["worker"].cancel(reason="socket disconnected")

    try:
        await _run(holder["worker"])
    except Exception:
        log.exception(
            "media pipeline failed: tenant=%s call=%s", ctx.tenant.config.tenant_id, ctx.call_id
        )
    finally:
        end.run(services.flow.languages)
        await _close(websocket)


def _worker(
    ctx: CallContext, services: CallServices, transport: FastAPIWebsocketTransport
) -> PipelineWorker:
    params = PipelineParams(
        audio_in_sample_rate=TELEPHONY_SAMPLE_RATE, audio_out_sample_rate=TELEPHONY_SAMPLE_RATE
    )
    return PipelineWorker(build_pipeline(ctx, services, transport), params=params)


async def _run(worker: PipelineWorker) -> None:
    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(worker)
    await runner.run()


async def _close(websocket: WebSocket) -> None:
    if websocket.application_state == WebSocketState.CONNECTED:
        try:
            await websocket.close()
        except RuntimeError:
            log.debug("socket already closed")
