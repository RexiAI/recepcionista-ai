"""Property tests for spec 007: signature gate, handoff silence, retention, inbox escaping."""

from __future__ import annotations

import tempfile
from datetime import timedelta
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from app.api.inbox_pages import render_conversation, render_list
from app.core.webhook_signatures import valid_meta_signature
from app.domain.conversation import Conversation, ConversationState, MessageDirection
from app.domain.inbox_catalog import inbox_strings
from app.domain.whatsapp import InboundMessage
from app.services.retention import RetentionService
from app.services.whatsapp_conversation import InboundConversationService
from tests.acceptance.test_s007_ac_conversation import FakeFlow
from tests.support.whatsapp import CALLER, NOW, meta_signature, wa_rig

SECRET = "app-secret"
BODIES = st.binary(max_size=200)


@given(body=BODIES, tampered=st.binary(min_size=1, max_size=20))
def test_tampered_body_never_verifies(body: bytes, tampered: bytes) -> None:
    signature = meta_signature(body, SECRET)

    assert valid_meta_signature(body, SECRET, signature)
    assert not valid_meta_signature(body + tampered, SECRET, signature)


@given(body=BODIES, other=st.text(min_size=1, max_size=20).filter(lambda s: s != SECRET))
def test_wrong_secret_never_verifies(body: bytes, other: str) -> None:
    assert not valid_meta_signature(body, SECRET, meta_signature(body, other))


@given(texts=st.lists(st.text(max_size=30), min_size=1, max_size=4), minutes=st.integers(0, 59))
@settings(max_examples=25, deadline=None)
def test_bot_stays_silent_while_handed_off(texts: list[str], minutes: int) -> None:
    with tempfile.TemporaryDirectory() as tmp, wa_rig(Path(tmp)) as rig:
        quiet = rig.tenant.config.handoff.quiet_hours
        at = rig.now - timedelta(hours=quiet - 1, minutes=minutes)
        rig.conversations.save(Conversation("t1", CALLER, ConversationState.HANDED_OFF, at, at))
        conversation = InboundConversationService(
            rig.store, rig.conversations, rig.clock, FakeFlow()
        )

        for index, text in enumerate(texts):
            conversation.handle(rig.tenant, InboundMessage(f"w{index}", CALLER, text))

        assert rig.messaging.messages == []
        assert rig.conversations.get("t1", CALLER).state is ConversationState.HANDED_OFF


@given(
    days=st.integers(1, 90),
    ages=st.lists(st.integers(0, 200), min_size=1, max_size=8, unique=True),
)
@settings(max_examples=25, deadline=None)
def test_purge_deletes_exactly_the_entries_older_than_retention(days: int, ages: list[int]) -> None:
    with tempfile.TemporaryDirectory() as tmp, wa_rig(Path(tmp)) as rig:
        for age in ages:
            when = NOW - timedelta(days=age, hours=1)
            rig.conversations.log_message(
                "t1", CALLER, MessageDirection.CUSTOMER, f"m{age}", when, f"w{age}"
            )

        RetentionService(rig.conversations, days, lambda: NOW).purge()

        kept = {m.text for m in rig.conversations.messages("t1", CALLER)}
        assert kept == {f"m{a}" for a in ages if timedelta(days=a, hours=1) < timedelta(days=days)}


@given(text=st.text(max_size=60), phone=st.text(max_size=20), error=st.text(max_size=30))
def test_inbox_html_never_contains_raw_markup_from_input(text: str, phone: str, error: str) -> None:
    from app.domain.conversation import LoggedMessage

    marker = "<" + "script"
    strings = inbox_strings("en", "en")
    messages = [LoggedMessage(MessageDirection.CUSTOMER, marker + text, NOW, "w")]
    conversation = Conversation("t1", marker + phone)

    page = render_conversation(strings, "tok", conversation, messages, "c", error=marker + error)
    listing = render_list(strings, "tok", [conversation], explicit=False)

    assert marker not in page and marker not in listing
    assert "&lt;script" in page
