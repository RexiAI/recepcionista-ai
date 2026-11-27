"""Acceptance tests for spec 010 AC-001-01 .. AC-001-02 — verified facts in the research doc."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from app.core.tenant_config import TenantConfig

ROOT = Path(__file__).resolve().parents[2]
RESEARCH = ROOT / "docs/research/voz-ia-self-hosted.md"
EXAMPLE = ROOT / "config/tenants/example.yml"
SECTION = "## Verificación spec 010"


def section() -> str:
    text = RESEARCH.read_text(encoding="utf-8")
    assert SECTION in text
    body = text.split(SECTION, 1)[1]
    return body.split("\n## ", 1)[0]


def model_id() -> str:
    match = re.search(r"Modelo DeepSeek:\s*`([^`]+)`", section())
    assert match, "section must state 'Modelo DeepSeek: `<id>`'"
    return match.group(1)


def test_s010_ac_001_01_research_addendum_present() -> None:
    body = section()

    assert model_id()
    assert re.search(r"https://api-docs\.deepseek\.com/\S+", body)
    assert re.search(r"Fecha de verificación del modelo:\s*\d{4}-\d{2}-\d{2}", body)
    p50 = re.search(r"TTFT p50:\s*(\d+) ms", body)
    p95 = re.search(r"TTFT p95:\s*(\d+) ms", body)
    sample = re.search(r"Tamaño de muestra:\s*(\d+)", body)
    assert p50 and p95 and sample and int(sample.group(1)) >= 20
    assert re.search(r"Fecha de medición:\s*\d{4}-\d{2}-\d{2}", body)
    price = re.search(r"Twilio entrante ES:\s*(.+)", body)
    assert price
    assert "NO PUBLICADO" in price.group(1) or re.search(r"\d+[.,]\d+\s*\$/min", price.group(1))
    assert "https://www.twilio.com/" in body


def test_s010_ac_001_02_example_config_uses_the_verified_model_id() -> None:
    data = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))

    config = TenantConfig.model_validate(data)

    assert config.voice is not None and config.voice.selfhosted is not None
    assert config.voice.selfhosted.llm.model == model_id()


def test_s010_ac_001_03_slow_ttft_documents_the_groq_option() -> None:
    p95 = int(re.search(r"TTFT p95:\s*(\d+) ms", section()).group(1))  # type: ignore[union-attr]
    comments = EXAMPLE.read_text(encoding="utf-8")

    assert p95 <= 800 or "groq" in comments
