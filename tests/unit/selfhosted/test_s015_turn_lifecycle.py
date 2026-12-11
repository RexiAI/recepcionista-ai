"""Spec 015 Task 1: the turn lifecycle of a call session (AC-015-01 .. AC-015-05)."""

from __future__ import annotations

import itertools
from collections.abc import Callable
from typing import Any

from app.domain.llm import LlmError, LlmErrorKind, LlmReply, ToolCall
from app.domain.message_catalog import messages_for
from app.domain.result import Err, Ok
from app.services.voice_session import CallSession, TurnResult
from tests.support.dates import future_day
from tests.support.selfhosted import FakeClock, ScriptedLlm, sh_config
from tests.support.whatsapp import FakeCalendar

ES_VOICE = "es-ES-Neural2-A"
EN_VOICE = "en-US-Neural2-C"
FIND_SLOTS_ARGS = f'{{"date_from": "{future_day(1)}", "date_to": "{future_day(7)}"}}'


def session_with(llm: Any, **cfg: object) -> CallSession:
    return CallSession("CA1", sh_config(**cfg), FakeCalendar(), llm, FakeClock())


def contents(messages: list[dict[str, Any]]) -> list[tuple[str, Any]]:
    return [(m["role"], m.get("content")) for m in messages]


def never() -> bool:
    return False


def cancel_after_first_round() -> Callable[[], bool]:
    """A cancellation predicate that is False once, then True for every later round."""
    calls = itertools.count()
    return lambda: next(calls) > 0


def test_s015_ac_015_01_completed_turn_appends_its_reply() -> None:
    llm = ScriptedLlm([Ok(LlmReply("Hola.")), Ok(LlmReply("Hasta luego."))])
    session = session_with(llm)

    first = session.begin_turn("quiero cita", "es-ES")
    spoken = session.commit_turn(first, session.run_turn(first, cancelled=never))
    second = session.begin_turn("el martes")
    session.commit_turn(second, session.run_turn(second, cancelled=never))

    assert llm.seen[0][0]["role"] == "system"
    assert contents(llm.seen[0][-1:]) == [("user", "quiero cita")]
    assert contents(llm.seen[1][-3:-1]) == [("user", "quiero cita"), ("assistant", "Hola.")]
    assert (spoken.text, spoken.voice) == ("Hola.", ES_VOICE)


def test_s015_ac_015_02_abandoned_turn_records_no_reply() -> None:
    llm = ScriptedLlm(
        [Ok(LlmReply("Vale.")), Ok(LlmReply("El martes a las 10.")), Ok(LlmReply("De nada."))]
    )
    session = session_with(llm)

    abandoned = session.begin_turn("quiero cita", "es-ES")
    session.abandon_turn(abandoned, session.run_turn(abandoned, cancelled=never))
    second = session.begin_turn("el martes", "es-ES")
    session.commit_turn(second, session.run_turn(second, cancelled=never))
    third = session.begin_turn("gracias", "es-ES")
    session.run_turn(third, cancelled=never)

    assert [m["role"] for m in llm.seen[1]] == ["system", "user", "user"]
    assert contents(llm.seen[1][1:]) == [("user", "quiero cita"), ("user", "el martes")]
    assert contents(llm.seen[2][-2:]) == [("assistant", "El martes a las 10."), ("user", "gracias")]


def test_s015_ac_015_03_abandoned_turn_keeps_its_tool_exchanges() -> None:
    tool_call = ToolCall("t1", "find_slots", FIND_SLOTS_ARGS)
    llm = ScriptedLlm([Ok(LlmReply("", (tool_call,))), Ok(LlmReply("Tengo el martes a las 10."))])
    session = session_with(llm)

    turn = session.begin_turn("¿qué hueco hay?", "es-ES")
    result = session.run_turn(turn, cancelled=cancel_after_first_round())
    session.abandon_turn(turn, result)
    second = session.begin_turn("el martes", "es-ES")
    session.run_turn(second, cancelled=never)

    history = llm.seen[1]
    assistants = [m for m in history if m["role"] == "assistant"]
    assert len(llm.seen) == 2
    assert [m["role"] for m in history[:3]] == ["system", "user", "assistant"]
    assert history[2]["tool_calls"][0]["function"]["name"] == "find_slots"
    assert [m["role"] for m in history[3:]] == ["tool", "user"]
    assert history[3]["tool_call_id"] == "t1"
    assert [m["content"] for m in assistants] == [""]


def test_s015_ac_015_04_cancelled_turn_issues_no_further_request() -> None:
    tool_call = ToolCall("t1", "find_slots", FIND_SLOTS_ARGS)
    llm = ScriptedLlm([Ok(LlmReply("", (tool_call,))), Ok(LlmReply("Tengo el martes."))])
    session = session_with(llm)

    turn = session.begin_turn("¿qué hueco hay?", "es-ES")
    result = session.run_turn(turn, cancelled=cancel_after_first_round())

    assert len(llm.seen) == 1
    assert isinstance(result, TurnResult) and result.cancelled and result.text == ""


def test_s015_ac_015_05_llm_failure_becomes_the_generic_error() -> None:
    failure = Err(LlmError(LlmErrorKind.UNAVAILABLE, "ConnectError"))
    llm = ScriptedLlm([failure, Ok(LlmReply("Hola."))])
    session = session_with(llm)

    failed = session.begin_turn("quiero cita", "en-GB")
    spoken = session.commit_turn(failed, session.run_turn(failed, cancelled=never))
    again = session.begin_turn("hola", "en-GB")
    recovered = session.commit_turn(again, session.run_turn(again, cancelled=never))

    assert spoken.text == messages_for("es-ES").generic_error
    assert (recovered.text, recovered.voice) == ("Hola.", EN_VOICE)


def test_s015_cancel_before_the_first_round_makes_no_request() -> None:
    llm = ScriptedLlm([Ok(LlmReply("nunca"))])
    session = session_with(llm)

    turn = session.begin_turn("quiero cita", "es-ES")
    result = session.run_turn(turn, cancelled=lambda: True)
    session.abandon_turn(turn, result)

    assert result == TurnResult("", (), True)
    assert llm.seen == []


def test_s015_committed_turn_keeps_the_tool_exchanges_in_order() -> None:
    tool_call = ToolCall("t1", "nope", "{}")
    llm = ScriptedLlm([Ok(LlmReply("", (tool_call,))), Ok(LlmReply("listo")), Ok(LlmReply("ok"))])
    session = session_with(llm)

    turn = session.begin_turn("x", "es-ES")
    session.commit_turn(turn, session.run_turn(turn, cancelled=never))
    follow_up = session.begin_turn("gracias", "es-ES")
    session.run_turn(follow_up, cancelled=never)

    assert [m["role"] for m in llm.seen[2][1:]] == [
        "user",
        "assistant",
        "tool",
        "assistant",
        "user",
    ]
