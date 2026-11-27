"""Acceptance tests for spec 010 AC-006-01 .. AC-006-04 — languages and disclosure."""

from __future__ import annotations

from app.domain.disclosure import DISCLOSURE_EN, DISCLOSURE_ES
from app.services.voice_session import CallSession
from tests.support.selfhosted import sh_config
from tests.support.whatsapp import FakeCalendar

ES_VOICE = "es-ES-Neural2-A"
EN_VOICE = "en-US-Neural2-C"


def make_session(**overrides: object) -> CallSession:
    return CallSession("CA1", sh_config(**overrides), FakeCalendar(), llm=None, clock=lambda: 0.0)


def test_s010_ac_006_01_spanish_disclosure_first() -> None:
    opening = make_session().opening()

    assert opening.text == DISCLOSURE_ES
    assert opening.voice == ES_VOICE


def test_s010_ac_006_02_english_disclosure_first() -> None:
    session = make_session(locale="en-US", country="ES")

    assert session.opening().text == DISCLOSURE_EN
    assert session.opening().voice == EN_VOICE


def test_s010_ac_006_03_latam_spanish_maps_to_es() -> None:
    session = make_session(locale="en-US", country="ES")

    assert session.voice_for("es-MX") == ES_VOICE


def test_s010_ac_006_04_unsupported_language_falls_back_to_locale() -> None:
    session = make_session()

    assert session.voice_for("fr-FR") == ES_VOICE
