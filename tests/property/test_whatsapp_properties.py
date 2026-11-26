"""Property tests: money rendering, follow-up idempotency, slot offer, signature checks."""

from __future__ import annotations

import tempfile
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from app.core.webhook_signatures import valid_meta_signature, valid_twilio_signature
from app.domain.events import Slot
from app.domain.money import format_minor_units
from app.domain.slot_format import format_slot
from app.domain.whatsapp import FollowUpOutcome, FollowUpReason
from app.services.followup import MissedCallFollowUpService
from app.services.slot_offer import SlotOfferService
from tests.support.whatsapp import (
    CALLER,
    DISPLAY_FORMAT,
    meta_signature,
    slot,
    twilio_signature,
    wa_rig,
)

EXPONENTS = {"EUR": 2, "USD": 2, "JPY": 0, "KRW": 0, "BHD": 3, "KWD": 3}
HOURS = st.tuples(st.integers(1, 28), st.integers(8, 18))


@given(amount=st.integers(0, 10**12), currency=st.sampled_from(sorted(EXPONENTS)))
def test_money_rendering_is_exact_at_the_currency_precision(amount: int, currency: str) -> None:
    text = format_minor_units(amount, currency)
    number, code = text.split(" ")
    exponent = EXPONENTS[currency]

    assert code == currency
    assert len(number.partition(".")[2]) == exponent
    assert Decimal(number).scaleb(exponent) == amount


@settings(deadline=None, max_examples=15)
@given(repeats=st.integers(2, 5))
def test_followup_is_sent_at_most_once_per_call(repeats: int) -> None:
    with tempfile.TemporaryDirectory() as tmp, wa_rig(Path(tmp)) as rig:
        service = MissedCallFollowUpService(rig.store, rig.clock)
        outcomes = [
            service.handle(rig.tenant, "CA1", CALLER, FollowUpReason.MISSED_CALL)
            for _ in range(repeats)
        ]

        assert outcomes[0] is FollowUpOutcome.SENT
        assert set(outcomes[1:]) == {FollowUpOutcome.DUPLICATE}
        assert len(rig.messaging.messages) == 1


def _start(offered: Slot) -> datetime:
    return offered.start


@settings(deadline=None, max_examples=15)
@given(
    spots=st.lists(HOURS, max_size=30, unique=True),
    max_options=st.integers(1, 10),
)
def test_slot_offer_is_bounded_and_ascending(
    spots: list[tuple[int, int]], max_options: int
) -> None:
    with tempfile.TemporaryDirectory() as tmp, wa_rig(Path(tmp)) as rig:
        rig.with_config(
            slots=rig.tenant.config.slots.model_copy(update={"max_options": max_options})
        )
        rig.calendar.slots = [slot(d, h, "ana" if d % 2 else "luis") for d, h in spots]

        SlotOfferService(rig.store, rig.clock).offer(rig.tenant, CALLER)

        sent = rig.messaging.messages[-1]
        if not spots:
            assert sent.kind == "text"
            return
        rows = sent.rows
        assert len(rows) == min(len(spots), max_options, 10)
        offered = sorted((slot(d, h, "ana" if d % 2 else "luis") for d, h in spots), key=_start)
        names = {"ana": "Ana", "luis": "Luis"}
        expected = [
            format_slot(DISPLAY_FORMAT, names[str(s.staff_id)], s.start, "es-ES")
            for s in offered[: len(rows)]
        ]
        assert [r.title for r in rows] == expected
        assert len(rows) <= min(max_options, 10)


@given(
    body=st.binary(max_size=200),
    flip=st.integers(0, 10**6),
    extra=st.binary(min_size=1, max_size=8),
)
def test_meta_signature_rejects_any_tampered_body(body: bytes, flip: int, extra: bytes) -> None:
    signature = meta_signature(body, "secret")
    assert valid_meta_signature(body, "secret", signature)
    assert not valid_meta_signature(body + extra, "secret", signature)
    assert not valid_meta_signature(body, "other", signature)
    if body:
        mutated = bytearray(body)
        mutated[flip % len(body)] ^= 0x01
        assert not valid_meta_signature(bytes(mutated), "secret", signature)


@given(
    params=st.dictionaries(st.text(min_size=1, max_size=6), st.text(max_size=8), max_size=4),
    key=st.text(min_size=1, max_size=6),
)
def test_twilio_signature_rejects_any_tampered_params(params: dict[str, str], key: str) -> None:
    url = "https://example.test/hook"
    signature = twilio_signature(url, params, "tok")
    assert valid_twilio_signature(url, params, "tok", signature)
    tampered = {**params, key: params.get(key, "") + "x"}
    assert not valid_twilio_signature(url, tampered, "tok", signature)
