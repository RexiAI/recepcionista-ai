"""The webhook authentication dependency (fail closed)."""

from __future__ import annotations

from fastapi import Request

from app.api.deps import SettingsDep
from app.api.errors import ApiError
from app.core.security import SIGNATURE_HEADER, UNCONFIGURED_STATUS, authenticate_webhook


async def require_webhook_signature(request: Request, settings: SettingsDep) -> None:
    """Refuse the request unless it carries a valid HMAC of its exact body."""
    result = authenticate_webhook(
        await request.body(),
        request.headers.get(SIGNATURE_HEADER),
        settings.webhook_secret,
    )
    if result.ok:
        return

    if result.status_code == UNCONFIGURED_STATUS:
        raise ApiError(result.status_code, "WEBHOOK_SECRET_NOT_CONFIGURED", result.reason)
    raise ApiError(result.status_code, "INVALID_SIGNATURE", result.reason)
