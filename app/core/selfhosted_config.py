"""The ``voice.selfhosted`` tenant block: telephony, STT, LLM and TTS vendors by env-var name."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.env_names import EnvName, NonEmpty

TelephonyVendor = Literal["twilio"]
SttVendor = Literal["deepgram"]
LlmVendor = Literal["deepseek", "groq"]
TtsVendor = Literal["google"]
SPOKEN_LANGUAGES = frozenset({"es", "en"})
DEFAULT_FIRST_RESPONSE_BUDGET_MS = 1500


class _Strict(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class TelephonyBlock(_Strict):
    provider: TelephonyVendor
    account_sid_env: EnvName
    auth_token_env: EnvName


class SttBlock(_Strict):
    provider: SttVendor
    model: NonEmpty
    api_key_env: EnvName


class LlmBlock(_Strict):
    provider: LlmVendor
    model: NonEmpty
    api_key_env: EnvName


class TtsBlock(_Strict):
    provider: TtsVendor
    voices: dict[str, NonEmpty]
    credentials_env: EnvName

    @field_validator("voices")
    @classmethod
    def _one_voice_per_language(cls, value: dict[str, str]) -> dict[str, str]:
        if set(value) != SPOKEN_LANGUAGES:
            raise ValueError("voices must have exactly the keys 'en' and 'es'")
        return value


class SelfHostedSettings(_Strict):
    telephony: TelephonyBlock
    stt: SttBlock
    llm: LlmBlock
    tts: TtsBlock
    first_response_budget_ms: Annotated[int, Field(ge=1)] = DEFAULT_FIRST_RESPONSE_BUDGET_MS
