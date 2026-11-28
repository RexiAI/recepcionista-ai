"""Missed-call follow-up: eligibility, idempotency, monthly quota, template send."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from datetime import datetime

from app.core.tenant_config import FOLLOWUP_TEMPLATE, TenantConfig
from app.core.tenants import TenantContainer
from app.domain.e164 import E164_PATTERN
from app.domain.message_catalog import messages_for
from app.domain.messaging import Button
from app.domain.whatsapp import SEE_SLOTS_ID, FollowUpOutcome, FollowUpReason
from app.repositories.whatsapp_store import WhatsappStore
from app.services.outbound import log_failed_send, month_key, notify_owner_text

log = logging.getLogger(__name__)


def _eligible(tenant: TenantContainer, reason: FollowUpReason) -> bool:
    if tenant.config.contact_mode == "whatsapp_followup":
        return True
    return reason is FollowUpReason.VOICE_MINUTES_EXHAUSTED


def _template_args(config: TenantConfig) -> tuple[dict[str, str], list[Button]]:
    """A link tenant's template takes the URL alone; otherwise the business name + button."""
    if config.booking_url is not None:
        return {"booking_url": config.booking_url}, []
    button = Button(SEE_SLOTS_ID, messages_for(config.locale).see_slots)
    return {"business": config.display_name}, [button]


class MissedCallFollowUpService:
    """Sends the "see slots" template to a caller whose call was not answered."""

    def __init__(self, store: WhatsappStore, clock: Callable[[], datetime]) -> None:
        self._store = store
        self._clock = clock

    def handle(
        self, tenant: TenantContainer, call_id: str, caller: str, reason: FollowUpReason
    ) -> FollowUpOutcome:
        tenant_id = tenant.config.tenant_id
        if not _eligible(tenant, reason):
            return FollowUpOutcome.NOT_ELIGIBLE
        if re.fullmatch(E164_PATTERN, caller) is None:
            log.info("no follow-up for call %s: caller number is not usable", call_id)
            return FollowUpOutcome.ANONYMOUS
        if self._store.followup_seen(tenant_id, call_id):
            return FollowUpOutcome.DUPLICATE
        month = month_key(self._clock(), tenant.config.timezone)
        if (
            self._store.count_sent(tenant_id, month)
            >= tenant.config.plan.whatsapp_followups_per_month
        ):
            self._quota_exhausted(tenant, call_id, month)
            return FollowUpOutcome.QUOTA_EXHAUSTED
        return self._send(tenant, call_id, caller, month)

    def _quota_exhausted(self, tenant: TenantContainer, call_id: str, month: str) -> None:
        tenant_id = tenant.config.tenant_id
        log.warning(
            "follow-up quota exhausted: tenant=%s call=%s month=%s", tenant_id, call_id, month
        )
        if self._store.claim_quota_notice(tenant_id, month):
            text = messages_for(tenant.config.locale).owner_quota_exhausted
            notify_owner_text(tenant.sms, tenant.config.owner_phone, text, "quota exhausted")

    def _send(
        self, tenant: TenantContainer, call_id: str, caller: str, month: str
    ) -> FollowUpOutcome:
        config = tenant.config
        template = config.whatsapp.templates.get(FOLLOWUP_TEMPLATE)
        if template is None:
            log.error("tenant %s has no %s template", config.tenant_id, FOLLOWUP_TEMPLATE)
            return FollowUpOutcome.SEND_FAILED
        params, buttons = _template_args(config)
        result = tenant.messaging.send_template(caller, template, params, buttons)
        sent = log_failed_send(result, f"follow-up for call {call_id}")
        self._store.record_followup(config.tenant_id, call_id, month, sent=sent)
        return FollowUpOutcome.SENT if sent else FollowUpOutcome.SEND_FAILED
