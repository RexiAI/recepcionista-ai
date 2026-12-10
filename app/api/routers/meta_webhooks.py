"""Meta WhatsApp Cloud webhook: subscription check, signed deliveries, reply routing."""

from __future__ import annotations

import json
import logging
from hmac import compare_digest
from typing import Any

from fastapi import APIRouter, Query, Request
from fastapi.responses import PlainTextResponse, Response

from app.adapters.messaging.meta_inbound import inbound_events, phone_number_ids
from app.api.deps import (
    ContainerDep,
    ConversationStoreDep,
    SettingsDep,
    TenantUserStoreDep,
    WhatsappStoreDep,
)
from app.api.errors import ApiError
from app.core.config import Settings
from app.core.logging import safe_log_value
from app.core.webhook_signatures import valid_meta_signature
from app.services.whatsapp_conversation import InboundConversationService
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
    expected = settings.messaging_verify_token
    if not expected:
        raise ApiError(503, "MESSAGING_NOT_CONFIGURED", "messaging verify token is not configured")
    if mode != "subscribe" or not compare_digest(token, expected):
        raise ApiError(403, "INVALID_VERIFY_TOKEN", "verification failed")
    return PlainTextResponse(challenge)


def _require_signature(raw: bytes, request: Request, settings: Settings) -> None:
    """Fail closed: 503 without the platform secret, 401 unless the raw body is signed with it."""
    secret = settings.messaging_app_secret
    if not secret:
        raise ApiError(503, "MESSAGING_NOT_CONFIGURED", "messaging app secret is not configured")
    if not valid_meta_signature(raw, secret, request.headers.get("x-hub-signature-256")):
        raise ApiError(401, "INVALID_SIGNATURE", "invalid signature")


def _payload(raw: bytes) -> dict[str, Any]:
    try:
        payload = json.loads(raw)
    except ValueError:
        raise ApiError(400, "INVALID_PAYLOAD", "body is not valid JSON") from None
    if not isinstance(payload, dict):
        raise ApiError(400, "INVALID_PAYLOAD", "body must be a JSON object")
    return payload


@router.post("")
async def receive(
    request: Request,
    settings: SettingsDep,
    container: ContainerDep,
    store: WhatsappStoreDep,
    conversations: ConversationStoreDep,
    users: TenantUserStoreDep,
) -> Response:
    """Verify the signature over the raw body, then dispatch each message to its tenant."""
    raw = await request.body()
    _require_signature(raw, request, settings)
    payload = _payload(raw)
    flow = InboundReplyRouter(store, container.clock)
    service = InboundConversationService(
        store, conversations, container.clock, flow, users, container.user_calendars
    )
    for ident in phone_number_ids(payload):
        tenant = container.tenants.by_whatsapp_phone_number_id(ident)
        if tenant is None:
            log.warning("unknown whatsapp phone_number_id: %s", safe_log_value(ident))
            continue
        for event in inbound_events(payload, ident):
            service.handle(tenant, event)
    return Response(status_code=200)
