"""Acceptance tests for spec 010 AC-002-01 .. AC-002-10 — selfhosted voice schema."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from app.core.tenant_config import TenantConfig
from app.core.tenant_loader import load_tenants
from app.domain.errors import TenantConfigError
from tests.support.selfhosted import SECRET_ENV, clone, sh_data, with_selfhosted


def failed_keys(data: dict[str, Any]) -> set[str]:
    with pytest.raises(ValidationError) as caught:
        TenantConfig.model_validate(data)
    return {".".join(str(part) for part in err["loc"]) for err in caught.value.errors()}


def test_s010_ac_002_01_valid_selfhosted_tenant_accepted() -> None:
    config = TenantConfig.model_validate(sh_data())

    assert config.voice is not None
    assert config.voice.selfhosted is not None
    assert config.voice.selfhosted.first_response_budget_ms == 1500


def test_s010_ac_002_02_selfhosted_without_block_rejected() -> None:
    data = sh_data()
    del data["voice"]["selfhosted"]

    assert "voice.selfhosted" in failed_keys(data)


def test_s010_ac_002_03_block_with_in_memory_rejected() -> None:
    data = sh_data()
    data["voice"]["provider"] = "in_memory"

    assert "voice.selfhosted" in failed_keys(data)


def test_s010_ac_002_04_unsupported_llm_provider_rejected() -> None:
    keys = failed_keys(with_selfhosted("llm.provider", "openai"))

    assert "voice.selfhosted.llm.provider" in keys


def test_s010_ac_002_05_groq_llm_accepted() -> None:
    config = TenantConfig.model_validate(with_selfhosted("llm.provider", "groq"))

    assert config.voice is not None and config.voice.selfhosted is not None
    assert config.voice.selfhosted.llm.provider == "groq"


def test_s010_ac_002_06_zadarma_telephony_rejected() -> None:
    keys = failed_keys(with_selfhosted("telephony.provider", "zadarma"))

    assert "voice.selfhosted.telephony.provider" in keys


def test_s010_ac_002_07_literal_secret_rejected() -> None:
    keys = failed_keys(with_selfhosted("stt.api_key", "abc"))

    assert "voice.selfhosted.stt.api_key" in keys


def test_s010_ac_002_08_missing_tts_language_voice_rejected() -> None:
    keys = failed_keys(with_selfhosted("tts.voices", {"es": "es-ES-Neural2-A"}))

    assert "voice.selfhosted.tts.voices" in keys


def test_s010_ac_002_09_budget_zero_rejected() -> None:
    keys = failed_keys(with_selfhosted("first_response_budget_ms", 0))

    assert "voice.selfhosted.first_response_budget_ms" in keys


def test_s010_ac_002_10_unset_secret_env_var_fails_startup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name, value in SECRET_ENV.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("S010_DEEPSEEK_KEY")
    path = tmp_path / "sh.yml"
    path.write_text(yaml.safe_dump(clone(sh_data())), encoding="utf-8")

    with pytest.raises(TenantConfigError) as caught:
        load_tenants(tmp_path)

    message = str(caught.value)
    assert "sh.yml" in message
    assert "voice.selfhosted.llm.api_key_env" in message
    assert "S010_DEEPSEEK_KEY" in message
    assert "deepseek-secret-value" not in message


def test_s010_ac_002_10b_all_set_loads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in SECRET_ENV.items():
        monkeypatch.setenv(name, value)
    (tmp_path / "sh.yml").write_text(yaml.safe_dump(sh_data()), encoding="utf-8")

    assert set(load_tenants(tmp_path)) == {"sh"}
