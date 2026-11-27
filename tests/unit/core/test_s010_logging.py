"""Unit tests for the structured ``fields`` the JSON log formatter now emits (spec 010 Task 9)."""

from __future__ import annotations

import json
import logging

from app.core.logging import JsonFormatter


def record(**extra: object) -> logging.LogRecord:
    made = logging.LogRecord("app.x", logging.INFO, __file__, 1, "msg", (), None)
    for key, value in extra.items():
        setattr(made, key, value)
    return made


def test_s010_structured_fields_are_merged_into_the_json_line() -> None:
    line = json.loads(JsonFormatter().format(record(fields={"first_response_ms": 900})))

    assert line["first_response_ms"] == 900
    assert line["message"] == "msg"


def test_s010_a_record_without_fields_is_unchanged() -> None:
    line = json.loads(JsonFormatter().format(record()))

    assert set(line) == {"level", "logger", "message", "traceId"}
