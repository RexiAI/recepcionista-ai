"""Fixtures for the Twilio media-stream route (spec 011): fake pipecat services and a wire client.

The fakes are real pipecat ``FrameProcessor`` s, so the whole pipeline (transport, serializer,
our processors) runs for real; only the vendors (STT, TTS, LLM, VAD model) are scripted.
"""

from __future__ import annotations

import asyncio
import base64
import json
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import Future
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from pipecat.audio.vad.vad_analyzer import VADAnalyzer
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    Frame,
    InputAudioRawFrame,
    InterimTranscriptionFrame,
    StartFrame,
    TranscriptionFrame,
    TTSAudioRawFrame,
    TTSSpeakFrame,
    TTSStartedFrame,
    TTSStoppedFrame,
    TTSUpdateSettingsFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.transcriptions.language import Language
from starlette.websockets import WebSocketDisconnect

from app.adapters.voice.selfhosted.llm import LlmProviderRegistry
from app.adapters.voice.selfhosted.media_pipeline import MediaDeps
from app.adapters.voice.selfhosted.providers import SttProviderRegistry, TtsProviderRegistry
from app.core.webhook_signatures import twilio_signature
from app.domain.llm import LlmReply
from app.domain.result import Ok
from tests.support.selfhosted import (
    MEDIA_URL,
    TENANT_TELEPHONY_TOKEN,
    FakeClock,
    ScriptedLlm,
    ShRig,
    sh_app,
)
from tests.support.whatsapp import FakeCalendar

LOUD_ULAW = b"\x00\x80" * 80  # a loud square wave (a constant would read as silence)
SILENT_ULAW = b"\xff" * 160
CHUNK = b"\x01\x02" * 160
WAIT_SECONDS = 8.0


class NullVad(VADAnalyzer):
    """A VAD that never hears speech; the fake STT injects the VAD events instead."""

    def num_frames_required(self) -> int:
        return 160

    def voice_confidence(self, buffer: bytes) -> float:
        return 0.0


class LoudVad(VADAnalyzer):
    """A VAD that hears speech in loud μ-law audio (``LOUD_ULAW``) and silence otherwise."""

    def num_frames_required(self) -> int:
        return 160

    def voice_confidence(self, buffer: bytes) -> float:
        samples = memoryview(buffer).cast("h")
        return 1.0 if max(abs(s) for s in samples) > 1000 else 0.0


class FakeStt(FrameProcessor):
    """Passes frames through; the test injects VAD events and transcripts from its own thread."""

    def __init__(self, fail_on_audio: bool = False) -> None:
        super().__init__()
        self.fail_on_audio = fail_on_audio
        self._loop: asyncio.AbstractEventLoop | None = None

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, StartFrame):
            self._loop = asyncio.get_running_loop()
        if self.fail_on_audio and isinstance(frame, InputAudioRawFrame):
            raise RuntimeError("stt stream broke")
        await self.push_frame(frame, direction)

    def _emit(self, frame: Frame) -> None:
        assert self._loop is not None, "pipeline not started"
        asyncio.run_coroutine_threadsafe(self.push_frame(frame), self._loop).result(WAIT_SECONDS)

    def say(self, text: str, language: str = "es-ES", final: bool = True) -> None:
        kind = TranscriptionFrame if final else InterimTranscriptionFrame
        stamp = datetime.now(tz=UTC).isoformat()
        self._emit(kind(text=text, user_id="", timestamp=stamp, language=Language(language)))

    def say_nowait(self, text: str, language: str = "es-ES") -> Future[None]:
        """Queue a final transcript without waiting for the pipeline to finish handling it."""
        assert self._loop is not None, "pipeline not started"
        stamp = datetime.now(tz=UTC).isoformat()
        frame = TranscriptionFrame(
            text=text, user_id="", timestamp=stamp, language=Language(language)
        )
        return asyncio.run_coroutine_threadsafe(self.push_frame(frame), self._loop)

    def vad_start(self) -> None:
        self._emit(VADUserStartedSpeakingFrame())

    def vad_stop(self) -> None:
        self._emit(VADUserStoppedSpeakingFrame())


class FakeTts(FrameProcessor):
    """Records (text, voice, interruptible) and emits ``chunks`` audio frames per utterance."""

    def __init__(self, chunks: int = 3, chunk_delay: float = 0.0) -> None:
        super().__init__()
        self.chunks = chunks
        self.chunk_delay = chunk_delay
        self.calls: list[tuple[str, str | None, bool]] = []
        self.voice: str | None = None
        self.release = threading.Event()
        self.release.set()
        self.bot_started = 0
        self.bot_stopped = 0
        self.on_first_audio: Callable[[], None] | None = None
        self._first_audio_seen = False

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, TTSUpdateSettingsFrame):
            self.voice = getattr(frame.delta, "voice", None)
        elif isinstance(frame, TTSSpeakFrame):
            await self._speak(frame)
            return
        await self.push_frame(frame, direction)
        self._count_bot_events(frame)

    def _count_bot_events(self, frame: Frame) -> None:
        if isinstance(frame, BotStartedSpeakingFrame):
            self.bot_started += 1
        elif isinstance(frame, BotStoppedSpeakingFrame):
            self.bot_stopped += 1

    async def _speak(self, frame: TTSSpeakFrame) -> None:
        self.calls.append((frame.text, self.voice, frame.interruptible))
        while not self.release.is_set():
            await asyncio.sleep(0.01)
        await self.push_frame(TTSStartedFrame())
        for _ in range(self.chunks):
            if self.on_first_audio is not None and not self._first_audio_seen:
                self._first_audio_seen = True
                self.on_first_audio()
            await self.push_frame(TTSAudioRawFrame(CHUNK, 8000, 1))
            await asyncio.sleep(self.chunk_delay)
        await self.push_frame(TTSStoppedFrame())


