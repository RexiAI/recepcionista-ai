"""Acceptance tests for spec 010 AC-004-01 .. AC-004-02 — swappable LLM provider."""

from __future__ import annotations

import pytest

from app.adapters.voice.selfhosted.llm import (
    DeepSeekClient,
    GroqClient,
    default_llm_registry,
)
from tests.support.selfhosted import secret_env, sh_config, with_selfhosted

MESSAGES = [{"role": "user", "content": "hola"}]


def tool_names(request: dict[str, object]) -> set[str]:
    tools = request["tools"]
    assert isinstance(tools, list)
    return {tool["function"]["name"] for tool in tools}


def test_s010_ac_004_01_deepseek_selected_from_yaml() -> None:
    with secret_env():
        client = default_llm_registry().build(sh_config())

    request = client.build_request(MESSAGES)
    assert isinstance(client, DeepSeekClient)
    assert request["model"] == "deepseek-flash"
    assert request["thinking"] == {"type": "disabled"}
    assert tool_names(request) == {"find_slots", "book_slot"}


def test_s010_ac_004_02_groq_selected_from_yaml() -> None:
    with secret_env():
        client = default_llm_registry().build(sh_config(**with_selfhosted_llm("groq")))

    request = client.build_request(MESSAGES)
    assert isinstance(client, GroqClient)
    assert tool_names(request) == {"find_slots", "book_slot"}
    assert "thinking" not in request


def with_selfhosted_llm(provider: str) -> dict[str, object]:
    data = with_selfhosted("llm.provider", provider)
    data["voice"]["selfhosted"]["llm"]["api_key_env"] = "S010_LLM_FALLBACK_API_KEY"
    data["voice"]["selfhosted"]["llm"]["model"] = "llama-3.3-70b-versatile"
    return {"voice": data["voice"]}


def test_s010_ac_004_03_no_provider_branching_in_selection() -> None:
    registry = default_llm_registry()

    assert registry.is_registered("deepseek") and registry.is_registered("groq")
    with pytest.raises(ValueError):
        registry.register("deepseek", lambda settings, key: DeepSeekClient(settings, key))
