"""Retention of the inbox message log (personal data): purge old entries, daily."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta

from app.repositories.conversation_store import ConversationStore

log = logging.getLogger(__name__)

PURGE_INTERVAL_SECONDS = 24 * 3600


class RetentionService:
    """Deletes message-log entries older than the retention window."""

    def __init__(
        self, store: ConversationStore, retention_days: int, clock: Callable[[], datetime]
    ) -> None:
        self._store = store
        self._retention = timedelta(days=retention_days)
        self._clock = clock

    def purge(self) -> int:
        removed = self._store.purge_before(self._clock() - self._retention)
        if removed:
            log.info("message log purged: %d entries removed", removed)
        return removed


async def purge_loop(
    purge: Callable[[], object],
    interval_seconds: float,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> None:
    """Run ``purge`` every ``interval_seconds`` until cancelled; a failure is logged, not fatal."""
    while True:
        await sleep(interval_seconds)
        try:
            purge()
        except Exception:  # noqa: BLE001 - one failed purge must not stop the schedule
            log.exception("message log purge failed")
