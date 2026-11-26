"""Unit tests for the spec 006 building blocks the acceptance scenarios do not reach."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.adapters.messaging.meta_inbound import phone_number_ids, replies
from app.core.webhook_signatures import (
    twilio_signature,
    valid_meta_signature,
    valid_twilio_signature,
)
from app.domain.message_catalog import ENGLISH, SPANISH, messages_for, template_language
from app.domain.money import format_minor_units
from app.services.outbound import month_key
from tests.support.whatsapp import (
    APP_SECRET,
    meta_payload,
    meta_signature,
    wa_rig,
)


@pytest.mark.parametrize(
    ("amount", "currency", "expected"),
    [
        (2550, "EUR", "25.50 EUR"),
        (5, "EUR", "0.05 EUR"),
        (0, "EUR", "0.00 EUR"),
        (3000, "JPY", "3000 JPY"),
        (12345, "KWD", "12.345 KWD"),
    ],
)
def test_money_uses_full_currency_precision(amount: int, currency: str, expected: str) -> None:
    assert format_minor_units(amount, currency) == expected


@pytest.mark.parametrize(
    ("locale", "catalogue"),
    [("es", SPANISH), ("es-MX", SPANISH), ("en-US", ENGLISH), ("pt-BR", ENGLISH)],
)
def test_locale_picks_catalogue(locale: str, catalogue: object) -> None:
    assert messages_for(locale) is catalogue


def test_template_language_uses_underscore() -> None:
    assert template_language("es-ES") == "es_ES"


def test_month_key_is_in_tenant_timezone() -> None:
    now = datetime(2026, 10, 31, 23, 30, tzinfo=timezone.utc)

    assert month_key(now, "Europe/Madrid") == "2026-11"
    assert month_key(now, "UTC") == "2026-10"


def test_twilio_signature_roundtrip_and_tamper() -> None:
    params = {"To": "+34910000001", "From": "+34600000001"}
    sig = twilio_signature("https://x.test/a", params, "tok")

    assert valid_twilio_signature("https://x.test/a", params, "tok", sig)
    assert not valid_twilio_signature("https://x.test/b", params, "tok", sig)
    assert not valid_twilio_signature("https://x.test/a", params, "tok", None)


def test_meta_signature_requires_prefix_and_match() -> None:
    body = b'{"a":1}'
    good = meta_signature(body, APP_SECRET)

    assert valid_meta_signature(body, APP_SECRET, good)
    assert not valid_meta_signature(body, APP_SECRET, good.removeprefix("sha256="))
    assert not valid_meta_signature(body + b" ", APP_SECRET, good)
    assert not valid_meta_signature(body, APP_SECRET, None)


def test_meta_inbound_reads_interactive_and_template_replies() -> None:
    interactive = meta_payload(reply_id="slot:abc")
    quick = meta_payload(kind="button", reply_id="see_slots", name=None)

    (reply,) = replies(interactive, "111")
    (bare,) = replies(quick, "111")

    assert (reply.reply_id, reply.phone, reply.profile_name) == (
        "slot:abc",
        "+34600000001",
        "María",
    )
    assert bare.reply_id == "see_slots" and bare.profile_name is None
    assert phone_number_ids(interactive) == ["111"]


def test_meta_inbound_ignores_text_and_other_numbers() -> None:
    assert replies(meta_payload(kind="text"), "111") == []
    assert replies(meta_payload(), "222") == []


def test_store_tokens_are_scoped_to_tenant_and_phone(tmp_path: Path) -> None:
    with wa_rig(tmp_path) as rig:
        start = datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc)
        token = rig.store.create_token("t1", "+34600000001", "ana", start)

        assert rig.store.get_choice("t1", "+34600000001", token) is not None
        assert rig.store.get_choice("t2", "+34600000001", token) is None
        assert rig.store.get_choice("t1", "+34600000002", token) is None


def test_store_claims_are_exclusive(tmp_path: Path) -> None:
    with wa_rig(tmp_path) as rig:
        start = datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc)
        token = rig.store.create_token("t1", "+34600000001", "ana", start)

        assert rig.store.claim_booking(token) is True
        assert rig.store.claim_booking(token) is False
        rig.store.release_booking(token)
        assert rig.store.claim_booking(token) is True
        assert rig.store.claim_message("t1", "w1") is True
        assert rig.store.claim_message("t1", "w1") is False
        assert rig.store.claim_message("t2", "w1") is True


def test_meta_inbound_tolerates_malformed_payload() -> None:
    assert phone_number_ids({"entry": [{"changes": [{"value": "x"}]}]}) == []
    assert phone_number_ids({}) == []
