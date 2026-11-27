"""Monthly AI-voice minutes: counted at end of call, checked at call start."""

from __future__ import annotations

from datetime import datetime, timedelta

from app.core.tenant_config import TenantConfig
from app.domain.events import EndOfCallEvent
from app.domain.ports import VoiceUsageStore
from app.services.outbound import month_key

SECONDS_PER_MINUTE = 60


class VoiceUsageService:
    """Usage in exact seconds, bucketed by the calendar month of call start in tenant time."""

    def __init__(self, store: VoiceUsageStore) -> None:
        self._store = store

    def record_call(self, config: TenantConfig, event: EndOfCallEvent) -> bool:
        """Count the call once; False when this ``call_id`` was already counted."""
        started = event.ended_at - timedelta(seconds=event.duration_seconds)
        month = month_key(started, config.timezone)
        return self._store.record_call(
            config.tenant_id, month, event.call_id, event.duration_seconds
        )

    def used_seconds(self, config: TenantConfig, now: datetime) -> int:
        return self._store.used_seconds(config.tenant_id, month_key(now, config.timezone))

    def remaining_seconds(self, config: TenantConfig, now: datetime) -> int:
        quota = config.plan.voice_minutes_per_month * SECONDS_PER_MINUTE
        return max(0, quota - self.used_seconds(config, now))
