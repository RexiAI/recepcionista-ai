"""Conversation LLM clients (OpenAI-compatible chat completions) and the registry that picks one."""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping, Sequence
from typing import Any

import httpx

from app.core.selfhosted_config import LlmBlock
from app.core.tenant_config import TenantConfig
from app.domain.booking_tools import TOOL_DEFINITIONS
from app.domain.errors import TenantConfigError
from app.domain.llm import LlmError, LlmErrorKind, LlmReply, ToolCall
from app.domain.ports import LlmClient, LlmResult
from app.domain.result import Err, Ok

REQUEST_TIMEOUT_SECONDS = 10.0
MAX_REPLY_TOKENS = 200


class _ChatCompletionsClient:
    """Shared OpenAI-compatible client; subclasses add their provider's own request fields."""

    url: str = ""

    def __init__(self, settings: LlmBlock, api_key: str, http: httpx.Client | None = None) -> None:
        self._settings = settings
        self._api_key = api_key
        self._http = http or httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS)

    def extra_fields(self) -> dict[str, Any]:
        return {}

    def build_request(self, messages: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
        return {
            "model": self._settings.model,
            "messages": list(messages),
            "tools": list(TOOL_DEFINITIONS),
            "max_tokens": MAX_REPLY_TOKENS,
            **self.extra_fields(),
        }

    def complete(self, messages: Sequence[Mapping[str, Any]]) -> LlmResult:
        try:
            response = self._http.post(
                self.url,
                json=self.build_request(messages),
                headers={"Authorization": f"Bearer {self._api_key}"},
            )
            response.raise_for_status()
            return _parse_reply(response.json())
        except httpx.HTTPError as exc:
            return Err(LlmError(LlmErrorKind.UNAVAILABLE, type(exc).__name__))
        except ValueError:
            return Err(LlmError(LlmErrorKind.BAD_RESPONSE, "response is not JSON"))


def _parse_reply(body: Any) -> LlmResult:
    try:
        message = body["choices"][0]["message"]
        calls = tuple(
            ToolCall(c["id"], c["function"]["name"], c["function"]["arguments"])
            for c in message.get("tool_calls") or []
        )
        return Ok(LlmReply(message.get("content") or "", calls))
    except (KeyError, IndexError, TypeError, AttributeError):
        return Err(LlmError(LlmErrorKind.BAD_RESPONSE, "unexpected response shape"))


class DeepSeekClient(_ChatCompletionsClient):
    """DeepSeek: thinking is switched off explicitly, since it is on by default."""

    url = "https://api.deepseek.com/chat/completions"

    def extra_fields(self) -> dict[str, Any]:
        return {"thinking": {"type": "disabled"}}


class GroqClient(_ChatCompletionsClient):
    """Groq: the fast-inference fallback when DeepSeek's time-to-first-token is too slow."""

    url = "https://api.groq.com/openai/v1/chat/completions"


LlmBuilder = Callable[[LlmBlock, str], LlmClient]


class LlmProviderRegistry:
    """``provider name -> client builder``; the tenant YAML picks the name."""

    def __init__(self) -> None:
        self._builders: dict[str, LlmBuilder] = {}

    def register(self, name: str, builder: LlmBuilder) -> None:
        if name in self._builders:
            raise ValueError(f"llm provider {name!r} is already registered")
        self._builders[name] = builder

    def is_registered(self, name: str) -> bool:
        return name in self._builders

    def build(self, config: TenantConfig) -> LlmClient:
        settings = config.voice.selfhosted.llm if config.voice and config.voice.selfhosted else None
        builder = self._builders.get(settings.provider) if settings else None
        if settings is None or builder is None:
            raise TenantConfigError(f"tenant {config.tenant_id!r}: no llm provider configured")
        key = os.environ.get(settings.api_key_env)
        if not key:
            raise TenantConfigError(
                f"tenant {config.tenant_id!r}: voice.selfhosted.llm.api_key_env: "
                f"env var {settings.api_key_env} is unset or empty"
            )
        return builder(settings, key)


def default_llm_registry() -> LlmProviderRegistry:
    registry = LlmProviderRegistry()
    registry.register("deepseek", lambda settings, key: DeepSeekClient(settings, key))
    registry.register("groq", lambda settings, key: GroqClient(settings, key))
    return registry
