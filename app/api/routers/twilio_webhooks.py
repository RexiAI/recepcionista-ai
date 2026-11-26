"""Twilio inbound-call and dial-status webhooks for missed-call follow-up."""

from __future__ import annotations

import logging
from html import escape
from urllib.parse import parse_qsl

from fastapi import APIRouter, Request, Response

from app.api.deps import ContainerDep, SettingsDep, WhatsappStoreDep
from app.api.errors import ApiError
from app.core.tenants import TenantContainer
from app.core.webhook_signatures import valid_twilio_signature
from app.domain.whatsapp import FollowUpReason
from app.services.followup import MissedCallFollowUpService

log = logging.getLogger(__name__)

PREFIX = "/v1/webhooks/twilio"
VOICE_PATH = f"{PREFIX}/voice"
STATUS_PATH = f"{PREFIX}/dial-status"
MISSED_STATUSES = frozenset({"no-answer", "busy", "failed"})
SIGNATURE_HEADER = "x-twilio-signature"

router = APIRouter(prefix=PREFIX, tags=["webhooks"])


def _twiml(body: str) -> Response:
    return Response(
        f'<?xml version="1.0" encoding="UTF-8"?><Response>{body}</Response>',
        media_type="application/xml",
    )


async def _verified_form(request: Request, settings: SettingsDep, path: str) -> dict[str, str]:
    """The form params, only after the signature checks out (503 when unconfigured)."""
    if not settings.twilio_auth_token or not settings.public_base_url:
        raise ApiError(503, "TWILIO_NOT_CONFIGURED", "twilio webhook is not configured")
    raw = (await request.body()).decode("utf-8", errors="replace")
    params = dict(parse_qsl(raw, keep_blank_values=True))
    url = settings.public_base_url.rstrip("/") + path
    provided = request.headers.get(SIGNATURE_HEADER)
    if not valid_twilio_signature(url, params, settings.twilio_auth_token, provided):
        raise ApiError(403, "INVALID_SIGNATURE", "invalid signature")
    return params


def _tenant(container: ContainerDep, params: dict[str, str]) -> TenantContainer:
    tenant = container.tenants.by_telephony_number(params.get("To", ""))
    if tenant is None:
        log.warning("unknown tenant: telephony number=%s", params.get("To", ""))
        raise ApiError(404, "UNKNOWN_TENANT", "no tenant owns the called number")
    return tenant


@router.post("/voice")
async def voice(request: Request, settings: SettingsDep, container: ContainerDep) -> Response:
    """Ring the owner; Twilio reports the outcome to the dial-status webhook."""
    params = await _verified_form(request, settings, VOICE_PATH)
    tenant = _tenant(container, params)
    action = escape(str(settings.public_base_url).rstrip("/") + STATUS_PATH)
    number = escape(tenant.config.owner_phone)
    return _twiml(f'<Dial action="{action}">{number}</Dial>')


@router.post("/dial-status")
async def dial_status(
    request: Request, settings: SettingsDep, container: ContainerDep, store: WhatsappStoreDep
) -> Response:
    """A dial that nobody answered triggers the WhatsApp follow-up."""
    params = await _verified_form(request, settings, STATUS_PATH)
    tenant = _tenant(container, params)
    if params.get("DialCallStatus") in MISSED_STATUSES:
        MissedCallFollowUpService(store, container.clock).handle(
            tenant, params.get("CallSid", ""), params.get("From", ""), FollowUpReason.MISSED_CALL
        )
    return _twiml("<Hangup/>")
