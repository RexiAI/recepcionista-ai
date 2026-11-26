"""Pick the pieces of a Meta Cloud webhook payload the follow-up cares about."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any

from app.domain.whatsapp import InboundReply


def _values(payload: Mapping[str, Any]) -> Iterator[Mapping[str, Any]]:
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value")
            if isinstance(value, dict):
                yield value


def phone_number_ids(payload: Mapping[str, Any]) -> list[str]:
    """Every business ``phone_number_id`` the payload addresses."""
    ids = (str((v.get("metadata") or {}).get("phone_number_id") or "") for v in _values(payload))
    return [ident for ident in ids if ident]


def _reply_id(message: Mapping[str, Any]) -> str | None:
    """The id of an interactive reply or a template quick-reply; ``None`` for anything else."""
    if message.get("type") == "button":
        return str((message.get("button") or {}).get("payload") or "") or None
    interactive = message.get("interactive") or {}
    chosen = interactive.get("button_reply") or interactive.get("list_reply") or {}
    return str(chosen.get("id") or "") or None


def _profile_name(value: Mapping[str, Any], sender: str) -> str | None:
    for contact in value.get("contacts") or []:
        if str(contact.get("wa_id")) == sender:
            return str((contact.get("profile") or {}).get("name") or "") or None
    return None


def replies(payload: Mapping[str, Any], phone_number_id: str) -> list[InboundReply]:
    """Button/list replies addressed to ``phone_number_id``; other message types are dropped."""
    found: list[InboundReply] = []
    for value in _values(payload):
        if (value.get("metadata") or {}).get("phone_number_id") != phone_number_id:
            continue
        for message in value.get("messages") or []:
            rid = _reply_id(message)
            if rid is None or not message.get("id"):
                continue
            sender = str(message.get("from") or "")
            found.append(
                InboundReply(
                    wamid=str(message["id"]),
                    phone=f"+{sender}",
                    reply_id=rid,
                    profile_name=_profile_name(value, sender),
                )
            )
    return found
