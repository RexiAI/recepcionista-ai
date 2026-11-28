"""Acceptance tests for spec 014 AC-014-11 .. AC-014-12 — the localized booking-link message."""

from __future__ import annotations

from app.domain.message_catalog import messages_for

BOOKING_URL = "https://example.com/book/acme"


def formatted(locale: str) -> str:
    return messages_for(locale).booking_link.format(booking_url=BOOKING_URL)


def test_ac_014_11_spanish_message_contains_the_link() -> None:
    text = formatted("es-ES")

    assert text == "Reserva tu cita aquí: https://example.com/book/acme"
    assert BOOKING_URL in text
    assert "{" not in text and "}" not in text


def test_ac_014_12_english_message_contains_the_link() -> None:
    text = formatted("en-US")

    assert text == "Book your appointment here: https://example.com/book/acme"
    assert BOOKING_URL in text
    assert "{" not in text and "}" not in text
    assert text != formatted("es-ES")
