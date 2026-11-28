"""How one caller turn becomes a reply: the history it runs against, the reply, the record.

A turn is executed against a snapshot of the conversation, so an interrupted turn never leaves a
half-written history behind: the caller's session decides later whether the messages the turn
really produced are kept (``commit_turn``) or the reply that was never said is dropped
(``abandon_turn``).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from app.core.tenant_config import TenantConfig
from app.domain.llm import LlmReply
from app.domain.ports import LlmClient
from app.domain.result import Err
from app.services.booking_tools import BookingTools

log = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 4


@dataclass(frozen=True)
class Turn:
    """One caller utterance being answered, and the history snapshot to answer it against."""

    text: str
    language: str | None
    messages: tuple[dict[str, Any], ...]


@dataclass(frozen=True)
class TurnResult:
    """What a turn produced: the reply to say, the messages that really happened, the reply record.

    ``history`` holds only exchanges that happened whatever the turn's fate: the caller's turn,
    the model's tool calls and their results. ``reply_message`` is the assistant message that
    records the spoken reply — ``None`` when there is nothing to record (a cancelled turn, or a
    fallback line the model never produced), so recording the reply can never invent one.
    """

    text: str
    history: tuple[dict[str, Any], ...]
    cancelled: bool
    reply_message: dict[str, Any] | None = None


def system_prompt(config: TenantConfig, now: datetime) -> str:
    local = now.astimezone(ZoneInfo(config.timezone))
    return (
        f"You are the phone receptionist of {config.display_name}. Answer briefly, in the "
        "language the caller speaks (Spanish or English). Offer appointments with find_slots "
        f"(at most {config.slots.max_options} options) and book only an offered slot with "
        "book_slot, after asking the caller's name and phone number. "
        f"Today is {local.date().isoformat()} ({config.timezone})."
    )


@dataclass(frozen=True)
class TurnEngine:
    """What a turn runs against: the model, the booking tools, and the line to say on failure."""

    llm: LlmClient | None
    tools: BookingTools
    fallback: str

    def run(self, turn: Turn, cancelled: Callable[[], bool]) -> TurnResult:
        """Run the model (and its tool calls) for ``turn``, touching no session state.

        Safe to call from a worker thread: every message it builds lives on a local copy, and
        ``cancelled()`` is asked before each model round so an interrupted turn issues no
        further request.
        """
        messages = list(turn.messages)
        produced: list[dict[str, Any]] = []
        for _ in range(MAX_TOOL_ROUNDS):
            if cancelled():
                return TurnResult("", tuple(produced), True)
            finished = self._round(messages, produced)
            if finished is not None:
                return finished
        return TurnResult(self.fallback, tuple(produced), False)

    def _round(
        self, messages: list[dict[str, Any]], produced: list[dict[str, Any]]
    ) -> TurnResult | None:
        """One model request plus its tool calls; the finished result, or None to go round again."""
        if self.llm is None:
            return TurnResult(self.fallback, tuple(produced), False)
        result = self.llm.complete(messages)
        if isinstance(result, Err):
            log.warning("llm call failed: %s", result.error.kind.value)
            return TurnResult(self.fallback, tuple(produced), False)
        message = _assistant_message(result.value)
        if not result.value.tool_calls:
            return TurnResult(result.value.text, tuple(produced), False, message)
        records = [message, *_tool_exchanges(self.tools, result.value)]
        _record(messages, produced, records)
        return None


def _record(
    messages: list[dict[str, Any]], produced: list[dict[str, Any]], records: list[dict[str, Any]]
) -> None:
    """Record the same messages in the prompt copy and in the turn's produced history."""
    for record in records:
        messages.append(record)
        produced.append(record)


def _assistant_message(reply: LlmReply) -> dict[str, Any]:
    message: dict[str, Any] = {"role": "assistant", "content": reply.text}
    if reply.tool_calls:
        message["tool_calls"] = [
            {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
            for c in reply.tool_calls
        ]
    return message


def _tool_exchanges(tools: BookingTools, reply: LlmReply) -> list[dict[str, Any]]:
    """One ``tool`` message per requested call, in the order the model asked for them."""
    exchanges: list[dict[str, Any]] = []
    for call in reply.tool_calls:
        outcome = tools.execute(call.name, call.arguments)
        content = outcome.payload if outcome.ok else {"error": outcome.error}
        exchanges.append(
            {
                "role": "tool",
                "tool_call_id": call.id,
                "content": json.dumps(content, ensure_ascii=False),
            }
        )
    return exchanges
