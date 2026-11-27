"""End of a self-hosted AI call: the same path the vendor webhook runs, in-process, exactly once."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from app.adapters.voice.selfhosted.platform import SelfHostedVoicePlatform
from app.core.tenants import TenantContainer
from app.domain.ports import CallLogStore, CallSessionStore
from app.domain.result import Err
from app.domain.voice_language import SUPPORTED, conversation_language
from app.services.end_of_call import EndOfCallHandler
from app.services.voice_session import CallSession
from app.services.voice_usage import VoiceUsageService

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class EndOfCallPorts:
    """What the end-of-call path writes to."""

    sessions: CallSessionStore
    logs: CallLogStore
    usage: VoiceUsageService
    clock: Callable[[], float]
    now: Callable[[], datetime]


class CallEnd:
    """Runs the end-of-call path once per call, however many times the call is reported over."""

    def __init__(
        self,
        tenant: TenantContainer,
        session: CallSession,
        call_id: str,
        started_at: float,
        ports: EndOfCallPorts,
    ) -> None:
        self._tenant = tenant
        self._session = session
        self._call_id = call_id
        self._started_at = started_at
        self._ports = ports
        self._done = False

    def run(self, spoken_languages: tuple[str, ...]) -> bool:
        """Finish the call. False when it had already been finished."""
        if self._done:
            return False
        self._done = True
        duration = int(self._ports.clock() - self._started_at)
        self._session.finish(self._ports.sessions)
        self._record(duration, spoken_languages)
        return True

    def _record(self, duration: int, spoken_languages: tuple[str, ...]) -> None:
        result = self._ports.sessions.get(self._call_id)
        if result is None or self._tenant.config.voice is None:
            log.error("end of call without a result: call=%s", self._call_id)
            return
        payload = self._payload(result.status.value, duration, spoken_languages)
        event = SelfHostedVoicePlatform().normalize_end_of_call(payload)
        if isinstance(event, Err):
            log.error(
                "end of call not recorded: call=%s field=%s", self._call_id, event.error.field
            )
            return
        config = self._tenant.config
        EndOfCallHandler(self._ports.logs, self._tenant.sms, config.owner_phone).handle(
            event.value, result
        )
        self._ports.usage.record_call(config, event.value)

    def _payload(self, outcome: str, duration: int, spoken: tuple[str, ...]) -> dict[str, object]:
        config = self._tenant.config
        number = config.voice.phone_number if config.voice else ""
        return {
            "call_id": self._call_id,
            "called_number": number,
            "duration_seconds": duration,
            "detected_languages": _languages(spoken, config.locale),
            "outcome": outcome,
            "ended_at": self._ports.now().isoformat(),
        }


def _languages(spoken: tuple[str, ...], locale: str) -> list[str]:
    known = [tag for tag in spoken if tag.split("-")[0].lower() in SUPPORTED]
    return known or [conversation_language(locale)]
