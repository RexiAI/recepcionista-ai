"""Shared helpers for the WhatsApp services: failed sends are logged, never raised."""

from __future__ import annotations

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from app.domain.ports import MessagingResult, SmsGateway
from app.domain.result import Err

log = logging.getLogger(__name__)


def log_failed_send(result: MessagingResult, what: str) -> bool:
    """Log a failed customer message; True when it was delivered."""
    if isinstance(result, Err):
        log.warning("whatsapp %s not sent: %s", what, result.error.code.value)
        return False
    return True


def notify_owner_text(sms: SmsGateway, owner_phone: str, body: str, what: str) -> None:
    """SMS the owner; a delivery failure is logged and otherwise ignored."""
    sent = sms.send(owner_phone, body)
    if isinstance(sent, Err):
        log.warning("owner notification (%s) failed: %s", what, sent.error.kind.value)


def month_key(now: datetime, timezone: str) -> str:
    """The calendar month of ``now`` in the tenant's timezone, e.g. ``2026-11``."""
    local = now.astimezone(ZoneInfo(timezone))
    return f"{local.year}-{local.month:02d}"
