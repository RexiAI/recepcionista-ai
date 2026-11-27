"""Vendor-neutral LLM turn values: what a conversation model returned, or why it could not."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class LlmErrorKind(str, Enum):
    """Why a model call produced no usable reply."""

    UNAVAILABLE = "UNAVAILABLE"
    BAD_RESPONSE = "BAD_RESPONSE"


@dataclass(frozen=True)
class LlmError:
    """An LLM port failure — never an exception."""

    kind: LlmErrorKind
    detail: str = ""


@dataclass(frozen=True)
class ToolCall:
    """One function call the model asked for; ``arguments`` is the raw JSON text."""

    id: str
    name: str
    arguments: str


@dataclass(frozen=True)
class LlmReply:
    """The model's text and the tool calls it wants run before it continues."""

    text: str
    tool_calls: tuple[ToolCall, ...] = ()
