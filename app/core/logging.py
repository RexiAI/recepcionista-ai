"""Structured JSON logging with a trace id per request."""

from __future__ import annotations

import json
import logging
import sys
import unicodedata
from contextvars import ContextVar

_trace_id: ContextVar[str] = ContextVar("trace_id", default="-")


def new_trace_id() -> str:
    """Generate a fresh trace id."""
    from uuid import uuid4

    return uuid4().hex


def set_trace_id(value: str) -> None:
    """Bind the trace id for the current request."""
    _trace_id.set(value)


def current_trace_id() -> str:
    """The trace id of the current request (``-`` outside one)."""
    return _trace_id.get()


class JsonFormatter(logging.Formatter):
    """One JSON object per log line, carrying the trace id."""

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, object] = {
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "traceId": current_trace_id(),
        }
        # Structured fields a call site attaches with ``extra={"fields": {...}}``.
        fields = getattr(record, "fields", None)
        if isinstance(fields, dict):
            entry.update(fields)
        return json.dumps(entry)


_APP_LOGGER = "app"


def configure_logging(level: int = logging.INFO) -> None:
    """Send this app's logs to stdout as JSON, once.

    Configures the ``app`` namespace only — leaving the root logger alone keeps
    third-party INFO chatter (httpx, sqlalchemy) out of the service's stdout.
    """
    logger = logging.getLogger(_APP_LOGGER)
    logger.setLevel(level)
    if any(isinstance(handler.formatter, JsonFormatter) for handler in logger.handlers):
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)


def safe_log_value(value: str, limit: int = 64) -> str:
    """Neutralise control characters and cap length so untrusted input cannot forge log lines."""
    cleaned = "".join("?" if unicodedata.category(ch) == "Cc" else ch for ch in value)
    return cleaned if len(cleaned) <= limit else cleaned[:limit] + "…"
