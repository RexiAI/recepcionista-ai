"""The owner's handoff channel for a tenant, after the coexistence onboarding result."""

from __future__ import annotations

from datetime import datetime

from app.core.tenants import TenantContainer
from app.domain.handoff import OnboardingResult, Transport, effective_transport
from app.repositories.conversation_store import ConversationStore


class HandoffTransportService:
    """Records the onboarding outcome and answers what the effective transport is."""

    def __init__(self, store: ConversationStore) -> None:
        self._store = store

    def record_onboarding(
        self, tenant: TenantContainer, result: OnboardingResult, at: datetime
    ) -> Transport:
        self._store.record_onboarding(tenant.config.tenant_id, result, at)
        return self.effective(tenant)

    def effective(self, tenant: TenantContainer) -> Transport:
        record = self._store.get_onboarding(tenant.config.tenant_id)
        return effective_transport(
            tenant.config.handoff.transport, record.result if record else None
        )
