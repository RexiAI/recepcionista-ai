"""Twilio inbound-call and dial-status webhooks: missed-call follow-up and self-hosted AI voice."""

from __future__ import annotations

import logging
import os
from html import escape
from urllib.parse import parse_qsl

from fastapi import APIRouter, Request, Response

from app.api.deps import ContainerDep, SettingsDep, VoiceUsageDep, WhatsappStoreDep
from app.api.errors import ApiError
from app.core.config import Settings
from app.core.container import Container
from app.core.tenants import TenantContainer
from app.core.webhook_signatures import valid_twilio_signature
from app.domain.whatsapp import FollowUpReason
from app.services.followup import MissedCallFollowUpService
from app.services.selfhosted_inbound import SelfHostedInboundRouter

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


async def _form(request: Request) -> dict[str, str]:
    raw = (await request.body()).decode("utf-8", errors="replace")
    return dict(parse_qsl(raw, keep_blank_values=True))


def _check_signature(
    request: Request, params: dict[str, str], settings: Settings, path: str, token: str | None
) -> None:
    """403 unless ``X-Twilio-Signature`` matches; 503 when the token or base URL is unconfigured."""
    if not token or not settings.public_base_url:
        raise ApiError(503, "TELEPHONY_NOT_CONFIGURED", "telephony webhook is not configured")
    url = settings.public_base_url.rstrip("/") + path
    if not valid_twilio_signature(url, params, token, request.headers.get(SIGNATURE_HEADER)):
        raise ApiError(403, "INVALID_SIGNATURE", "invalid signature")


async def _verified_form(request: Request, settings: SettingsDep, path: str) -> dict[str, str]:
    """The form params, only after the platform-wide signature checks out."""
    params = await _form(request)
    _check_signature(request, params, settings, path, settings.telephony_auth_token)
    return params


def _selfhosted_tenant(container: Container, params: dict[str, str]) -> TenantContainer | None:
    """The tenant whose self-hosted AI voice number was called, if any."""
    tenant = container.tenants.by_called_number(params.get("To", ""))
    voice = tenant.config.voice if tenant else None
    return tenant if voice is not None and voice.selfhosted is not None else None


def _tenant_token(tenant: TenantContainer) -> str | None:
    """The tenant's own Twilio auth token, read from the env var its YAML names."""
    voice = tenant.config.voice
    if voice is None or voice.selfhosted is None:
        return None
    return os.environ.get(voice.selfhosted.telephony.auth_token_env)


def _stream_twiml(url: str, tenant: TenantContainer) -> Response:
    tenant_id = escape(tenant.config.tenant_id, quote=True)
    parameter = f'<Parameter name="tenant_id" value="{tenant_id}"/>'
    stream = f'<Stream url="{escape(url, quote=True)}">{parameter}</Stream>'
    return _twiml(f"<Connect>{stream}</Connect>")


def _tenant(container: ContainerDep, params: dict[str, str]) -> TenantContainer:
    tenant = container.tenants.by_telephony_number(params.get("To", ""))
    if tenant is None:
        log.warning("unknown tenant: telephony number=%s", params.get("To", ""))
        raise ApiError(404, "UNKNOWN_TENANT", "no tenant owns the called number")
    return tenant


@router.post("/voice")
async def voice(
    request: Request,
    settings: SettingsDep,
    container: ContainerDep,
    usage: VoiceUsageDep,
    store: WhatsappStoreDep,
) -> Response:
    """Self-hosted AI number: connect the AI or fall back. Any other number: ring the owner."""
    params = await _form(request)
    ai_tenant = _selfhosted_tenant(container, params)
    token = _tenant_token(ai_tenant) if ai_tenant else settings.telephony_auth_token
    _check_signature(request, params, settings, VOICE_PATH, token)
    if ai_tenant is not None:
        return _ai_call(ai_tenant, params, settings, container, usage, store)
    tenant = _tenant(container, params)
    action = escape(str(settings.public_base_url).rstrip("/") + STATUS_PATH)
    number = escape(tenant.config.owner_phone)
    return _twiml(f'<Dial action="{action}">{number}</Dial>')


def _ai_call(
    tenant: TenantContainer,
    params: dict[str, str],
    settings: Settings,
    container: Container,
    usage: VoiceUsageDep,
    store: WhatsappStoreDep,
) -> Response:
    router_ = SelfHostedInboundRouter(
        usage, MissedCallFollowUpService(store, container.clock), container.clock
    )
    if not router_.should_connect(tenant, params.get("CallSid", ""), params.get("From", "")):
        return _twiml("<Reject/>")
    if not settings.voice_media_stream_url:
        raise ApiError(503, "MEDIA_STREAM_NOT_CONFIGURED", "voice media stream is not configured")
    return _stream_twiml(settings.voice_media_stream_url, tenant)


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
