"""Acceptance tests for spec 006 AC-002-01 .. AC-002-08 — Meta Cloud API adapter (stubbed HTTP)."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from app.adapters.messaging.meta_cloud import GRAPH_VERSION, MetaCloudMessagingGateway
from app.core.tenant_config import TenantConfig
from app.domain.messaging import Button, ListRow, MessagingErrorCode
from app.domain.result import Err, Ok
from tests.support.whatsapp import wa_data

TO = "+34600000001"
Handler = Callable[[httpx.Request], httpx.Response]


class Wire:
    def __init__(self, handler: Handler) -> None:
        self.requests: list[httpx.Request] = []
        self._handler = handler

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self._handler(request)

    def body(self, index: int = 0) -> dict[str, Any]:
        return json.loads(self.requests[index].content)  # type: ignore[no-any-return]


def gateway(handler: Handler, locale: str = "es-ES") -> tuple[MetaCloudMessagingGateway, Wire]:
    wire = Wire(handler)
    config = TenantConfig.model_validate(wa_data(locale=locale))
    client = httpx.Client(transport=httpx.MockTransport(wire))
    return MetaCloudMessagingGateway(config, "tok", client, sleep=lambda _s: None), wire


def ok(_: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"messages": [{"id": "wamid.1"}]})


def test_ac_002_01_template_request_shape() -> None:
    gw, wire = gateway(ok)

    result = gw.send_template(TO, "missed_call_v1", {"name": "Sol"}, [Button("see_slots", "Ver")])

    request = wire.requests[0]
    assert result == Ok(None)
    assert len(wire.requests) == 1
    assert request.method == "POST"
    assert str(request.url) == f"https://graph.facebook.com/{GRAPH_VERSION}/111/messages"
    assert request.headers["Authorization"] == "Bearer tok"
    body = wire.body()
    assert body["type"] == "template"
    assert body["to"] == "34600000001"
    assert body["template"]["name"] == "missed_call_v1"
    assert body["template"]["language"]["code"] == "es_ES"
    button = body["template"]["components"][-1]
    assert button["sub_type"] == "quick_reply"
    assert button["parameters"] == [{"type": "payload", "payload": "see_slots"}]


def test_ac_002_01b_template_language_follows_locale() -> None:
    gw, wire = gateway(ok, locale="es-MX")

    gw.send_template(TO, "missed_call_v1", {})

    assert wire.body()["template"]["language"]["code"] == "es_MX"


def test_ac_002_02_list_request_shape() -> None:
    gw, wire = gateway(ok)
    rows = [ListRow(f"slot:{i}", f"t{i}", "Ana") for i in range(3)]

    result = gw.send_list(TO, "elige", rows)

    body = wire.body()
    assert result == Ok(None)
    assert body["type"] == "interactive"
    assert body["interactive"]["type"] == "list"
    assert len(body["interactive"]["action"]["sections"][0]["rows"]) == 3


def test_ac_002_03_buttons_request_shape() -> None:
    gw, wire = gateway(ok)

    gw.send_buttons(TO, "ok?", [Button("yes:1", "Sí"), Button("no:1", "No")])

    interactive = wire.body()["interactive"]
    assert interactive["type"] == "button"
    assert len(interactive["action"]["buttons"]) == 2
    assert interactive["action"]["buttons"][0]["reply"] == {"id": "yes:1", "title": "Sí"}


def test_ac_002_03b_text_request_shape() -> None:
    gw, wire = gateway(ok)

    gw.send_text(TO, "hola")

    assert wire.body()["type"] == "text"
    assert wire.body()["text"]["body"] == "hola"


def test_ac_002_04_limits_checked_before_http() -> None:
    gw, wire = gateway(ok)

    result = gw.send_list(TO, "x", [ListRow(str(i), "t") for i in range(11)])

    assert isinstance(result, Err) and result.error.code is MessagingErrorCode.TOO_MANY_ROWS
    assert wire.requests == []


def test_ac_002_05_4xx_not_retried_and_body_not_leaked(caplog: pytest.LogCaptureFixture) -> None:
    gw, wire = gateway(lambda _: httpx.Response(400, text="secret-detail"))

    with caplog.at_level(logging.ERROR):
        result = gw.send_text(TO, "hola")

    assert len(wire.requests) == 1
    assert isinstance(result, Err)
    assert result.error.code is MessagingErrorCode.UPSTREAM_REJECTED
    assert "secret-detail" not in result.error.detail
    assert any("secret-detail" in r.getMessage() for r in caplog.records)
    assert not any("tok" == r.getMessage() for r in caplog.records)


def test_ac_002_06_5xx_retried_three_times() -> None:
    gw, wire = gateway(lambda _: httpx.Response(503))

    result = gw.send_text(TO, "hola")

    assert len(wire.requests) == 3
    assert isinstance(result, Err) and result.error.code is MessagingErrorCode.UPSTREAM_UNAVAILABLE


def test_ac_002_07_recovers_after_transient_5xx() -> None:
    answers = iter([httpx.Response(503), httpx.Response(200, json={})])
    gw, wire = gateway(lambda _: next(answers))

    assert gw.send_text(TO, "hola") == Ok(None)
    assert len(wire.requests) == 2


def test_ac_002_08_timeout() -> None:
    def hang(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    gw, wire = gateway(hang)

    result = gw.send_text(TO, "hola")

    assert len(wire.requests) == 3
    assert isinstance(result, Err) and result.error.code is MessagingErrorCode.UPSTREAM_UNAVAILABLE
