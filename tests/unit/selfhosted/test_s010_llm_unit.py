"""Unit tests for spec 010 Task 4 — the chat-completions clients and the registry."""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from app.adapters.voice.selfhosted.llm import DeepSeekClient, GroqClient, default_llm_registry
from app.domain.errors import TenantConfigError
from app.domain.llm import LlmErrorKind
from app.domain.result import Err, Ok
from tests.support.selfhosted import secret_env, sh_config


def client_over(handler: Any, cls: type[DeepSeekClient] = DeepSeekClient) -> DeepSeekClient:
    config = sh_config()
    assert config.voice is not None and config.voice.selfhosted is not None
    http = httpx.Client(transport=httpx.MockTransport(handler))
    return cls(config.voice.selfhosted.llm, "k", http)


def test_s010_complete_parses_text_and_tool_calls() -> None:
    body = {
        "choices": [
            {
                "message": {
                    "content": None,
                    "tool_calls": [
                        {"id": "c1", "function": {"name": "find_slots", "arguments": "{}"}}
                    ],
                }
            }
        ]
    }
    client = client_over(lambda request: httpx.Response(200, json=body))

    result = client.complete([{"role": "user", "content": "hola"}])

    assert isinstance(result, Ok)
    assert result.value.text == ""
    assert [c.name for c in result.value.tool_calls] == ["find_slots"]


def test_s010_complete_sends_bearer_key_and_request_body() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"choices": [{"message": {"content": "hola"}}]})

    client_over(handler).complete([{"role": "user", "content": "hi"}])

    assert seen[0].headers["authorization"] == "Bearer k"
    assert seen[0].url.host == "api.deepseek.com"


def test_s010_http_failure_is_an_unavailable_error_not_an_exception() -> None:
    result = client_over(lambda request: httpx.Response(500)).complete([])

    assert isinstance(result, Err) and result.error.kind is LlmErrorKind.UNAVAILABLE


def test_s010_non_json_body_is_a_bad_response() -> None:
    result = client_over(lambda request: httpx.Response(200, content=b"nope")).complete([])

    assert isinstance(result, Err) and result.error.kind is LlmErrorKind.BAD_RESPONSE


@pytest.mark.parametrize("body", [{}, {"choices": []}, {"choices": [{"message": 3}]}])
def test_s010_unexpected_shape_is_a_bad_response(body: dict[str, Any]) -> None:
    result = client_over(lambda request: httpx.Response(200, json=body)).complete([])

    assert isinstance(result, Err) and result.error.kind is LlmErrorKind.BAD_RESPONSE


def test_s010_groq_posts_to_groq() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"choices": [{"message": {"content": "x"}}]})

    client_over(handler, GroqClient).complete([])  # type: ignore[arg-type]

    assert seen[0].url.host == "api.groq.com"


def test_s010_unset_llm_key_env_is_a_config_error() -> None:
    with pytest.raises(TenantConfigError) as caught:
        default_llm_registry().build(sh_config())

    assert "S010_DEEPSEEK_KEY" in str(caught.value)


def test_s010_tenant_without_selfhosted_block_has_no_llm() -> None:
    from tests.support.builders import make_tenant

    with secret_env(), pytest.raises(TenantConfigError):
        default_llm_registry().build(make_tenant())