class Wire:
    """The test's end of the websocket: a reader thread collects every message the server sends."""

    def __init__(self, session: Any) -> None:
        self._session = session
        self.messages: list[dict[str, Any]] = []
        self.close_code: int | None = None
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()

    def _read(self) -> None:
        while True:
            try:
                self.messages.append(json.loads(self._session.receive_text()))
            except WebSocketDisconnect as closed:
                self.close_code = closed.code
                return
            except Exception:  # the test client is shutting down
                return

    def send(self, message: dict[str, Any]) -> None:
        self._session.send_text(json.dumps(message))

    def send_audio(self, ulaw: bytes = SILENT_ULAW) -> None:
        payload = base64.b64encode(ulaw).decode()
        self.send({"event": "media", "media": {"payload": payload}})

    def count(self, event: str) -> int:
        return sum(1 for m in list(self.messages) if m.get("event") == event)

    def wait_for(self, predicate: Callable[[], bool], timeout: float = WAIT_SECONDS) -> bool:
        return wait_until(predicate, timeout)


def wait_until(predicate: Callable[[], bool], timeout: float = WAIT_SECONDS) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


@dataclass
class MediaRig:
    sh: ShRig
    stt: FakeStt
    tts: FakeTts
    llm: ScriptedLlm
    clock: FakeClock
    built: list[str] = field(default_factory=list)
    deps: MediaDeps | None = None

    @property
    def client(self) -> TestClient:
        return self.sh.client


def signed_headers(token: str = TENANT_TELEPHONY_TOKEN, url: str = MEDIA_URL) -> dict[str, str]:
    return {"x-twilio-signature": twilio_signature(url, {}, token)}


def start_message(
    tenant_id: str = "t1", call_sid: str = "CA1", stream_sid: str = "MZ1"
) -> dict[str, Any]:
    return {
        "event": "start",
        "streamSid": stream_sid,
        "start": {
            "streamSid": stream_sid,
            "callSid": call_sid,
            "customParameters": {"tenant_id": tenant_id},
        },
    }


@contextmanager
def media_app(
    tmp_path: Path,
    *,
    replies: Sequence[Any] = (),
    llm: ScriptedLlm | None = None,
    stt: FakeStt | None = None,
    tts: FakeTts | None = None,
    vad: VADAnalyzer | None = None,
    sleep: Callable[[float], Any] | None = None,
    calendar: FakeCalendar | None = None,
    extra_stt: dict[str, Any] | None = None,
    extra_tts: dict[str, Any] | None = None,
    **tenant_overrides: Any,
) -> Iterator[MediaRig]:
    """The real app with a ``t1`` selfhosted tenant; STT/TTS/LLM/VAD are the fakes above."""
    tenant_overrides.setdefault("tenant_id", "t1")
    with sh_app(tmp_path, calendar=calendar, **tenant_overrides) as sh:
        clock = FakeClock()
        scripted = llm or ScriptedLlm(list(replies))
        rig = MediaRig(sh, stt or FakeStt(), tts or FakeTts(), scripted, clock)
        stt_registry, tts_registry = SttProviderRegistry(), TtsProviderRegistry()
        llm_registry = LlmProviderRegistry()
        stt_registry.register("deepgram", _builder(rig, "stt", rig.stt))
        tts_registry.register("google", _builder(rig, "tts", rig.tts))
        llm_registry.register("deepseek", _builder(rig, "llm", rig.llm))
        for name, service in (extra_stt or {}).items():
            stt_registry.register(name, _builder(rig, "stt", service))
        for name, service in (extra_tts or {}).items():
            tts_registry.register(name, _builder(rig, "tts", service))
        deps = MediaDeps(
            stt=stt_registry,
            tts=tts_registry,
            llm=llm_registry,
            vad=lambda: vad or NullVad(sample_rate=8000),
            clock=clock,
            sleep=sleep or asyncio.sleep,
        )
        rig.deps = deps
        sh.client.app.state.media = deps  # type: ignore[attr-defined]
        yield rig


def _builder(rig: MediaRig, role: str, service: Any) -> Callable[[Any, str], Any]:
    """A registry builder that returns ``service`` and records that ``role`` was constructed."""

    def build(block: Any, secret: str) -> Any:
        rig.built.append(role)
        return service

    return build


@contextmanager
def open_call(
    rig: MediaRig,
    *,
    headers: dict[str, str] | None = None,
    start: dict[str, Any] | None = None,
    send_start: bool = True,
) -> Iterator[Wire]:
    """Connect to the media stream and (by default) send ``connected`` + ``start``."""
    sent = headers if headers is not None else signed_headers()
    with rig.client.websocket_connect("/v1/voice/media-stream", headers=sent) as session:
        wire = Wire(session)
        if send_start:
            wire.send({"event": "connected", "protocol": "Call", "version": "1.0.0"})
            wire.send(start or start_message())
        yield wire


def reply(text: str) -> Ok[LlmReply]:
    """A scripted LLM reply with no tool calls."""
    return Ok(LlmReply(text, ()))


def disclosure_done(rig: MediaRig) -> bool:
    """True once the (non-interruptible) disclosure has been fully played."""
    return rig.tts.bot_stopped >= 1


def last_media_after_clear(wire: Wire) -> int:
    """How many ``media`` messages followed the first ``clear`` message."""
    events = [m["event"] for m in list(wire.messages)]
    return events[events.index("clear") + 1 :].count("media") if "clear" in events else -1
