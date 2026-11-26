"""Web-inbox rules: token and CSRF checks, owner reply, bot reset."""

from __future__ import annotations

import hashlib
import hmac
import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from enum import Enum

from app.core.tenants import TenantContainer, TenantRegistry
from app.domain.conversation import ConversationState, MessageDirection
from app.domain.result import Err
from app.repositories.conversation_store import ConversationStore

log = logging.getLogger(__name__)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def csrf_token(token_hash: str, phone: str) -> str:
    """A form token only someone holding the inbox link can compute for this conversation."""
    return hmac.new(token_hash.encode(), f"csrf:{phone}".encode(), hashlib.sha256).hexdigest()


def valid_csrf(token_hash: str, phone: str, provided: str | None) -> bool:
    return bool(provided) and hmac.compare_digest(csrf_token(token_hash, phone), provided or "")


def inbox_configured(registry: TenantRegistry) -> bool:
    return any(t.config.handoff.inbox_token_sha256 for t in registry.all())


def tenant_for_token(registry: TenantRegistry, token: str) -> TenantContainer | None:
    """The tenant whose stored hash matches ``token`` (each candidate compared in constant time)."""
    digest = token_digest(token)
    match: TenantContainer | None = None
    for tenant in registry.all():
        stored = tenant.config.handoff.inbox_token_sha256
        if stored and hmac.compare_digest(stored, digest):
            match = tenant
    return match


class ReplyResult(str, Enum):
    SENT = "sent"
    EMPTY = "empty"
    REJECTED = "rejected"


class InboxService:
    """What the owner can do to a handed-off conversation from the inbox."""

    def __init__(self, conversations: ConversationStore, clock: Callable[[], datetime]) -> None:
        self._conversations = conversations
        self._clock = clock

    def reply(self, tenant: TenantContainer, phone: str, text: str) -> ReplyResult:
        body = text.strip()
        if not body:
            return ReplyResult.EMPTY
        sent = tenant.messaging.send_text(phone, body)
        if isinstance(sent, Err):
            log.warning("inbox reply not sent: %s", sent.error.code.value)
            return ReplyResult.REJECTED
        now, tenant_id = self._clock(), tenant.config.tenant_id
        self._conversations.log_message(
            tenant_id, phone, MessageDirection.OWNER_REPLY, body, now, ""
        )
        self._conversations.record_activity(tenant_id, phone, now)
        return ReplyResult.SENT

    def reset(self, tenant: TenantContainer, phone: str) -> None:
        """Reactivate the bot; nothing is sent until the customer writes again."""
        current = self._conversations.get(tenant.config.tenant_id, phone)
        self._conversations.save(replace(current, state=ConversationState.IDLE, handed_off_at=None))
