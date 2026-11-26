"""Acceptance tests for spec 003 AC-003-01 .. AC-003-08 — messaging port."""

from __future__ import annotations

from app.adapters.messaging.in_memory import InMemoryMessagingGateway
from app.domain.messaging import Button, ListRow, MessagingErrorCode
from app.domain.result import Err, Ok

TO = "+13055550120"


def buttons(count: int) -> list[Button]:
    return [Button(id=f"b{i}", title=f"B{i}") for i in range(count)]


def rows(count: int) -> list[ListRow]:
    return [ListRow(id=f"r{i}", title=f"R{i}") for i in range(count)]


def test_ac_003_01_send_text_is_recorded() -> None:
    gateway = InMemoryMessagingGateway()

    result = gateway.send_text(TO, "hola")

    assert result == Ok(None)
    assert [(m.kind, m.to, m.body) for m in gateway.messages] == [("text", TO, "hola")]


def test_ac_003_02_three_buttons_accepted() -> None:
    assert InMemoryMessagingGateway().send_buttons(TO, "pick", buttons(3)) == Ok(None)


def test_ac_003_03_four_buttons_rejected() -> None:
    gateway = InMemoryMessagingGateway()

    result = gateway.send_buttons(TO, "pick", buttons(4))

    assert isinstance(result, Err)
    assert result.error.code is MessagingErrorCode.TOO_MANY_BUTTONS
    assert gateway.messages == []


def test_ac_003_04_zero_buttons_rejected() -> None:
    result = InMemoryMessagingGateway().send_buttons(TO, "pick", [])

    assert isinstance(result, Err)
    assert result.error.code is MessagingErrorCode.NO_BUTTONS


def test_ac_003_05_ten_rows_accepted() -> None:
    assert InMemoryMessagingGateway().send_list(TO, "pick", rows(10)) == Ok(None)


def test_ac_003_06_eleven_rows_rejected() -> None:
    gateway = InMemoryMessagingGateway()

    result = gateway.send_list(TO, "pick", rows(11))

    assert isinstance(result, Err)
    assert result.error.code is MessagingErrorCode.TOO_MANY_ROWS
    assert gateway.messages == []


def test_ac_003_07_zero_rows_rejected() -> None:
    result = InMemoryMessagingGateway().send_list(TO, "pick", [])

    assert isinstance(result, Err)
    assert result.error.code is MessagingErrorCode.NO_ROWS


def test_ac_003_08_template_send_is_recorded() -> None:
    gateway = InMemoryMessagingGateway()

    result = gateway.send_template(TO, "missed_call", {"name": "Ana"})

    assert result == Ok(None)
    assert gateway.messages[0].template_name == "missed_call"
    assert gateway.messages[0].params == {"name": "Ana"}
