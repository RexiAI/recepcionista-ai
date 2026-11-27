"""Unit tests for spec 010 Tasks 6 and 9 — the call session."""

from __future__ import annotations

import logging

import pytest

from app.domain.enums import CallOutcome
from app.domain.llm import LlmError, LlmErrorKind, LlmReply, ToolCall
from app.domain.result import Err, Ok
from app.repositories.call_sessions import InMemoryCallSessionStore
from app.services.voice_session import MAX_TOOL_ROUNDS, CallSession
from tests.support.selfhosted import FakeClock, ScriptedLlm, sh_config
from tests.support.whatsapp import FakeCalendar


def session_with(llm: object, clock: FakeClock | None = None, **cfg: object) -> CallSession:
    return CallSession(
        "CA1",
        sh_config(**cfg),
        FakeCalendar(),
        llm,
        clock or FakeClock(),
        caller_phone="+34600000001",  # type: ignore[arg-type]
    )


def test_s010_respond_returns_the_model_text_in_the_detected_voice() -> None:
    session = session_with(ScriptedLlm([Ok(LlmReply("Hola"))]))

    spoken = session.respond("hello", "en-GB")

    assert (spoken.text, spoken.voice) == ("Hola", "en-US-Neural2-C")


def test_s010_tool_results_are_fed_back_to_the_model() -> None:
    call = ToolCall("t1", "nope", "{}")
    llm = ScriptedLlm([Ok(LlmReply("", (call,))), Ok(LlmReply("listo"))])

    session_with(llm).respond("x")

    tool_message = llm.seen[1][-1]
    assert tool_message["role"] == "tool" and "UNKNOWN_TOOL" in tool_message["content"]


def test_s010_llm_failure_speaks_the_generic_error() -> None:
    llm = ScriptedLlm([Err(LlmError(LlmErrorKind.UNAVAILABLE))])

    assert "algo ha fallado" in session_with(llm).respond("x").text


def test_s010_endless_tool_calls_stop_after_the_round_limit() -> None:
    call = ToolCall("t1", "nope", "{}")
    llm = ScriptedLlm([Ok(LlmReply("", (call,))) for _ in range(MAX_TOOL_ROUNDS)])

    session_with(llm).respond("x")

    assert len(llm.seen) == MAX_TOOL_ROUNDS


def test_s010_no_llm_speaks_the_generic_error() -> None:
    assert "algo ha fallado" in session_with(None).respond("x").text


def test_s010_unbooked_call_saves_a_not_booked_result_with_the_caller_phone() -> None:
    sessions = InMemoryCallSessionStore()

    session_with(ScriptedLlm([])).finish(sessions)

    result = sessions.get("CA1")
    assert result is not None and result.status is CallOutcome.NOT_BOOKED
    assert result.details.callback_phone == "+34600000001"


def test_s010_only_the_first_response_is_measured(caplog: pytest.LogCaptureFixture) -> None:
    clock = FakeClock()
    session = session_with(ScriptedLlm([]), clock)
    session.mark_caller_speech_end()
    clock.now = 0.5
    session.mark_first_audio()
    session.mark_caller_speech_end()
    clock.now = 9.0
    session.mark_first_audio()

    with caplog.at_level(logging.INFO):
        session.finish(InMemoryCallSessionStore())

    assert any("first_response_ms=500" in r.getMessage() for r in caplog.records)


def test_s010_first_audio_without_speech_end_measures_nothing(
    caplog: pytest.LogCaptureFixture,
) -> None:
    session = session_with(ScriptedLlm([]))
    session.mark_first_audio()

    with caplog.at_level(logging.INFO):
        session.finish(InMemoryCallSessionStore())

    assert not [r for r in caplog.records if "first_response_ms" in r.getMessage()]
