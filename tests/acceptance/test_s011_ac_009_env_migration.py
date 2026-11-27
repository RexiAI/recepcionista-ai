"""Spec 011 Task 9: role-based, vendor-neutral env var names for the selfhosted voice block."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from app.adapters.voice.selfhosted.llm import GroqClient, default_llm_registry
from app.core.tenant_config import TenantConfig
from tests.support.selfhosted import sh_data

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "config/tenants/example.yml"
_VENDOR = r"[A-Z0-9_]*(?:DEEPGRAM|DEEPSEEK|GOOGLE|GROQ|TWILIO)_[A-Z0-9_]*"
# In Python only quoted literals are env names; bare identifiers (constants) are not.
PY_LITERAL = re.compile(rf"[\"']({_VENDOR})[\"']")
YAML_TOKEN = re.compile(_VENDOR)


def _selfhosted() -> dict[str, Any]:
    data = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    block: dict[str, Any] = data["voice"]["selfhosted"]
    return block


def test_s011_ac_011_40_example_config_uses_role_based_env_names() -> None:
    block = _selfhosted()
    assert block["telephony"]["account_sid_env"] == "RECEPTIONIST_TELEPHONY_ACCOUNT_SID"
    assert block["telephony"]["auth_token_env"] == "RECEPTIONIST_TELEPHONY_AUTH_TOKEN"
    assert block["stt"]["api_key_env"] == "RECEPTIONIST_STT_API_KEY"
    assert block["llm"]["api_key_env"] == "RECEPTIONIST_LLM_API_KEY"
    assert block["tts"]["credentials_env"] == "RECEPTIONIST_TTS_CREDENTIALS"


def _voice_files() -> list[Path]:
    files = list((ROOT / "config/tenants").glob("*.yml"))
    files.append(ROOT / "tests/support/selfhosted.py")
    files += (ROOT / "tests").rglob("test_s010_*.py")
    return files


def test_s011_ac_011_41_no_vendor_named_voice_env_refs_remain() -> None:
    found = {
        f"{path.relative_to(ROOT)}: {name}"
        for path in _voice_files()
        for name in (PY_LITERAL if path.suffix == ".py" else YAML_TOKEN).findall(
            path.read_text(encoding="utf-8")
        )
    }
    assert found == set()


def test_s011_ac_011_42_swapping_llm_provider_is_a_yaml_change_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    data = sh_data()
    llm = data["voice"]["selfhosted"]["llm"]
    llm.update(provider="groq", api_key_env="RECEPTIONIST_LLM_API_KEY")
    monkeypatch.setenv("RECEPTIONIST_LLM_API_KEY", "k-llm")
    config = TenantConfig.model_validate(data)
    client = default_llm_registry().build(config)
    assert isinstance(client, GroqClient)
    assert client._api_key == "k-llm"  # noqa: SLF001
