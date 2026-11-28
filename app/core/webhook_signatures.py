"""Signature checks for the third-party webhooks (Twilio, Meta); constant-time, fail closed."""

from __future__ import annotations

import base64
import hashlib
import hmac
from collections.abc import Mapping

SIGNATURE_PREFIX = "sha256="


def twilio_signature(url: str, params: Mapping[str, str], auth_token: str) -> str:
    """Twilio's ``X-Twilio-Signature``: base64 HMAC-SHA1 over the URL plus sorted form params."""
    payload = url + "".join(f"{key}{params[key]}" for key in sorted(params))
    digest = hmac.new(auth_token.encode(), payload.encode(), "sha1").digest()
    return base64.b64encode(digest).decode()


def valid_twilio_signature(
    url: str, params: Mapping[str, str], auth_token: str, provided: str | None
) -> bool:
    if not provided:
        return False
    return hmac.compare_digest(twilio_signature(url, params, auth_token), provided)


def valid_meta_signature(raw_body: bytes, app_secret: str, provided: str | None) -> bool:
    """Meta's ``X-Hub-Signature-256``: ``sha256=`` + hex HMAC of the raw body."""
    if not provided or not provided.startswith(SIGNATURE_PREFIX):
        return False
    expected = hmac.new(app_secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(provided[len(SIGNATURE_PREFIX) :].lower(), expected)
