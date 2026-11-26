"""Unit tests for reading customer messages and owner echoes out of a Meta payload."""

from __future__ import annotations

from app.adapters.messaging.meta_inbound import inbound_events
from app.domain.whatsapp import InboundEcho, InboundMessage
from tests.support.whatsapp import echo_payload, meta_payload, status_payload, text_payload


def test_text_message_is_a_customer_message_without_reply_id() -> None:
    (event,) = inbound_events(text_payload("hola", wamid="w7"), "111")

    assert event == InboundMessage("w7", "+34600000001", "hola", None, None)


def test_button_reply_carries_id_and_title() -> None:
    payload = meta_payload(reply_id="menu:otro", name="Ana")
    reply = payload["entry"][0]["changes"][0]["value"]["messages"][0]["interactive"]["button_reply"]
    reply["title"] = "Otro"

    (event,) = inbound_events(payload, "111")

    assert isinstance(event, InboundMessage)
    assert (event.reply_id, event.text, event.profile_name) == ("menu:otro", "Otro", "Ana")


def test_echo_is_addressed_to_the_customer() -> None:
    (event,) = inbound_events(echo_payload("ok", wamid="e2", customer="34611111111"), "111")

    assert event == InboundEcho("e2", "+34611111111", "ok")


def test_statuses_and_other_numbers_yield_nothing() -> None:
    assert inbound_events(status_payload(), "111") == []
    assert inbound_events(text_payload(), "222") == []
    assert inbound_events({"entry": [{"changes": [{"value": "x"}]}]}, "111") == []


def test_message_without_id_is_dropped_and_unknown_type_is_labelled() -> None:
    payload = text_payload()
    message = payload["entry"][0]["changes"][0]["value"]["messages"][0]
    message["type"], message["image"] = "image", {}
    (event,) = inbound_events(payload, "111")
    assert isinstance(event, InboundMessage) and event.text == "[image]"

    del message["id"]
    assert inbound_events(payload, "111") == []
