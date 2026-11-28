"""Assembles one call's pipecat pipeline from the tenant config.

``build_call_services`` is pure wiring (no I/O, no network): the vendor services come from the
STT/TTS/LLM registries, so swapping a vendor never touches this file. ``build_pipeline`` links
them, with the Twilio transport, into the runnable pipeline.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADAnalyzer
from pipecat.pipeline.pipeline import Pipeline
from pipecat.processors.frame_processor import FrameProcessor
from pipecat.serializers.twilio import TwilioFrameSerializer
from pipecat.transports.base_transport import BaseTransport

from app.adapters.voice.selfhosted.flow import (
    CallFlow,
    TurnClock,
    generic_error_for,
)
from app.adapters.voice.selfhosted.llm import LlmProviderRegistry, default_llm_registry
from app.adapters.voice.selfhosted.output_tap import OutputTap
from app.adapters.voice.selfhosted.processors import CallProcessor
from app.adapters.voice.selfhosted.providers import (
    SttProviderRegistry,
    TtsProviderRegistry,
    default_stt_registry,
    default_tts_registry,
    selfhosted_settings,
)
from app.adapters.voice.selfhosted.vad_processor import VadProcessor
from app.core.tenants import TenantContainer
from app.domain.ports import LlmClient
from app.services.voice_session import CallSession

TELEPHONY_SAMPLE_RATE = 8000
START_TIMEOUT_SECONDS = 10.0


@dataclass(frozen=True)
class MediaDeps:
    """Everything the media route needs from outside: vendor registries, clock, timers."""

    stt: SttProviderRegistry
    tts: TtsProviderRegistry
    llm: LlmProviderRegistry
    vad: Callable[[], VADAnalyzer]
    clock: Callable[[], float]
    sleep: Callable[[float], Awaitable[None]]
    start_timeout_seconds: float = START_TIMEOUT_SECONDS


def default_media_deps() -> MediaDeps:
    return MediaDeps(
        stt=default_stt_registry(),
        tts=default_tts_registry(),
        llm=default_llm_registry(),
        vad=lambda: SileroVADAnalyzer(sample_rate=TELEPHONY_SAMPLE_RATE),
        clock=time.monotonic,
        sleep=asyncio.sleep,
    )


@dataclass(frozen=True)
class CallContext:
    tenant: TenantContainer
    call_id: str
    stream_sid: str


@dataclass(frozen=True)
class CallServices:
    """The vendor-facing parts of one call, before they are linked into a pipeline."""

    stt: FrameProcessor
    llm: LlmClient
    tts: FrameProcessor
    vad: VADAnalyzer
    serializer: TwilioFrameSerializer
    session: CallSession
    flow: CallFlow


def build_call_services(ctx: CallContext, deps: MediaDeps) -> CallServices:
    """Build every vendor service for the call; secrets are read from the tenant's env names."""
    config = ctx.tenant.config
    llm = deps.llm.build(config)
    stt = deps.stt.build(config)
    tts = deps.tts.build(config)
    session = CallSession(ctx.call_id, config, ctx.tenant.calendar, llm, deps.clock)
    flow = CallFlow(
        config.tenant_id,
        ctx.call_id,
        deps.clock,
        TurnClock(),
        generic_error_for(config.locale, session.voice_for(None)),
    )
    return CallServices(stt, llm, tts, deps.vad(), _serializer(ctx), session, flow)


def _serializer(ctx: CallContext) -> TwilioFrameSerializer:
    params = TwilioFrameSerializer.InputParams(
        audio_in_sample_rate=TELEPHONY_SAMPLE_RATE,
        audio_out_sample_rate=TELEPHONY_SAMPLE_RATE,
        auto_hang_up=False,
    )
    return TwilioFrameSerializer(stream_sid=ctx.stream_sid, call_sid=ctx.call_id, params=params)


def build_pipeline(services: CallServices, transport: BaseTransport) -> Pipeline:
    """transport in → VAD → STT → call turns → TTS → latency tap → transport out."""
    call = CallProcessor(services.session, services.flow)
    return Pipeline(
        [
            transport.input(),
            VadProcessor(services.vad),
            services.stt,
            call,
            services.tts,
            OutputTap(services.session, services.flow),
            transport.output(),
        ]
    )


def selfhosted_secret_envs(ctx: CallContext, deps: MediaDeps) -> list[str]:
    """The env var names this call needs (stt, tts, llm), for a pre-flight check."""
    config = ctx.tenant.config
    return [
        deps.stt.secret_env(config),
        deps.tts.secret_env(config),
        selfhosted_settings(config).llm.api_key_env,
    ]
