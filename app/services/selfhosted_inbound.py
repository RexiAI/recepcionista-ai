"""Inbound self-hosted call: connect the AI while minutes remain, else WhatsApp follow-up."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from app.core.tenants import TenantContainer
from app.domain.whatsapp import FollowUpReason
from app.services.followup import MissedCallFollowUpService
from app.services.voice_usage import VoiceUsageService


class SelfHostedInboundRouter:
    """Decides, once at call start, whether the AI takes the call (never re-checked mid-call)."""

    def __init__(
        self,
        usage: VoiceUsageService,
        followups: MissedCallFollowUpService,
        clock: Callable[[], datetime],
    ) -> None:
        self._usage = usage
        self._followups = followups
        self._clock = clock

    def should_connect(self, tenant: TenantContainer, call_sid: str, caller: str) -> bool:
        """True to connect the AI; else the missed-call follow-up fires (once per call)."""
        if self._usage.remaining_seconds(tenant.config, self._clock()) > 0:
            return True
        self._followups.handle(tenant, call_sid, caller, FollowUpReason.VOICE_MINUTES_EXHAUSTED)
        return False
