"""The voice-platform webhook: authenticated, normalized, logged, announced."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any, cast

from fastapi import APIRouter, Depends, Request

from app.api.deps import CallLogStoreDep, ContainerDep, VoiceUsageDep
from app.api.errors import ApiError
from app.api.security import require_webhook_signature
from app.domain.errors import error_code
from app.domain.result import Err
from app.schemas.calls import EndOfCallOut
from app.services.end_of_call import EndOfCallHandler

log = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks/voice", tags=["webhooks"])


async def _json_body(request: Request) -> Mapping[str, Any]:
    try:
        payload = await request.json()
    except ValueError:
        raise ApiError(400, "INVALID_PAYLOAD", "body is not valid JSON") from None
    if not isinstance(payload, dict):
        raise ApiError(400, "INVALID_PAYLOAD", "body must be a JSON object")
    return cast(dict[str, Any], payload)


@router.post("/{vendor}/end-of-call", dependencies=[Depends(require_webhook_signature)])
async def end_of_call(
    vendor: str,
    request: Request,
    container: ContainerDep,
    store: CallLogStoreDep,
    usage: VoiceUsageDep,
) -> EndOfCallOut:
    """Handle one vendor end-of-call report."""
    payload = await _json_body(request)
    adapter = container.voices.get(vendor)
    if adapter is None:
        raise ApiError(404, "UNKNOWN_VOICE_VENDOR", f"no adapter for vendor {vendor!r}")

    normalized = adapter.normalize_end_of_call(payload)
    if isinstance(normalized, Err):
        raise ApiError(
            400, "INVALID_PAYLOAD", f"{normalized.error.field}: {normalized.error.detail}"
        )

    called_number = normalized.value.called_number
    tenant = container.tenants.by_called_number(called_number)
    if tenant is None:
        log.warning("unknown tenant: called_number=%s vendor=%s", called_number, vendor)
        raise ApiError(404, "UNKNOWN_TENANT", "no tenant owns the called number")

    result = container.sessions.get(normalized.value.call_id)
    if result is None:
        raise ApiError(404, "CALL_SESSION_NOT_FOUND", "no call session for this call id")

    handler = EndOfCallHandler(logs=store, sms=tenant.sms, owner_phone=tenant.config.owner_phone)
    outcome = handler.handle(normalized.value, result)
    usage.record_call(tenant.config, normalized.value)
    return EndOfCallOut(
        call_id=normalized.value.call_id,
        sms_sent=outcome.sms_error is None,
        sms_error=error_code(outcome.sms_error),
    )
