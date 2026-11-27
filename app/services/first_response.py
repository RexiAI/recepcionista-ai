"""First-response latency (caller speech end → first bot audio): logged, warned over budget."""

from __future__ import annotations

import logging

from app.core.selfhosted_config import SelfHostedSettings
from app.core.tenants import TenantRegistry

log = logging.getLogger(__name__)


def report_first_response(
    tenant_id: str, call_id: str, first_response_ms: int, settings: SelfHostedSettings
) -> None:
    """Log the latency as a structured field; WARNING when above the tenant's budget."""
    fields = {"first_response_ms": first_response_ms, "tenant_id": tenant_id, "call_id": call_id}
    log.info(
        "call first response: tenant=%s call=%s first_response_ms=%d",
        tenant_id,
        call_id,
        first_response_ms,
        extra={"fields": fields},
    )
    budget = settings.first_response_budget_ms
    if first_response_ms > budget:
        log.warning(
            "first response over budget: tenant=%s call=%s first_response_ms=%d budget_ms=%d",
            tenant_id,
            call_id,
            first_response_ms,
            budget,
            extra={"fields": {**fields, "budget_ms": budget}},
        )


class FirstResponseRecorder:
    """Entry point the media pipeline (spec 011) calls once per call."""

    def __init__(self, tenants: TenantRegistry) -> None:
        self._tenants = tenants

    def record_first_response(self, tenant_id: str, call_id: str, ms: int) -> None:
        tenant = self._tenants.by_tenant_id(tenant_id)
        voice = tenant.config.voice if tenant else None
        if voice is None or voice.selfhosted is None:
            log.warning("first response not recorded: no selfhosted tenant %s", tenant_id)
            return
        report_first_response(tenant_id, call_id, ms, voice.selfhosted)
