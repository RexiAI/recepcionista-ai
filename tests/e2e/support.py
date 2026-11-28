"""Shared helpers for the real-provider smoke tests (spec 011): env gating, tenant, audio."""

from __future__ import annotations

import asyncio
import base64
import os
import time
import wave
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient
from pipecat.audio import g711
from pipecat.audio.utils import create_stream_resampler
from pipecat.frames.frames import (
    EndFrame,
    Frame,
    InputAudioRawFrame,
    TranscriptionFrame,
    TTSAudioRawFrame,
    TTSSpeakFrame,
    TTSUpdateSettingsFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.services.settings import TTSSettings
from pipecat.workers.runner import WorkerRunner

from app.core.config import Settings
from app.core.container import build_container
from app.core.selfhosted_config import SelfHostedSettings
from app.core.tenant_config import TenantConfig
from app.core.webhook_signatures import twilio_signature
from app.main import create_app
from tests.support.media import SILENT_ULAW, Wire

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).parent / "fixtures"
STT_KEY = "RECEPTIONIST_STT_API_KEY"
TTS_CREDENTIALS = "RECEPTIONIST_TTS_CREDENTIALS"
LLM_KEY = "RECEPTIONIST_LLM_API_KEY"
TELEPHONY_TOKEN = "RECEPTIONIST_TELEPHONY_AUTH_TOKEN"
TELEPHONY_SID = "RECEPTIONIST_TELEPHONY_ACCOUNT_SID"
STREAM_URL = "wss://e2e.example.test/v1/voice/media-stream"
PHRASES = {
    "es": "Hola, quisiera pedir una cita para mañana por la tarde.",
    "en": "Hello, I would like to book an appointment for tomorrow afternoon.",
}
RUN_SECONDS = 30.0


def missing_reason(missing: Iterable[str]) -> str:
    """Skip/fail reason naming every missing variable once, sorted; never a value."""
    return f"missing env var(s): {', '.join(sorted(set(missing)))}"


def require_env(*names: str) -> dict[str, str]:
    """The named env vars; else skip (fail when ``E2E_REQUIRED=1``) naming each missing one.

    The reason never carries a value, only names.
    """
    missing = [name for name in names if not os.environ.get(name)]
    if missing:
        reason = missing_reason(missing)
        if os.environ.get("E2E_REQUIRED") == "1":
            pytest.fail(reason)
        pytest.skip(reason)
    return {name: os.environ[name] for name in names}


def example_config() -> TenantConfig:
    data = yaml.safe_load((ROOT / "config/tenants/example.yml").read_text(encoding="utf-8"))
    return TenantConfig.model_validate(data)


def example_selfhosted() -> SelfHostedSettings:
    config = example_config()
    assert config.voice is not None and config.voice.selfhosted is not None
    return config.voice.selfhosted


class Collector(FrameProcessor):
    """Terminal processor that keeps the frames of the wanted types."""

    def __init__(self, *kinds: type[Frame]) -> None:
        super().__init__()
        self.kinds = kinds
        self.frames: list[Any] = []

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, self.kinds):
            self.frames.append(frame)
        await self.push_frame(frame, direction)


async def run_frames(
    processors: list[FrameProcessor], frames: list[Frame], sample_rate: int
) -> None:
    """Feed ``frames`` (then an EndFrame) through ``processors`` and wait for the pipeline."""
    worker = PipelineWorker(
        Pipeline(processors),
        params=PipelineParams(audio_in_sample_rate=sample_rate, audio_out_sample_rate=sample_rate),
        idle_timeout_secs=None,
    )
    await worker.queue_frames([*frames, EndFrame()])
    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(worker)
    await asyncio.wait_for(runner.run(), timeout=RUN_SECONDS)


def read_wav(path: Path) -> tuple[bytes, int]:
    with wave.open(str(path), "rb") as wav:
        return wav.readframes(wav.getnframes()), wav.getframerate()


def audio_frames(pcm: bytes, sample_rate: int) -> list[Frame]:
    step = sample_rate // 50 * 2  # 20 ms of 16-bit mono
    return [
        InputAudioRawFrame(audio=pcm[i : i + step], sample_rate=sample_rate, num_channels=1)
        for i in range(0, len(pcm), step)
    ]


async def synthesize(tts: FrameProcessor, voice: str, text: str) -> bytes:
    """Run one utterance through a TTS service and return the PCM it produced."""
    sink = Collector(TTSAudioRawFrame)
    voice_frame = TTSUpdateSettingsFrame(delta=TTSSettings(voice=voice))
    await run_frames([tts, sink], [voice_frame, TTSSpeakFrame(text)], 16000)
    return b"".join(frame.audio for frame in sink.frames)


def transcripts(sink: Collector) -> list[TranscriptionFrame]:
    return [f for f in sink.frames if isinstance(f, TranscriptionFrame)]


@contextmanager
def call_app(tmp_path: Path) -> Iterator[TestClient]:
    """The real app (real providers, real VAD) serving the example tenant."""
    settings = Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'e2e.db'}",
        webhook_secret="e2e-webhook-secret",
        voice_media_stream_url=STREAM_URL,
    )
    container = build_container(settings, {"example": example_config()})
    with TestClient(create_app(settings=settings, container=container)) as client:
        yield client


def ws_call(client: TestClient, pcm: bytes, sample_rate: int) -> Wire:
    """Play the disclosure, speak ``pcm`` (then silence), wait for the reply audio, hang up."""
    token = os.environ[TELEPHONY_TOKEN]
    headers = {"x-twilio-signature": twilio_signature(STREAM_URL, {}, token)}
    start: dict[str, Any] = {
        "event": "start",
        "streamSid": "MZe2e",
        "start": {
            "streamSid": "MZe2e",
            "callSid": "CAe2e",
            "customParameters": {"tenant_id": "example"},
        },
    }
    with client.websocket_connect("/v1/voice/media-stream", headers=headers) as session:
        wire = Wire(session)
        wire.send({"event": "connected"})
        wire.send(start)
        wire.wait_for(lambda: wire.count("media") > 0, timeout=20.0)
        disclosure_media = _settle(wire)
        for chunk in _ulaw_chunks(pcm, sample_rate) + [SILENT_ULAW] * 100:
            wire.send({"event": "media", "media": {"payload": base64.b64encode(chunk).decode()}})
            time.sleep(0.02)
        wire.wait_for(lambda: wire.count("media") > disclosure_media, timeout=30.0)
        wire.send({"event": "stop", "streamSid": "MZe2e"})
    return wire


def _settle(wire: Wire) -> int:
    """Wait until the disclosure audio stops growing; return its message count."""
    last = -1
    while wire.count("media") != last:
        last = wire.count("media")
        time.sleep(1.0)
    return last


def _ulaw_chunks(pcm: bytes, sample_rate: int) -> list[bytes]:
    resampler = create_stream_resampler()
    pcm8k = asyncio.run(resampler.resample(pcm, sample_rate, 8000))
    ulaw = g711.pcm_to_ulaw(pcm8k)
    return [ulaw[i : i + 160] for i in range(0, len(ulaw), 160)]
