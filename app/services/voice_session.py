"""One live AI voice call: disclosure, language/voice choice, history, latency, result."""

from __future__ import annotations

import copy
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from app.core.selfhosted_config import SelfHostedSettings
from app.core.tenant_config import TenantConfig
from app.domain.caller import CallerDetails
from app.domain.disclosure import disclosure_for
from app.domain.enums import CallOutcome, Language, Urgency
from app.domain.errors import TenantConfigError
from app.domain.message_catalog import messages_for
from app.domain.outcomes import CallResult
from app.domain.ports import CalendarGateway, CallSessionStore, LlmClient
from app.domain.voice_language import ENGLISH, conversation_language, turn_language
from app.services.booking_tools import BookingTools
from app.services.first_response import report_first_response
from app.services.voice_turns import MAX_TOOL_ROUNDS, Turn, TurnEngine, TurnResult, system_prompt

log = logging.getLogger(__name__)

MS_PER_SECOND = 1000

__all__ = [
    "MAX_TOOL_ROUNDS",
    "CallSession",
    "Turn",
    "TurnResult",
    "Utterance",
    "system_prompt",
]


@dataclass(frozen=True)
class Utterance:
    """Something the bot says, and the TTS voice to say it in."""

    text: str
    voice: str


def _selfhosted(config: TenantConfig) -> SelfHostedSettings:
    if config.voice is None or config.voice.selfhosted is None:
        raise TenantConfigError(f"tenant {config.tenant_id!r} has no voice.selfhosted block")
    return config.voice.selfhosted


class CallSession:
    """State of one call: what to say first, which voice, the booking, the first-response time."""

    def __init__(
        self,
        call_id: str,
        config: TenantConfig,
        calendar: CalendarGateway,
        llm: LlmClient | None,
        clock: Callable[[], float],
        caller_phone: str = "",
        now: Callable[[], datetime] = lambda: datetime.now(tz=UTC),
    ) -> None:
        self._call_id = call_id
        self._config = config
        self._settings = _selfhosted(config)
        self._language = conversation_language(config.locale)
        self._clock = clock
        self._caller_phone = caller_phone
        self._tools = BookingTools(calendar, config, now)
        self._turns = TurnEngine(llm, self._tools, messages_for(config.locale).generic_error)
        self._messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_prompt(config, now())}
        ]
        self._speech_ended_at: float | None = None
        self._first_response_ms: int | None = None

    def opening(self) -> Utterance:
        """The disclosure, in the tenant locale's language, before anything else."""
        return Utterance(disclosure_for(self._language), self._voice(self._language))

    def voice_for(self, detected_language: str | None) -> str:
        """The TTS voice for a reply to a turn STT tagged ``detected_language``."""
        return self._voice(turn_language(detected_language, self._language))

    def respond(self, caller_text: str, detected_language: str | None = None) -> Utterance:
        """Run the model (and its tool calls) on one caller turn."""
        turn = self.begin_turn(caller_text, detected_language)
        return self.commit_turn(turn, self.run_turn(turn, cancelled=lambda: False))

    def begin_turn(self, caller_text: str, detected_language: str | None = None) -> Turn:
        """Record the caller's message once and snapshot the history this turn runs against."""
        self._messages.append({"role": "user", "content": caller_text})
        return Turn(caller_text, detected_language, tuple(copy.deepcopy(self._messages)))

    def run_turn(self, turn: Turn, cancelled: Callable[[], bool]) -> TurnResult:
        """Run ``turn`` off the session's state; the session keeps whatever the caller decides."""
        return self._turns.run(turn, cancelled)

    def commit_turn(self, turn: Turn, result: TurnResult) -> Utterance:
        """Keep the turn's messages and its reply, and return the reply in the turn's language."""
        self._messages.extend(result.history)
        if result.reply_message is not None:
            self._messages.append(result.reply_message)
        return Utterance(result.text, self.voice_for(turn.language))

    def abandon_turn(self, turn: Turn, result: TurnResult) -> None:
        """Keep what really happened in the turn, but never the reply that was not said.

        A booking the caller was never told about is cancelled before the messages are kept,
        so the next prompt's tool result is the annotated one.
        """
        self._messages.extend(self._tools.cancel_unconfirmed(result.history))

    def mark_caller_speech_end(self) -> None:
        self._speech_ended_at = self._clock()

    def mark_first_audio(self) -> None:
        """Record caller-speech-end → first bot audio, for the first response of the call only."""
        if self._speech_ended_at is None or self._first_response_ms is not None:
            return
        elapsed = self._clock() - self._speech_ended_at
        self._first_response_ms = round(elapsed * MS_PER_SECOND)

    def finish(self, sessions: CallSessionStore) -> None:
        """Hand the call result to the end-of-call join and report the latency."""
        sessions.save(self._call_id, self._result())
        if self._first_response_ms is not None:
            report_first_response(
                self._config.tenant_id, self._call_id, self._first_response_ms, self._settings
            )

    def _voice(self, language: str) -> str:
        return self._settings.tts.voices[language]

    def _result(self) -> CallResult:
        booking = self._tools.booking
        if booking is not None:
            return CallResult(CallOutcome.BOOKED, booking.details, booking.event_id, booking.slot)
        return CallResult(CallOutcome.NOT_BOOKED, self._unbooked_details())

    def _unbooked_details(self) -> CallerDetails:
        config = self._config
        text = messages_for(config.locale)
        return CallerDetails(
            name=text.voice_unknown_caller,
            callback_phone=self._caller_phone or "unknown",
            service_address=config.display_name,
            problem_description=text.voice_unknown_caller,
            urgency=Urgency.QUOTE,
            preferred_language=Language.EN if self._language == ENGLISH else Language.ES,
        )
