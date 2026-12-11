"""Spec 015 Task 2: barge-in while the reply is being generated (AC-015-06 .. AC-015-11)."""

from __future__ import annotations

import threading
from pathlib import Path

from app.domain.disclosure import DISCLOSURE_ES
from app.domain.llm import LlmReply, ToolCall
from app.domain.result import Ok
from tests.support.dates import future_day
from tests.support.media import (
    WAIT_SECONDS,
    FakeTts,
    MediaRig,
    Wire,
    disclosure_done,
    last_media_after_clear,
    media_app,
    open_call,
    reply,
)
from tests.support.selfhosted import ScriptedLlm

ES_VOICE = "es-ES-Neural2-A"
QUESTION = "¿Qué día le viene bien?"
ANSWER = "Perfecto."
GENERATING = "Claro."
FIND_SLOTS_ARGS = f'{{"date_from": "{future_day(1)}", "date_to": "{future_day(7)}"}}'
FINAL_REPLY = "Tengo el martes a las 10."


class OnceGate(threading.Event):
    """A gate that lets the first waiter through and holds every later one."""

    def __init__(self) -> None:
        super().__init__()
        self._served = False
        self._guard = threading.Lock()

    def wait(self, timeout: float | None = None) -> bool:
        with self._guard:
            if not self._served:
                self._served = True
                return True
        return super().wait(timeout)


def held_llm(*texts: str) -> tuple[ScriptedLlm, threading.Event]:
    gate = threading.Event()
    return ScriptedLlm([reply(text) for text in texts], gate=gate), gate


def speak(rig: MediaRig, wire: Wire, utterances: int) -> bool:
    return wire.wait_for(
        lambda: len(rig.tts.calls) >= utterances and rig.tts.bot_stopped >= utterances
    )


def test_s015_ac_015_06_speech_while_generating_cancels_the_reply(tmp_path: Path) -> None:
    llm, gate = held_llm(GENERATING)
    with media_app(tmp_path, llm=llm) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
            rig.stt.say("quiero cita")
            assert llm.started.wait(WAIT_SECONDS)
            rig.stt.vad_start()
            assert wire.wait_for(lambda: wire.count("clear") >= 1)
            gate.set()
            assert wire.wait_for(lambda: False, timeout=0.3) is False
        [clear] = [m for m in wire.messages if m["event"] == "clear"]
        assert clear == {"event": "clear", "streamSid": "MZ1"}
        assert last_media_after_clear(wire) == 0
    assert [(text, interruptible) for text, _, interruptible in rig.tts.calls] == [
        (DISCLOSURE_ES, False)
    ]


def test_s015_ac_015_07_next_utterance_becomes_the_next_turn(tmp_path: Path) -> None:
    llm, gate = held_llm(GENERATING, ANSWER)
    with media_app(tmp_path, llm=llm) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
            rig.stt.say("quiero cita")
            assert llm.started.wait(WAIT_SECONDS)
            rig.stt.vad_start()
            assert wire.wait_for(lambda: wire.count("clear") >= 1)
            gate.set()
            rig.stt.say("el martes")
            assert speak(rig, wire, 2)
    shown = [m.get("content") for m in llm.seen[1]]
    assert shown.index("quiero cita") < shown.index("el martes")
    assert GENERATING not in shown
    assert [text for text, _, _ in rig.tts.calls[1:]] == [ANSWER]


def test_s015_ac_015_08_interim_transcript_cancels_a_reply_generating(tmp_path: Path) -> None:
    llm, gate = held_llm(GENERATING)
    with media_app(tmp_path, llm=llm) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
            rig.stt.say("quiero cita")
            assert llm.started.wait(WAIT_SECONDS)
            rig.stt.say("el mar", final=False)
            assert wire.wait_for(lambda: wire.count("clear") >= 1)
            gate.set()
            assert wire.wait_for(lambda: False, timeout=0.3) is False
        assert last_media_after_clear(wire) == 0
    assert len(llm.seen) == 1
    assert [text for text, _, _ in rig.tts.calls] == [DISCLOSURE_ES]


def test_s015_ac_015_09_final_transcript_cancels_and_starts_the_new_turn(tmp_path: Path) -> None:
    llm, gate = held_llm(GENERATING, ANSWER)
    with media_app(tmp_path, llm=llm) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
            rig.stt.say("quiero cita")
            assert llm.started.wait(WAIT_SECONDS)
            rig.stt.say("el martes")
            assert wire.wait_for(lambda: wire.count("clear") >= 1)
            assert last_media_after_clear(wire) == 0
            gate.set()
            assert speak(rig, wire, 2)
    assert [text for text, _, _ in rig.tts.calls[1:]] == [ANSWER]


def test_s015_ac_015_10_disclosure_is_still_not_interruptible(tmp_path: Path) -> None:
    with media_app(
        tmp_path, tts=FakeTts(chunks=60, chunk_delay=0.02), replies=[reply(QUESTION)]
    ) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: rig.tts.bot_started >= 1)
            rig.stt.vad_start()
            rig.stt.say("hola", final=False)
            rig.stt.say("hola")
            assert wire.wait_for(lambda: False, timeout=0.3) is False
        assert wire.count("clear") == 0
    assert rig.llm.seen == []
    assert rig.tts.calls == [(DISCLOSURE_ES, ES_VOICE, False)]


def test_s015_ac_015_11_speech_with_nothing_in_flight_does_nothing(tmp_path: Path) -> None:
    with media_app(tmp_path, replies=[reply(QUESTION)]) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
            rig.stt.vad_start()
            rig.stt.vad_start()
            rig.stt.say("mmm", final=False)
            assert wire.wait_for(lambda: False, timeout=0.3) is False
        assert wire.count("clear") == 0
    assert rig.llm.seen == []
    assert rig.tts.calls == [(DISCLOSURE_ES, ES_VOICE, False)]


def test_s015_replaced_turn_keeps_its_tool_exchanges_for_the_next_prompt(
    tmp_path: Path,
) -> None:
    """A turn replaced mid tool loop is abandoned, never dropped: the booking stays in history.

    Turn 1 is held on its second round, after ``find_slots`` really ran. The caller then speaks
    again, which replaces turn 1. The next turn must see turn 1's assistant ``tool_calls`` message
    and its ``role: tool`` result — otherwise it re-books a slot the caller already confirmed —
    and must not see the reply that was never said.
    """
    tool_call = ToolCall("t1", "find_slots", FIND_SLOTS_ARGS)
    gate = OnceGate()
    replies = [
        Ok(LlmReply("", (tool_call,))),
        Ok(LlmReply(FINAL_REPLY)),
        Ok(LlmReply(ANSWER)),
    ]
    with media_app(tmp_path, llm=ScriptedLlm(replies, gate=gate)) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
            rig.stt.say("¿qué hueco hay?")
            assert wire.wait_for(lambda: len(rig.llm.seen) == 2)
            rig.stt.say("el martes")
            assert wire.wait_for(lambda: wire.count("clear") >= 1)
            gate.set()
            assert speak(rig, wire, 2)

    next_prompt = rig.llm.seen[2]
    assert [m["role"] for m in next_prompt] == ["system", "user", "assistant", "tool", "user"]
    assert next_prompt[2]["tool_calls"][0]["function"]["name"] == "find_slots"
    assert next_prompt[3]["tool_call_id"] == "t1"
    assert FINAL_REPLY not in str(next_prompt)
    assert [text for text, _, _ in rig.tts.calls][1:] == [ANSWER]
