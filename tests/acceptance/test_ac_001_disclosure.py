"""Acceptance tests for AC-001-04, AC-001-05 — bilingual call disclosure."""

from __future__ import annotations

import re

from app.domain.disclosure import call_disclosure


def test_ac_001_04_disclosure_is_bilingual() -> None:
    """AC-001-04: disclosure is bilingual."""
    text = call_disclosure()
    lowered = text.lower()

    assert "speaking with an ai assistant" in lowered
    assert "asistente de ia" in lowered or "asistente de inteligencia artificial" in lowered
    assert len(re.findall(r"[.!?]", text)) >= 2


def test_ac_001_05_disclosure_states_ai_and_recording_consent() -> None:
    """AC-001-05: disclosure states ai and recording consent."""
    lowered = call_disclosure().lower()

    assert "ai assistant" in lowered
    assert "asistente" in lowered
    assert "recorded" in lowered
    assert "grabad" in lowered or "grabando" in lowered
