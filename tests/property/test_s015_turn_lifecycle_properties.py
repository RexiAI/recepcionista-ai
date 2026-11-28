"""Spec 015 property: no interleaving of begin/run/commit/abandon records a reply that was not said.

The hand-written lifecycle tests pin one sequence each; this asserts the invariant over arbitrary
ones (AC-015-02, AC-015-03): history keeps every caller turn and every tool exchange in the order
they happened, and a reply reaches it only when that turn was committed. A tool call carries empty
content, so "an assistant message with empty content and no tool calls" is exactly the shape a
recorded-but-unsaid reply would take.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable
from typing import Any

from hypothesis import given
from hypothesis import strategies as st

from app.domain.llm import LlmReply, ToolCall
from app.domain.result import Ok
from app.services.voice_session import CallSession
from tests.support.selfhosted import FakeClock, ScriptedLlm, sh_config
from tests.support.whatsapp import FakeCalendar

UNKNOWN_TOOL = "nope"
PROBE_TEXT = "probe"
PROBE_REPLY = "probe-reply"
MAX_TOOL_ROUNDS_UNDER_TEST = 2

# One caller turn: how many tool rounds precede the reply, whether it is committed, and — when it
# is abandoned — after how many rounds the caller speaks over it.
TurnScript = tuple[int, bool, int, str]
SCRIPTS = st.lists(
    st.tuples(
        st.integers(min_value=0, max_value=MAX_TOOL_ROUNDS_UNDER_TEST),
        st.booleans(),
        st.integers(min_value=0, max_value=MAX_TOOL_ROUNDS_UNDER_TEST + 1),
        st.text(max_size=20),
    ),
    max_size=4,
)


def never() -> bool:
    return False


def after_rounds(limit: int) -> Callable[[], bool]:
    """A cancellation predicate that is False for ``limit`` rounds, then True."""
    calls = itertools.count()
    return lambda: next(calls) >= limit


def rounds_run(tool_rounds: int, commit: bool, cancel_after: int) -> int:
    """How many model rounds the turn gets: the cancel point, or the whole script when committed."""
    if commit:
        return tool_rounds + 1
    return min(cancel_after, tool_rounds + 1)


def tool_id(turn: int, round_number: int) -> str:
    return f"t{turn}-{round_number}"


def tool_reply(turn: int, round_number: int) -> LlmReply:
    """A model reply that asks for one tool call and says nothing yet."""
    return LlmReply("", (ToolCall(tool_id(turn, round_number), UNKNOWN_TOOL, "{}"),))


def scripted_replies(script: list[TurnScript]) -> list[Any]:
    """Exactly the replies the turns below will consume, in order, plus the probe's."""
    replies: list[Any] = []
    for turn, (tool_rounds, commit, cancel_after, _text) in enumerate(script):
        rounds = rounds_run(tool_rounds, commit, cancel_after)
        replies.extend(Ok(tool_reply(turn, n)) for n in range(min(rounds, tool_rounds)))
        if rounds > tool_rounds:
            replies.append(Ok(LlmReply(f"reply-{turn}")))
    replies.append(Ok(LlmReply(PROBE_REPLY)))
    return replies


def recorded(script: list[TurnScript]) -> list[str]:
    """The history the turns must leave behind: roles only, with tool ids and reply texts."""
    history: list[str] = []
    for turn, (tool_rounds, commit, cancel_after, text) in enumerate(script):
        history.append(f"user:{text}")
        rounds = rounds_run(tool_rounds, commit, cancel_after)
        for n in range(min(rounds, tool_rounds)):
            history.append(f"assistant:{tool_id(turn, n)}")
            history.append(f"tool:{tool_id(turn, n)}")
        if commit:
            history.append(f"assistant:reply-{turn}")
    return history


def observed(messages: list[dict[str, Any]]) -> list[str]:
    """The same shape as ``recorded``, read off the messages the model was shown."""
    shape: list[str] = []
    for message in messages:
        if message["role"] == "tool":
            shape.append(f"tool:{message['tool_call_id']}")
        elif message["role"] == "assistant" and message.get("tool_calls"):
            [call] = message["tool_calls"]
            shape.append(f"assistant:{call['id']}")
        else:
            shape.append(f"{message['role']}:{message.get('content')}")
    return shape


def assert_no_unsaid_reply(messages: list[dict[str, Any]]) -> None:
    for message in messages:
        if message["role"] != "assistant":
            continue
        assert message["content"] or message.get("tool_calls"), message


def assert_tool_exchanges_intact(messages: list[dict[str, Any]]) -> None:
    pending: list[str] = []
    for message in messages:
        if message["role"] == "assistant":
            pending = [call["id"] for call in message.get("tool_calls", [])]
            continue
        if message["role"] == "tool":
            assert pending and message["tool_call_id"] == pending.pop(0), message
            continue
        assert not pending, "a caller turn arrived with a tool call still unanswered"
    assert not pending, "the history ends with an unanswered tool call"


def session_with(llm: Any) -> CallSession:
    return CallSession("CA1", sh_config(), FakeCalendar(), llm, FakeClock())


@given(script=SCRIPTS)
def test_s015_history_holds_exactly_the_turns_that_happened(script: list[TurnScript]) -> None:
    llm = ScriptedLlm(scripted_replies(script))
    session = session_with(llm)
    spoken: list[str] = []

    for _tool_rounds, commit, cancel_after, text in script:
        started = session.begin_turn(text, "es-ES")
        cancelled = never if commit else after_rounds(cancel_after)
        result = session.run_turn(started, cancelled=cancelled)
        if commit:
            spoken.append(session.commit_turn(started, result).text)
        else:
            session.abandon_turn(started, result)

    probe = session.begin_turn(PROBE_TEXT, "es-ES")
    session.run_turn(probe, cancelled=never)
    history = llm.seen[-1]

    assert history[0]["role"] == "system"
    assert observed(history[1:]) == [*recorded(script), f"user:{PROBE_TEXT}"]
    assert_no_unsaid_reply(history)
    assert_tool_exchanges_intact(history)
    replies = [
        message["content"]
        for message in history
        if message["role"] == "assistant" and not message.get("tool_calls")
    ]
    assert replies == spoken
