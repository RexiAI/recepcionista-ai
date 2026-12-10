"""Acceptance tests for spec 016 AC-016-30 .. AC-016-37 — abandonment wiring."""

from __future__ import annotations

import itertools
import json
import threading
import time
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from datetime import time as clock_time
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from app.domain.enums import CallOutcome
from app.domain.errors import CalendarError, CalendarErrorKind
from app.domain.events import Slot
from app.domain.llm import LlmReply, ToolCall
from app.domain.result import Ok
from app.repositories.call_sessions import InMemoryCallSessionStore
from app.services.voice_session import CallSession
from tests.support.dates import future_day, future_slot
from tests.support.media import (
    WAIT_SECONDS,
    FakeStt,
    FakeTts,
    disclosure_done,
    media_app,
    open_call,
)
from tests.support.selfhosted import FakeClock, ScriptedLlm, sh_config
from tests.support.whatsapp import FakeCalendar

MADRID = ZoneInfo("Europe/Madrid")
NOW = datetime.combine(date.today(), clock_time(9, 0), tzinfo=UTC)
GATE_TIMEOUT = 10.0
FIND_SLOTS_ARGS = f'{{"date_from": "{future_day(1)}", "date_to": "{future_day(2)}"}}'
BOOKING_ARGS = '{"slot_id": "s1", "caller_name": "Ana", "caller_phone": "+34600000000"}'


def never() -> bool:
    return False


def after_rounds(limit: int) -> Callable[[], bool]:
    """A cancellation predicate that is False for ``limit`` rounds, then True."""
    calls = itertools.count()
    return lambda: next(calls) >= limit


def slot_at(hour: int = 9) -> Slot:
    start = future_slot(hour, MADRID, 1)
    return Slot(start=start, end=start + timedelta(hours=1))


def calendar_with_slot() -> FakeCalendar:
    calendar = FakeCalendar()
    calendar.slots = [slot_at()]
    return calendar


def find_reply(tool_call_id: str = "t1") -> Ok[LlmReply]:
    return Ok(LlmReply("", (ToolCall(tool_call_id, "find_slots", FIND_SLOTS_ARGS),)))


def book_reply(tool_call_id: str = "t2") -> Ok[LlmReply]:
    return Ok(LlmReply("", (ToolCall(tool_call_id, "book_slot", BOOKING_ARGS),)))


def session_with(calendar: FakeCalendar, replies: list[Any]) -> CallSession:
    llm: Any = ScriptedLlm(replies)
    return CallSession("CA1", sh_config(), calendar, llm, FakeClock(), now=lambda: NOW)


def tool_payloads(messages: list[dict[str, Any]]) -> list[Any]:
    return [json.loads(m["content"]) for m in messages if m["role"] == "tool"]


def test_s016_ac_016_30_abandoned_booking_turn_cancels_and_the_next_prompt_sees_it() -> None:
    calendar = calendar_with_slot()
    llm: Any = ScriptedLlm([find_reply(), book_reply(), Ok(LlmReply("El martes."))])
    session = CallSession("CA1", sh_config(), calendar, llm, FakeClock(), now=lambda: NOW)

    turn = session.begin_turn("quiero cita", "es-ES")
    session.abandon_turn(turn, session.run_turn(turn, cancelled=after_rounds(2)))
    second = session.begin_turn("el martes", "es-ES")
    session.run_turn(second, cancelled=never)

    assert calendar.cancels == ["evt-1"]
    assert {"event_id": "evt-1", "slot_id": "s1", "cancelled": True} in tool_payloads(llm.seen[2])


def test_s016_ac_016_31_committed_booking_is_kept() -> None:
    calendar = calendar_with_slot()
    session = session_with(calendar, [find_reply(), book_reply(), Ok(LlmReply("Perfecto."))])
    turn = session.begin_turn("quiero cita", "es-ES")
    session.commit_turn(turn, session.run_turn(turn, cancelled=never))
    store = InMemoryCallSessionStore()

    session.finish(store)

    saved = store.get("CA1")
    assert calendar.cancels == []
    assert saved is not None
    assert (saved.status, saved.event_id) == (CallOutcome.BOOKED, "evt-1")


def test_s016_ac_016_32_later_abandoned_turn_keeps_an_earlier_booking() -> None:
    calendar = calendar_with_slot()
    session = session_with(
        calendar,
        [find_reply(), book_reply(), Ok(LlmReply("Perfecto.")), Ok(LlmReply("Vale."))],
    )
    first = session.begin_turn("quiero cita", "es-ES")
    session.commit_turn(first, session.run_turn(first, cancelled=never))
    second = session.begin_turn("gracias", "es-ES")
    session.abandon_turn(second, session.run_turn(second, cancelled=lambda: True))
    store = InMemoryCallSessionStore()

    session.finish(store)

    saved = store.get("CA1")
    assert calendar.cancels == []
    assert saved is not None
    assert (saved.status, saved.event_id) == (CallOutcome.BOOKED, "evt-1")


def test_s016_ac_016_33_cancelled_booking_leaves_the_call_unbooked() -> None:
    calendar = calendar_with_slot()
    session = session_with(calendar, [find_reply(), book_reply()])
    turn = session.begin_turn("quiero cita", "es-ES")
    session.abandon_turn(turn, session.run_turn(turn, cancelled=after_rounds(2)))
    store = InMemoryCallSessionStore()

    session.finish(store)

    saved = store.get("CA1")
    assert saved is not None
    assert (saved.status, saved.event_id) == (CallOutcome.NOT_BOOKED, None)


