"""Meta WhatsApp Cloud webhook: subscription check, signed deliveries, reply routing."""

from __future__ import annotations

import json
import logging
import os
from hmac import compare_digest
from typing import Any

from fastapi import APIRouter, Query, Request
from fastapi.responses import PlainTextResponse, Response

from app.adapters.messaging.meta_inbound import phone_number_ids, replies
from app.api.deps import ContainerDep, SettingsDep, WhatsappStoreDep
from app.api.errors import ApiError
from app.core.tenants import TenantContainer
from app.core.webhook_signatures import valid_meta_signature
from app.services.whatsapp_inbound import InboundReplyRouter

log = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/webhooks/meta", tags=["webhooks"])


@router.get("")
def verify(
    settings: SettingsDep,
    mode: str = Query("", alias="hub.mode"),
    token: str = Query("", alias="hub.verify_token"),
    challenge: str = Query("", alias="hub.challenge"),
) -> Response:
    """Meta's subscription handshake."""
    expected = settings.meta_verify_token
    if not expected:
        raise ApiError(503, "META_NOT_CONFIGURED", "meta verify token is not configured")
    if mode != "subscribe" or not compare_digest(token, expected):
        raise ApiError(403, "INVALID_VERIFY_TOKEN", "verification failed")
    return PlainTextResponse(challenge)


def _app_secret(tenant: TenantContainer) -> str:
    secret = os.environ.get(tenant.config.whatsapp.app_secret_env or "")
    if not secret:
        raise ApiError(503, "META_NOT_CONFIGURED", "tenant app secret is not configured")
    return secret


def _payload(raw: bytes) -> dict[str, Any]:
    try:
        payload = json.loads(raw)
    except ValueError:
        raise ApiError(400, "INVALID_PAYLOAD", "body is not valid JSON") from None
    if not isinstance(payload, dict):
        raise ApiError(400, "INVALID_PAYLOAD", "body must be a JSON object")
    return payload


@router.post("")
async def receive(request: Request, container: ContainerDep, store: WhatsappStoreDep) -> Response:
    """Verify the tenant's signature, then route each interactive reply."""
    raw = await request.body()
    payload = _payload(raw)
    for ident in phone_number_ids(payload):
        tenant = container.tenants.by_whatsapp_phone_number_id(ident)
        if tenant is None:
            log.warning("unknown whatsapp phone_number_id: %s", ident)
            continue
        signature = request.headers.get("x-hub-signature-256")
        if not valid_meta_signature(raw, _app_secret(tenant), signature):
            raise ApiError(403, "INVALID_SIGNATURE", "invalid signature")
        router_ = InboundReplyRouter(store, container.clock)
        for reply in replies(payload, ident):
            router_.handle(tenant, reply)
    return Response(status_code=200)
