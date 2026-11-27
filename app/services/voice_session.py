"""One live AI voice call: disclosure, language/voice choice, the tool loop, latency, result."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

from app.core.selfhosted_config import SelfHostedSettings
from app.core.tenant_config import TenantConfig
from app.domain.caller import CallerDetails
from app.domain.disclosure import disclosure_for
from app.domain.enums import CallOutcome, Language, Urgency
from app.domain.errors import TenantConfigError
from app.domain.llm import LlmReply
from app.domain.message_catalog import messages_for
from app.domain.outcomes import CallResult
from app.domain.ports import CalendarGateway, CallSessionStore, LlmClient
from app.domain.result import Err
from app.domain.voice_language import ENGLISH, conversation_language, turn_language
from app.services.booking_tools import BookingTools
from app.services.first_response import report_first_response

log = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 4
MS_PER_SECOND = 1000


@dataclass(frozen=True)
class Utterance:
    """Something the bot says, and the TTS voice to say it in."""

    text: str
    voice: str


def _system_prompt(config: TenantConfig, now: datetime) -> str:
    local = now.astimezone(ZoneInfo(config.timezone))
    return (
        f"You are the phone receptionist of {config.display_name}. Answer briefly, in the "
        "language the caller speaks (Spanish or English). Offer appointments with find_slots "
        f"(at most {config.slots.max_options} options) and book only an offered slot with "
        "book_slot, after asking the caller's name and phone number. "
        f"Today is {local.date().isoformat()} ({config.timezone})."
    )


def _selfhosted(config: TenantConfig) -> SelfHostedSettings:
    if config.voice is None or config.voice.selfhosted is None:
        raise TenantConfigError(f"tenant {config.tenant_id!r} has no voice.selfhosted block")
    return config.voice.selfhosted


def _assistant_message(reply: LlmReply) -> dict[str, Any]:
    message: dict[str, Any] = {"role": "assistant", "content": reply.text}
    if reply.tool_calls:
        message["tool_calls"] = [
            {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
            for c in reply.tool_calls
        ]
    return message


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
        now: Callable[[], datetime] = lambda: datetime.now(tz=timezone.utc),
    ) -> None:
        self._call_id = call_id
        self._config = config
        self._settings = _selfhosted(config)
        self._language = conversation_language(config.locale)
        self._llm = llm
        self._clock = clock
        self._caller_phone = caller_phone
        self._tools = BookingTools(calendar, config, now)
        self._messages: list[dict[str, Any]] = [
            {"role": "system", "content": _system_prompt(config, now())}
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
        self._messages.append({"role": "user", "content": caller_text})
        return Utterance(self._converse(), self.voice_for(detected_language))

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
        self._report_latency()

    def _voice(self, language: str) -> str:
        return self._settings.tts.voices[language]

    def _converse(self) -> str:
        fallback = messages_for(self._config.locale).generic_error
        for _ in range(MAX_TOOL_ROUNDS):
            if self._llm is None:
                return fallback
            result = self._llm.complete(self._messages)
            if isinstance(result, Err):
                log.warning("llm call failed: %s", result.error.kind.value)
                return fallback
            self._messages.append(_assistant_message(result.value))
            if not result.value.tool_calls:
                return result.value.text
            self._run_tools(result.value)
        return fallback

    def _run_tools(self, reply: LlmReply) -> None:
        for call in reply.tool_calls:
            outcome = self._tools.execute(call.name, call.arguments)
            content = outcome.payload if outcome.ok else {"error": outcome.error}
            self._messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": json.dumps(content, ensure_ascii=False),
                }
            )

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

    def _report_latency(self) -> None:
        if self._first_response_ms is not None:
            report_first_response(
                self._config.tenant_id, self._call_id, self._first_response_ms, self._settings
            )