def test_s016_ac_016_34_failed_cancel_leaves_the_call_booked() -> None:
    calendar = calendar_with_slot()
    calendar.cancel_error = CalendarError(CalendarErrorKind.CANCEL_FAILED, "provider said no")
    llm: Any = ScriptedLlm([find_reply(), book_reply(), Ok(LlmReply("Vale."))])
    session = CallSession("CA1", sh_config(), calendar, llm, FakeClock(), now=lambda: NOW)
    turn = session.begin_turn("quiero cita", "es-ES")
    session.abandon_turn(turn, session.run_turn(turn, cancelled=after_rounds(2)))
    following = session.begin_turn("el martes", "es-ES")
    session.run_turn(following, cancelled=never)
    store = InMemoryCallSessionStore()

    session.finish(store)

    saved = store.get("CA1")
    assert saved is not None
    assert (saved.status, saved.event_id) == (CallOutcome.BOOKED, "evt-1")
    assert {
        "event_id": "evt-1",
        "slot_id": "s1",
        "cancelled": False,
        "error": "CANCEL_FAILED",
    } in tool_payloads(llm.seen[2])


def test_s016_ac_016_35_interrupted_confirmation_is_kept(tmp_path: Path) -> None:
    calendar = calendar_with_slot()
    llm = ScriptedLlm([find_reply(), book_reply(), Ok(LlmReply("Perfecto."))])
    with media_app(
        tmp_path,
        llm=llm,
        calendar=calendar,
        tts=FakeTts(chunks=80, chunk_delay=0.02),
    ) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
            rig.stt.say("quiero cita")
            assert wire.wait_for(lambda: rig.tts.bot_started >= 2 and bool(calendar.booked))
            rig.stt.vad_start()
            assert wire.wait_for(lambda: wire.count("clear") >= 1)
            wire.send({"event": "stop", "streamSid": "MZ1"})
            assert wire.wait_for(lambda: rig.sh.sessions.get("CA1") is not None)
        saved = rig.sh.sessions.get("CA1")
    assert calendar.cancels == []
    assert saved is not None and saved.status is CallOutcome.BOOKED


class BlockingCancel(FakeCalendar):
    """A calendar whose cancel holds until the test releases it."""

    def __init__(self) -> None:
        super().__init__()
        self.entered = threading.Event()
        self.release = threading.Event()

    def cancel(self, booking_ref: str) -> Any:
        self.entered.set()
        assert self.release.wait(GATE_TIMEOUT)
        return super().cancel(booking_ref)


class HeldLlm(ScriptedLlm):
    """Holds one scripted model request so the test can act while the turn is in flight."""

    def __init__(self, replies: list[Any], hold_at: int) -> None:
        super().__init__(replies)
        self._hold_at = hold_at
        self._go = threading.Event()
        self.held = threading.Event()

    def complete(self, messages: list[dict[str, Any]]) -> Any:
        if len(self.seen) == self._hold_at:
            self.held.set()
            assert self._go.wait(GATE_TIMEOUT)
        return super().complete(messages)

    def go(self) -> None:
        self._go.set()


def test_s016_ac_016_36_cancellation_is_recorded_before_the_next_turn_runs(
    tmp_path: Path,
) -> None:
    calendar = BlockingCancel()
    calendar.slots = [slot_at()]
    stt = FakeStt()
    llm = HeldLlm([find_reply(), book_reply(), Ok(LlmReply("Perfecto.")), Ok(LlmReply("Vale."))], 2)
    with media_app(tmp_path, llm=llm, calendar=calendar, stt=stt) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
            rig.stt.say("quiero cita")
            assert wire.wait_for(lambda: llm.held.is_set() and bool(calendar.booked))
            rig.stt.vad_start()
            assert wire.wait_for(lambda: wire.count("clear") >= 1)
            llm.go()
            assert calendar.entered.wait(WAIT_SECONDS)
            pending = stt.say_nowait("el martes")
            assert wire.wait_for(lambda: False, timeout=0.3) is False
            assert len(llm.seen) == 3
            calendar.release.set()
            pending.result(WAIT_SECONDS)
            assert wire.wait_for(lambda: len(llm.seen) >= 4)
    prompt = llm.seen[3]
    assert {"event_id": "evt-1", "slot_id": "s1", "cancelled": True} in tool_payloads(prompt)
    assert calendar.cancels == ["evt-1"]


def test_s016_ac_016_37_call_ending_mid_turn_keeps_the_booking(tmp_path: Path) -> None:
    calendar = calendar_with_slot()
    llm = HeldLlm([find_reply(), book_reply(), Ok(LlmReply("Perfecto."))], 2)
    with media_app(tmp_path, llm=llm, calendar=calendar) as rig:
        with open_call(rig) as wire:
            assert wire.wait_for(lambda: disclosure_done(rig))
            rig.stt.say("quiero cita")
            assert wire.wait_for(lambda: llm.held.is_set() and bool(calendar.booked))
            wire.send({"event": "stop", "streamSid": "MZ1"})
            assert wire.wait_for(lambda: rig.sh.sessions.get("CA1") is not None)
        llm.go()
        time.sleep(0.3)

    assert calendar.cancels == []
