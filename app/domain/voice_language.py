"""Which language a voice turn is spoken in: Spanish or English, the tenant locale as fallback."""

from __future__ import annotations

SPANISH = "es"
ENGLISH = "en"
SUPPORTED = frozenset({SPANISH, ENGLISH})


def _primary(tag: str) -> str:
    return tag.split("-")[0].strip().lower()


def conversation_language(locale: str) -> str:
    """``es`` for any Spanish locale (es-ES, es-MX, ...); English for everything else."""
    return SPANISH if _primary(locale) == SPANISH else ENGLISH


def turn_language(detected: str | None, tenant_language: str) -> str:
    """The language of the STT-detected tag; an unsupported or missing one keeps the tenant's."""
    language = _primary(detected or "")
    return language if language in SUPPORTED else tenant_language
