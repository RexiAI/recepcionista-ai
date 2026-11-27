"""The fixed call-opening disclosure the backend owns.

The conversational script itself lives in the voice vendor's console; the
disclosure text is the one script fragment this repository owns
(10-tasks.md task 2, human-gate resolution 2).
"""

from __future__ import annotations

DISCLOSURE_EN = (
    "You are speaking with an AI assistant. This call is recorded for quality and accuracy."
)

# All-party-consent wording, Spanish half of the disclosure.
DISCLOSURE_ES = (
    "Está hablando con un asistente de IA. Esta llamada se está grabando para calidad y precisión."
)


def call_disclosure() -> str:
    """The bilingual disclosure spoken at the start of every call."""
    return f"{DISCLOSURE_EN} {DISCLOSURE_ES}"


def disclosure_for(language: str) -> str:
    """The disclosure in one language (``es`` or anything else for English)."""
    return DISCLOSURE_ES if language == "es" else DISCLOSURE_EN
