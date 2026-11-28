"""The pipecat processor of one call: the conversation turn loop between STT and TTS.

``CallProcessor`` owns the call's conversation behaviour (disclosure first, barge-in, one turn
per final transcript). It talks to the tenant's ``CallSession`` and to the per-call ``CallFlow``;
no vendor type is visible here.

A turn runs in its own task so the frame loop keeps moving while the model thinks: that is what
lets a caller interrupt a reply that has not been generated yet.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import Awaitable, Callable

from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    Frame,
    InterimTranscriptionFrame,
    InterruptionFrame,
    StartFrame,
    TranscriptionFrame,
    TTSSpeakFrame,
    TTSUpdateSettingsFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.services.settings import TTSSettings

from app.adapters.voice.selfhosted.flow import (
    CallFlow,
    LiveTurn,
    TurnClock,
    generic_error_for,
    reply_at_risk,
    was_cancelled,
)
from app.services.voice_session import CallSession, Utterance
from app.services.voice_turns import TurnResult

log = logging.getLogger(__name__)

# TurnClock and generic_error_for keep their historical import path: the media wiring and the
# unit tests of the latency stages import them from here.
__all__ = ["CallProcessor", "TurnClock", "generic_error_for"]


class CallProcessor(FrameProcessor):
    """Disclosure on start, a spoken reply per final transcript, barge-in on caller speech."""

    def __init__(self, session: CallSession, flow: CallFlow) -> None:
        super().__init__()
        self._session = session
        self._flow = flow
        self._live: LiveTurn | None = None

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, StartFrame):
            await self.push_frame(frame, direction)
            await self._speak(self._session.opening(), interruptible=False)
        elif isinstance(frame, InterimTranscriptionFrame):
            if frame.text.strip():
                await self._interrupt()
            await self.push_frame(frame, direction)
        elif isinstance(frame, TranscriptionFrame):
            await self._on_transcript(frame)
        else:
            await self._observe(frame)
            await self.push_frame(frame, direction)

    async def cleanup(self) -> None:
        """Release the turn task too: the base cleanup only knows about its own tasks."""
        live, self._live = self._live, None
        if live is not None:
            await self._discard(live)
        base_cleanup: Callable[[], Awaitable[None]] = super().cleanup
        await base_cleanup()

    async def _observe(self, frame: Frame) -> None:
        """Update what the call is doing from the frames the pipeline reports.

        The frame types are mutually exclusive, so the checks never cascade: each one asks about
        its own type only.
        """
        flow = self._flow
        if isinstance(frame, BotStartedSpeakingFrame):
            flow.bot_speaking = True
        if isinstance(frame, BotStoppedSpeakingFrame):
            flow.bot_speaking = False
            flow.disclosure_pending = False
        if isinstance(frame, VADUserStartedSpeakingFrame):
            await self._interrupt()
        if isinstance(frame, VADUserStoppedSpeakingFrame):
            self._on_speech_stop()

    async def _interrupt(self) -> bool:
        """Cancel the reply in flight or being spoken; True when this call was the transition."""
        flow = self._flow
        if flow.disclosure_pending or not reply_at_risk(self._live, flow.bot_speaking):
            return False
        if self._live is not None:
            self._live.cancel.set()
        flow.bot_speaking = False
        flow.turn = TurnClock()
        await self.broadcast_frame(InterruptionFrame)
        log.info(
            "turn cancelled: tenant=%s call=%s",
            flow.tenant_id,
            flow.call_id,
            extra={"fields": {"tenant_id": flow.tenant_id, "call_id": flow.call_id}},
        )
        return True

    def _on_speech_stop(self) -> None:
        if self._flow.disclosure_pending:
            return
        self._flow.turn.speech_end = self._flow.clock()
        self._session.mark_caller_speech_end()

    async def _on_transcript(self, frame: TranscriptionFrame) -> None:
        flow = self._flow
        if flow.disclosure_pending or not frame.text.strip():
            return
        await self._interrupt()
        language = str(frame.language.value) if frame.language else None
        if language:
            flow.languages = (*flow.languages, language)
        flow.turn.final_transcript = flow.clock()
        await self._start_turn(frame.text, language)

    async def _start_turn(self, text: str, language: str | None) -> None:
        await self._stop_in_flight()
        live = LiveTurn(self._session.begin_turn(text, language), threading.Event())
        self._live = live
        live.task = self.create_task(self._run_turn(live))

    async def _stop_in_flight(self) -> None:
        """Stop a replaced turn the orderly way: mark it cancelled, then let it settle itself.

        Awaiting the task, instead of cancelling it, is what lets the turn abandon its own
        messages: a hard cancel would drop the tool exchanges the turn really made, and the next
        turn would then re-book a slot the caller already confirmed. ``cleanup`` is the only place
        that hard-cancels, because there the call itself is over.
        """
        live, self._live = self._live, None
        if live is None:
            return
        task = live.task
        if task is None:
            return
        live.cancel.set()
        await task

    async def _discard(self, live: LiveTurn) -> None:
        """Hard-cancel a turn: only at call end, where nothing is left to keep in the history."""
        live.cancel.set()
        if live.task is None:
            return
        try:
            await self.cancel_task(live.task)
        except asyncio.CancelledError:
            log.debug("turn task was already cancelled: call=%s", self._flow.call_id)

    async def _run_turn(self, live: LiveTurn) -> None:
        """Run the turn off the frame loop; no exception escapes this task."""
        try:
            result: TurnResult | None = await asyncio.to_thread(
                self._session.run_turn, live.turn, live.cancel.is_set
            )
        except Exception:  # a broken model must not end the call
            log.exception(
                "turn failed: tenant=%s call=%s", self._flow.tenant_id, self._flow.call_id
            )
            await self._settle(live, None)
            return
        await self._settle(live, result)

    async def _settle(self, live: LiveTurn, result: TurnResult | None) -> None:
        if was_cancelled(result, live.cancel):
            if result is not None:
                await asyncio.to_thread(self._session.abandon_turn, live.turn, result)
            self._release(live)
            return
        self._release(live)
        if result is None:
            await self._say(self._flow.generic_error)
            return
        await self._say(self._session.commit_turn(live.turn, result))

    def _release(self, live: LiveTurn) -> None:
        if self._live is live:
            self._live = None

    async def _say(self, utterance: Utterance) -> None:
        self._flow.turn.reply_text = self._flow.clock()
        self._flow.turn.awaiting_first_audio = True
        await self._speak(utterance, interruptible=True)

    async def _speak(self, utterance: Utterance, *, interruptible: bool) -> None:
        await self.push_frame(TTSUpdateSettingsFrame(delta=TTSSettings(voice=utterance.voice)))
        frame = TTSSpeakFrame(utterance.text)
        frame.interruptible = interruptible
        await self.push_frame(frame)
