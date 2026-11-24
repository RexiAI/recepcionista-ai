"""Webhook authentication: a shared-secret HMAC over the exact request bytes.

Fail closed: with no configured secret nothing is accepted, and an unconfigured
secret is a 503 rather than an open door (docs/SECURITY.md §Internal and
Machine-Facing Endpoints Fail Closed).
"""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass

SIGNATURE_HEADER = "x-webhook-signature"

_PREFIX = "sha256="
# Fail closed: an unconfigured secret refuses rather than opening the endpoint.
UNCONFIGURED_STATUS = 503
REJECTED_STATUS = 401


@dataclass(frozen=True)
class WebhookAuthResult:
    """The verdict for one webhook request."""

    ok: bool
    status_code: int
    reason: str


def compute_signature(raw_body: bytes, secret: str) -> str:
    """Hex HMAC-SHA256 of ``raw_body`` under ``secret``."""
    return hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()


def authenticate_webhook(
    raw_body: bytes, signature: str | None, secret: str | None
) -> WebhookAuthResult:
    """Authenticate a webhook delivery against the configured shared secret."""
    if not secret:
        return WebhookAuthResult(False, UNCONFIGURED_STATUS, "webhook secret is not configured")
    if not signature:
        return WebhookAuthResult(False, REJECTED_STATUS, "missing signature")

    provided = signature[len(_PREFIX) :] if signature.startswith(_PREFIX) else signature
    expected = compute_signature(raw_body, secret)
    if not hmac.compare_digest(provided.strip().lower(), expected):
        return WebhookAuthResult(False, REJECTED_STATUS, "invalid signature")
    return WebhookAuthResult(True, 200, "accepted")
