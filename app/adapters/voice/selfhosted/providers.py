"""STT and TTS vendor registries: ``provider name -> pipecat service builder``.

Same shape as ``LlmProviderRegistry``. The tenant YAML names the provider; adding a vendor is
one ``register`` call. Secrets are read here, once, from the env var the tenant config names.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from typing import Generic, TypeVar

from pipecat.processors.frame_processor import FrameProcessor
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.google.tts import GoogleTTSService

from app.core.selfhosted_config import SelfHostedSettings, SttBlock, TtsBlock
from app.core.tenant_config import TenantConfig
from app.domain.errors import TenantConfigError

MULTILINGUAL = "multi"

BlockT = TypeVar("BlockT", SttBlock, TtsBlock)
SttBuilder = Callable[[SttBlock, str], FrameProcessor]
TtsBuilder = Callable[[TtsBlock, str], FrameProcessor]


def selfhosted_settings(config: TenantConfig) -> SelfHostedSettings:
    voice = config.voice
    if voice is None or voice.selfhosted is None:
        raise TenantConfigError(f"tenant {config.tenant_id!r} has no voice.selfhosted block")
    return voice.selfhosted


class _Registry(Generic[BlockT]):
    """``provider name -> builder(block, secret)`` for one role (``stt`` or ``tts``)."""

    def __init__(
        self,
        role: str,
        block_of: Callable[[SelfHostedSettings], BlockT],
        secret_env_of: Callable[[BlockT], str],
    ) -> None:
        self.role = role
        self._block_of: Callable[[SelfHostedSettings], BlockT] = block_of
        self._secret_env_of: Callable[[BlockT], str] = secret_env_of
        self._builders: dict[str, Callable[[BlockT, str], FrameProcessor]] = {}

    def register(self, name: str, builder: Callable[[BlockT, str], FrameProcessor]) -> None:
        if name in self._builders:
            raise ValueError(f"{self.role} provider {name!r} is already registered")
        self._builders[name] = builder

    def is_registered(self, name: str) -> bool:
        return name in self._builders

    def names(self) -> frozenset[str]:
        return frozenset(self._builders)

    def secret_env(self, config: TenantConfig) -> str:
        return self._secret_env_of(self._block_of(selfhosted_settings(config)))

    def build(self, config: TenantConfig) -> FrameProcessor:
        block = self._block_of(selfhosted_settings(config))
        builder = self._builders.get(block.provider)
        if builder is None:
            raise TenantConfigError(
                f"tenant {config.tenant_id!r}: {self.role} provider {block.provider!r} "
                "is not registered"
            )
        env_name = self._secret_env_of(block)
        secret = os.environ.get(env_name)
        if not secret:
            raise TenantConfigError(
                f"tenant {config.tenant_id!r}: voice.selfhosted.{self.role}: "
                f"env var {env_name} is unset or empty"
            )
        return builder(block, secret)


class SttProviderRegistry(_Registry[SttBlock]):
    def __init__(self) -> None:
        super().__init__("stt", lambda s: s.stt, lambda b: b.api_key_env)


class TtsProviderRegistry(_Registry[TtsBlock]):
    def __init__(self) -> None:
        super().__init__("tts", lambda s: s.tts, lambda b: b.credentials_env)


def _deepgram(block: SttBlock, api_key: str) -> FrameProcessor:
    settings = DeepgramSTTService.Settings(model=block.model, language=MULTILINGUAL)
    return DeepgramSTTService(api_key=api_key, settings=settings)


def _google(block: TtsBlock, credentials: str) -> FrameProcessor:
    default_voice = next(iter(block.voices.values()))
    settings = GoogleTTSService.Settings(voice=default_voice)
    return GoogleTTSService(credentials=credentials, settings=settings)


def default_stt_registry() -> SttProviderRegistry:
    registry = SttProviderRegistry()
    registry.register("deepgram", _deepgram)
    return registry


def default_tts_registry() -> TtsProviderRegistry:
    registry = TtsProviderRegistry()
    registry.register("google", _google)
    return registry
