"""Acceptance tests for spec 010 AC-009-01 .. AC-009-04 — end of call, latency, no secrets."""

from __future__ import annotations

import logging
from datetime import timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.adapters.voice.selfhosted.llm import DeepSeekClient
from app.core.tenants import TenantRegistry
from app.domain.enums import CallOutcome
from app.domain.events import Slot
from app.domain.llm import LlmReply, ToolCall
from app.domain.result import Ok
from app.repositories.sqlite_call_log import SqliteCallLogStore
from app.repositories.voice_usage import SqliteVoiceUsageStore
from app.services.first_response import FirstResponseRecorder
from app.services.voice_session import CallSession
from tests.support.payloads import end_of_call
from tests.support.rig import TEST_SECRET, post_signed
from tests.support.selfhosted import (
    MADRID,
    SECRET_ENV,
    VOICE_NUMBER,
    FakeClock,
    NowBox,
    ScriptedLlm,
    ShRig,
    sh_app,
    sh_config,
)

EOC = "/v1/webhooks/voice/selfhosted/end-of-call"
# The rig's wall clock is fixed (NowBox), so the slot is dated relative to it, not to today.
TOMORROW = NowBox().now + timedelta(days=1)
FIND = ToolCall(
    "t1",
    "find_slots",
    f'{{"date_from": "{TOMORROW.date()}", "date_to": "{(TOMORROW + timedelta(days=1)).date()}"}}',
)
BOOK = ToolCall(
    "t2", "book_slot", '{"slot_id": "s1", "caller_name": "Ana", "caller_phone": "+34600000000"}'
)


def booking_llm() -> ScriptedLlm:
    return ScriptedLlm(
        [Ok(LlmReply("", (FIND,))), Ok(LlmReply("", (BOOK,))), Ok(LlmReply("Reservado.", ()))]
    )


def run_booked_call(rig: ShRig, llm: Any, clock: FakeClock | None = None) -> CallSession:
    start = TOMORROW.astimezone(MADRID).replace(hour=9, minute=0)
    rig.calendar.slots = [Slot(start=start, end=start + timedelta(hours=1))]
    session = CallSession(
        "CA9",
        rig.tenant.config,
        rig.calendar,
        llm,
        clock or FakeClock(),
        caller_phone="+34600000000",
        now=rig.clock,
    )
    session.respond("quiero una cita", "es-ES")
    session.finish(rig.sessions)
    return session


def post_end(rig: ShRig, call_id: str = "CA9") -> Any:
    payload = end_of_call(called_number=VOICE_NUMBER, call_id=call_id, duration_seconds=125)
    return post_signed(rig.client, EOC, payload, TEST_SECRET)


def test_s010_ac_009_01_call_log_and_owner_notification(tmp_path: Path) -> None:
    with sh_app(tmp_path) as rig:
        run_booked_call(rig, booking_llm())
        response = post_end(rig)

    assert response.status_code == 200 and response.json()["smsSent"] is True
    [entry] = SqliteCallLogStore(rig.session).list_all()
    assert (entry.call_id, entry.backend_outcome) == ("CA9", CallOutcome.BOOKED)
    assert [to for to, _ in rig.sms.messages] == ["+34612345678"]
    assert len(rig.calendar.booked) == 1
    assert SqliteVoiceUsageStore(rig.session).used_seconds("sh", "2026-11") == 125


def test_s010_ac_009_02_latency_within_budget_logged(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with sh_app(tmp_path) as rig, caplog.at_level(logging.INFO):
        FirstResponseRecorder(TenantRegistry([rig.tenant])).record_first_response("sh", "CA9", 900)

    record = next(r for r in caplog.records if "first_response_ms" in r.getMessage())
    assert "first_response_ms=900" in record.getMessage()
    assert record.fields == {"first_response_ms": 900, "tenant_id": "sh", "call_id": "CA9"}  # type: ignore[attr-defined]
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


def test_s010_ac_009_03_latency_over_budget_warns(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with sh_app(tmp_path) as rig, caplog.at_level(logging.INFO):
        FirstResponseRecorder(TenantRegistry([rig.tenant])).record_first_response("sh", "CA9", 1800)

    [warning] = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert "sh" in warning.getMessage() and "CA9" in warning.getMessage()
    assert "first_response_ms=1800" in warning.getMessage()


def test_s010_unknown_tenant_latency_is_logged_not_raised(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with sh_app(tmp_path) as rig, caplog.at_level(logging.WARNING):
        FirstResponseRecorder(TenantRegistry([rig.tenant])).record_first_response("zz", "CA9", 5)

    assert any("zz" in r.getMessage() for r in caplog.records)


def deepseek_over_mock() -> DeepSeekClient:
    replies = iter(
        [
            {"choices": [{"message": {"content": "", "tool_calls": [_wire(FIND)]}}]},
            {"choices": [{"message": {"content": "", "tool_calls": [_wire(BOOK)]}}]},
            {"choices": [{"message": {"content": "Reservado."}}]},
        ]
    )
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=next(replies)))
    config = sh_config()
    assert config.voice is not None and config.voice.selfhosted is not None
    return DeepSeekClient(
        config.voice.selfhosted.llm,
        SECRET_ENV["S010_LLM_API_KEY"],
        httpx.Client(transport=transport),
    )


def _wire(call: ToolCall) -> dict[str, Any]:
    return {
        "id": call.id,
        "type": "function",
        "function": {"name": call.name, "arguments": call.arguments},
    }


def test_s010_ac_009_04_no_secrets_in_logs(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with sh_app(tmp_path) as rig, caplog.at_level(logging.DEBUG):
        run_booked_call(rig, deepseek_over_mock())
        post_end(rig)

    assert caplog.records
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert not [value for value in SECRET_ENV.values() if value in text]
