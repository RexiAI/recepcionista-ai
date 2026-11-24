"""Unit tests for webhook signature verification (no HTTP)."""

from __future__ import annotations

import hashlib
import hmac

import pytest

from app.core.security import authenticate_webhook, compute_signature

SECRET = "shared-secret"
BODY = b'{"event":"call_ended"}'


def test_matching_hex_signature_passes() -> None:
    result = authenticate_webhook(BODY, compute_signature(BODY, SECRET), SECRET)

    assert result.ok is True
    assert result.status_code == 200


def test_sha256_prefixed_signature_passes() -> None:
    signature = f"sha256={compute_signature(BODY, SECRET)}"

    assert authenticate_webhook(BODY, signature, SECRET).ok is True


def test_tampered_body_fails() -> None:
    signature = compute_signature(BODY, SECRET)

    result = authenticate_webhook(b'{"event":"tampered"}', signature, SECRET)

    assert result.ok is False
    assert result.status_code == 401


def test_missing_signature_fails_closed() -> None:
    result = authenticate_webhook(BODY, None, SECRET)

    assert result.ok is False
    assert result.status_code == 401


@pytest.mark.parametrize("secret", [None, ""])
def test_unconfigured_secret_returns_503(secret: str | None) -> None:
    result = authenticate_webhook(BODY, compute_signature(BODY, "x"), secret)

    assert result.ok is False
    assert result.status_code == 503


def test_short_signature_does_not_raise() -> None:
    result = authenticate_webhook(BODY, "abc", SECRET)

    assert result.ok is False
    assert result.status_code == 401


def test_empty_signature_header_fails() -> None:
    result = authenticate_webhook(BODY, "", SECRET)

    assert result.ok is False
    assert result.status_code == 401


def test_signature_is_compared_against_the_raw_bytes() -> None:
    expected = hmac.new(SECRET.encode(), BODY, hashlib.sha256).hexdigest()

    assert compute_signature(BODY, SECRET) == expected
