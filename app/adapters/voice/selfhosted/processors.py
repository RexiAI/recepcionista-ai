"""The pipecat processors of one call: VAD, the conversation turn loop, and the audio tap.

``CallProcessor`` sits between STT and TTS and owns the call's conversation behaviour
(disclosure first, barge-in, one turn per final transcript, per-stage latency). It talks to the
tenant's ``CallSession``; no vendor type is visible here.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass

from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    Frame,
    StartFrame,
    TranscriptionFrame,
    TTSAudioRawFrame,
    TTSSpeakFrame,
    TTSUpdateSettingsFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.services.settings import TTSSettings

from app.domain.message_catalog import messages_for
from app.services.voice_session import CallSession, Utterance

log = logging.getLogger(__name__)

MS_PER_SECOND = 1000


@dataclass
class TurnClock:
    """Timestamps (seconds, injected clock) of the turn in progress."""

    speech_end: float | None = None
    final_transcript: float | None = None
    reply_text: float | None = None
    awaiting_first_audio: bool = False

    def stage_ms(self, first_audio: float) -> dict[str, int] | None:
        if None in (self.final_transcript, self.reply_text):
            return None
        final, reply = self.final_transcript or 0.0, self.reply_text or 0.0
        start = final if self.speech_end is None else self.speech_end
        return {
            "stt_ms": _ms(final - start),
            "llm_ms": _ms(reply - final),
            "tts_ms": _ms(first_audio - reply),
        }


def _ms(seconds: float) -> int:
    return round(seconds * MS_PER_SECOND)


@dataclass
class CallFlow:
    """State shared by the call's processors (all of them run on one event loop)."""

    tenant_id: str
    call_id: str
    clock: Callable[[], float]
    turn: TurnClock
    disclosure_pending: bool = True
    bot_speaking: bool = False
    languages: tuple[str, ...] = ()


class CallProcessor(FrameProcessor):
    """Disclosure on start, a spoken reply per final transcript, barge-in on caller speech."""

    def __init__(self, session: CallSession, flow: CallFlow, generic_error: Utterance) -> None:
        super().__init__()
        self._session = session
        self._flow = flow
        self._generic_error = generic_error

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, StartFrame):
            await self.push_frame(frame, direction)
            await self._speak(self._session.opening(), interruptible=False)
        elif isinstance(frame, TranscriptionFrame):
            await self._on_transcript(frame)
        else:
            await self._observe(frame)
            await self.push_frame(frame, direction)

    async def _observe(self, frame: Frame) -> None:
        flow = self._flow
        if isinstance(frame, BotStartedSpeakingFrame):
            flow.bot_speaking = True
        elif isinstance(frame, BotStoppedSpeakingFrame):
            flow.bot_speaking = False
            flow.disclosure_pending = False
        elif isinstance(frame, VADUserStartedSpeakingFrame):
            await self._on_speech_start()
        elif isinstance(frame, VADUserStoppedSpeakingFrame):
            self._on_speech_stop()

    async def _on_speech_start(self) -> None:
        if self._flow.disclosure_pending or not self._flow.bot_speaking:
            return
        self._flow.bot_speaking = False
        self._flow.turn.awaiting_first_audio = False
        await self.broadcast_interruption()  # type: ignore[no-untyped-call]

    def _on_speech_stop(self) -> None:
        if self._flow.disclosure_pending:
            return
        self._flow.turn.speech_end = self._flow.clock()
        self._session.mark_caller_speech_end()

    async def _on_transcript(self, frame: TranscriptionFrame) -> None:
        flow = self._flow
        if flow.disclosure_pending or not frame.text.strip():
            return
        language = str(frame.language.value) if frame.language else None
        if language:
            flow.languages = (*flow.languages, language)
        flow.turn.final_transcript = flow.clock()
        utterance = await self._respond(frame.text, language)
        flow.turn.reply_text = flow.clock()
        flow.turn.awaiting_first_audio = True
        await self._speak(utterance, interruptible=True)

    async def _respond(self, text: str, language: str | None) -> Utterance:
        try:
            return await asyncio.to_thread(self._session.respond, text, language)
        except Exception:  # a broken model must not end the call
            log.exception(
                "turn failed: tenant=%s call=%s", self._flow.tenant_id, self._flow.call_id
            )
            return self._generic_error

    async def _speak(self, utterance: Utterance, *, interruptible: bool) -> None:
        await self.push_frame(TTSUpdateSettingsFrame(delta=TTSSettings(voice=utterance.voice)))
        frame = TTSSpeakFrame(utterance.text)
        frame.interruptible = interruptible
        await self.push_frame(frame)


class OutputTap(FrameProcessor):
    """After TTS: spots the first audio frame of a reply and reports its latency."""

    def __init__(self, session: CallSession, flow: CallFlow) -> None:
        super().__init__()
        self._session = session
        self._flow = flow

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, TTSAudioRawFrame) and self._flow.turn.awaiting_first_audio:
            self._first_audio()
        await self.push_frame(frame, direction)

    def _first_audio(self) -> None:
        flow = self._flow
        flow.turn.awaiting_first_audio = False
        stages = flow.turn.stage_ms(flow.clock())
        flow.turn.speech_end = None
        self._session.mark_first_audio()
        if stages is None:
            return
        fields = {**stages, "tenant_id": flow.tenant_id, "call_id": flow.call_id}
        log.info(
            "turn latency: tenant=%s call=%s stt_ms=%d llm_ms=%d tts_ms=%d",
            flow.tenant_id,
            flow.call_id,
            stages["stt_ms"],
            stages["llm_ms"],
            stages["tts_ms"],
            extra={"fields": fields},
        )


def generic_error_for(locale: str, voice: str) -> Utterance:
    return Utterance(messages_for(locale).generic_error, voice)
