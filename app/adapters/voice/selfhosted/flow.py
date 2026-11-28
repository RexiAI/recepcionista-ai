"""Per-call context shared by the call's processors, and the questions asked of a turn in flight.

The processors all run on one event loop, so this state needs no locking: it is written by the
frame loop and read by the turn task's settlement, never from two threads at once.
"""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable
from dataclasses import dataclass

from app.domain.message_catalog import messages_for
from app.services.voice_session import Utterance
from app.services.voice_turns import Turn, TurnResult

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
    """Per-call context shared by the call's processors (all of them run on one event loop)."""

    tenant_id: str
    call_id: str
    clock: Callable[[], float]
    turn: TurnClock
    generic_error: Utterance
    disclosure_pending: bool = True
    bot_speaking: bool = False
    languages: tuple[str, ...] = ()


@dataclass
class LiveTurn:
    """The one turn in flight: what it is, how it is cancelled, and the task running it."""

    turn: Turn
    cancel: threading.Event
    task: asyncio.Task[None] | None = None


def reply_at_risk(live: LiveTurn | None, bot_speaking: bool) -> bool:
    """True when caller speech must cancel something: a turn still generating, or audio playing.

    A turn whose cancellation flag is already set and whose audio has stopped is not at risk
    again, so one speech episode sends one ``clear``.
    """
    if live is not None and not live.cancel.is_set():
        return True
    return bot_speaking


def was_cancelled(result: TurnResult | None, cancel: threading.Event) -> bool:
    """A turn is abandoned when it was interrupted, or when its run stopped between rounds."""
    if cancel.is_set():
        return True
    return result is not None and result.cancelled


def generic_error_for(locale: str, voice: str) -> Utterance:
    """The line to say when the model produced nothing usable, in the tenant's language."""
    return Utterance(messages_for(locale).generic_error, voice)
