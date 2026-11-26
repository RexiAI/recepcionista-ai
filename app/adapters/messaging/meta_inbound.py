"""Pick the pieces of a Meta Cloud webhook payload the inbound flows care about."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any

from app.domain.whatsapp import InboundEcho, InboundEvent, InboundMessage, InboundReply


def _values(payload: Mapping[str, Any]) -> Iterator[Mapping[str, Any]]:
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value")
            if isinstance(value, dict):
                yield value


def phone_number_ids(payload: Mapping[str, Any]) -> list[str]:
    """Every distinct business ``phone_number_id`` the payload addresses."""
    ids = (str((v.get("metadata") or {}).get("phone_number_id") or "") for v in _values(payload))
    return list(dict.fromkeys(ident for ident in ids if ident))


def _reply(message: Mapping[str, Any]) -> tuple[str, str] | None:
    """``(id, title)`` of an interactive reply or a template quick-reply; else ``None``."""
    if message.get("type") == "button":
        button = message.get("button") or {}
        rid = str(button.get("payload") or "")
        return (rid, str(button.get("text") or rid)) if rid else None
    interactive = message.get("interactive") or {}
    chosen = interactive.get("button_reply") or interactive.get("list_reply") or {}
    rid = str(chosen.get("id") or "")
    return (rid, str(chosen.get("title") or rid)) if rid else None


def _profile_name(value: Mapping[str, Any], sender: str) -> str | None:
    for contact in value.get("contacts") or []:
        if str(contact.get("wa_id")) == sender:
            return str((contact.get("profile") or {}).get("name") or "") or None
    return None


def _body(message: Mapping[str, Any]) -> str:
    kind = str(message.get("type") or "")
    if kind == "text":
        return str((message.get("text") or {}).get("body") or "")
    return f"[{kind}]"


def _customer_message(value: Mapping[str, Any], message: Mapping[str, Any]) -> InboundMessage:
    sender = str(message.get("from") or "")
    chosen = _reply(message)
    return InboundMessage(
        wamid=str(message["id"]),
        phone=f"+{sender}",
        text=chosen[1] if chosen else _body(message),
        reply_id=chosen[0] if chosen else None,
        profile_name=_profile_name(value, sender),
    )


def _echoes(value: Mapping[str, Any]) -> Iterator[InboundEcho]:
    for echo in value.get("message_echoes") or []:
        if echo.get("id") and echo.get("to"):
            yield InboundEcho(str(echo["id"]), f"+{echo['to']}", _body(echo))


def inbound_events(payload: Mapping[str, Any], phone_number_id: str) -> list[InboundEvent]:
    """Customer messages and owner echoes addressed to ``phone_number_id``; statuses are dropped."""
    found: list[InboundEvent] = []
    for value in _values(payload):
        if (value.get("metadata") or {}).get("phone_number_id") != phone_number_id:
            continue
        found.extend(
            _customer_message(value, m) for m in value.get("messages") or [] if m.get("id")
        )
        found.extend(_echoes(value))
    return found


def replies(payload: Mapping[str, Any], phone_number_id: str) -> list[InboundReply]:
    """Button/list replies addressed to ``phone_number_id``; other message types are dropped."""
    messages = (
        e for e in inbound_events(payload, phone_number_id) if isinstance(e, InboundMessage)
    )
    return [reply for m in messages if (reply := m.as_reply()) is not None]
