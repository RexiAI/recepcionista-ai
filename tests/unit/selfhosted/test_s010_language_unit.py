"""Unit tests for spec 010 Task 6 language mapping."""

from __future__ import annotations

import pytest

from app.domain.voice_language import conversation_language, turn_language


@pytest.mark.parametrize(
    ("locale", "expected"),
    [("es-ES", "es"), ("es-MX", "es"), ("es", "es"), ("en-US", "en"), ("fr-FR", "en")],
)
def test_s010_tenant_locale_language(locale: str, expected: str) -> None:
    assert conversation_language(locale) == expected


@pytest.mark.parametrize(
    ("detected", "expected"),
    [("es-MX", "es"), ("en-GB", "en"), ("ES-es", "es"), ("fr-FR", "es"), (None, "es"), ("", "es")],
)
def test_s010_turn_language_falls_back_to_tenant(detected: str | None, expected: str) -> None:
    assert turn_language(detected, "es") == expected
