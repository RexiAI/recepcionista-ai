"""Spec 015 Task 7: the scripted LLM can be held in flight (AC-015-20)."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from tests.support.media import media_app, reply
from tests.support.selfhosted import GATE_TIMEOUT_SECONDS, ScriptedLlm

WAIT = GATE_TIMEOUT_SECONDS


def test_s015_ac_015_20_scripted_llm_can_be_held_in_flight() -> None:
    gate = threading.Event()
    llm = ScriptedLlm([reply("x")], gate=gate)
    answered: list[Any] = []

    worker = threading.Thread(target=lambda: answered.append(llm.complete([])))
    worker.start()
    assert llm.started.wait(WAIT)
    assert answered == []

    gate.set()
    worker.join(WAIT)
    assert answered == [reply("x")]


def test_s015_scripted_llm_without_a_gate_returns_immediately() -> None:
    llm = ScriptedLlm([reply("y"), reply("z")])

    assert llm.complete([]) == reply("y")
    assert llm.complete([]) == reply("z")


def test_s015_media_app_registers_the_injected_llm(tmp_path: Path) -> None:
    injected = ScriptedLlm([reply("hola")])

    with media_app(tmp_path, llm=injected) as rig:
        assert rig.llm is injected
        assert rig.deps is not None
        built = rig.deps.llm.build(rig.sh.tenant.config)
        assert isinstance(built, ScriptedLlm) and built is injected
