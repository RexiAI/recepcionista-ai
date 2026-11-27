"""The function-calling tool definitions every LLM provider is given (OpenAI-compatible schema)."""

from __future__ import annotations

from typing import Any

FIND_SLOTS = "find_slots"
BOOK_SLOT = "book_slot"

TOOL_DEFINITIONS: tuple[dict[str, Any], ...] = (
    {
        "type": "function",
        "function": {
            "name": FIND_SLOTS,
            "description": "List free appointment slots between two dates (YYYY-MM-DD, inclusive).",
            "parameters": {
                "type": "object",
                "properties": {
                    "date_from": {"type": "string", "description": "First day, YYYY-MM-DD"},
                    "date_to": {"type": "string", "description": "Last day, YYYY-MM-DD"},
                },
                "required": ["date_from", "date_to"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": BOOK_SLOT,
            "description": "Book one slot returned by find_slots for the caller.",
            "parameters": {
                "type": "object",
                "properties": {
                    "slot_id": {"type": "string", "description": "A slot_id from find_slots"},
                    "caller_name": {"type": "string"},
                    "caller_phone": {"type": "string", "description": "Caller phone, E.164"},
                },
                "required": ["slot_id", "caller_name", "caller_phone"],
            },
        },
    },
)
