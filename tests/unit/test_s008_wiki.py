"""Spec 008 Task 9: the Spanish wiki sources, checked mechanically."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WIKI = ROOT / "docs/wiki"
PAGES = (
    "Home.md _Sidebar.md Flujo-llamada-perdida-WhatsApp.md Flujo-WhatsApp-entrante.md "
    "Flujo-reserva-calendario.md Flujo-llamada-de-voz-IA.md Pagina-de-administracion.md "
    "Configuracion-tenant.md Puesta-en-marcha.md Operaciones-y-pruebas-E2E.md"
).split()
ENV_CONTRACT = (
    "RECEPTIONIST_TELEPHONY_ACCOUNT_SID RECEPTIONIST_TELEPHONY_AUTH_TOKEN RECEPTIONIST_STT_API_KEY "
    "RECEPTIONIST_TTS_CREDENTIALS RECEPTIONIST_LLM_API_KEY RECEPTIONIST_MESSAGING_APP_SECRET "
    "RECEPTIONIST_MESSAGING_ACCESS_TOKEN RECEPTIONIST_CALENDAR_API_KEY "
    "RECEPTIONIST_CALENDAR_API_KEY_SECONDARY E2E_RECIPIENT_PHONE E2E_MESSAGING_PHONE_NUMBER_ID "
    "E2E_MESSAGING_FOLLOWUP_TEMPLATE E2E_CALCOM_EVENT_TYPE_ID E2E_CALENDLY_EVENT_TYPE_URI "
    "E2E_TELEPHONY_FROM_NUMBER E2E_VOICE_NUMBER E2E_PUBLIC_BASE_URL E2E_REQUIRED"
).split()
MERMAID = re.compile(r"```mermaid\n(.*?)```", re.DOTALL)
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def read(name: str) -> str:
    return (WIKI / name).read_text("utf-8")


def flows() -> list[Path]:
    return sorted(WIKI.glob("Flujo-*.md"))


def test_s008_ac_008_38_required_pages_exist() -> None:
    assert [name for name in PAGES if not (WIKI / name).is_file()] == []


def test_s008_ac_008_39_each_flow_has_a_sequence_diagram() -> None:
    assert len(flows()) == 4
    for page in flows():
        blocks = MERMAID.findall(page.read_text("utf-8"))
        assert any(b.lstrip().startswith("sequenceDiagram") for b in blocks), page.name


def test_s008_ac_008_40_configuration_covers_every_top_level_key() -> None:
    keys = yaml.safe_load((ROOT / "config/tenants/example.yml").read_text("utf-8"))
    text = read("Configuracion-tenant.md")
    assert [k for k in keys if f"`{k}`" not in text] == []


def test_s008_ac_008_41_operations_covers_env_vars_and_limitations() -> None:
    text = read("Operaciones-y-pruebas-E2E.md")
    assert [n for n in ENV_CONTRACT if n not in text] == []
    assert "uv run pytest -m e2e" in text
    lowered = text.lower()
    for phrase in (
        "la firma de twilio media streams",
        "deepgram/google en vivo",
        "cal.com plan gratuito",
    ):
        assert phrase in lowered, phrase
    assert "no se envía `clear`" not in lowered


def test_s008_ac_008_42_internal_links_resolve() -> None:
    broken = []
    for page in WIKI.glob("*.md"):
        for target in LINK.findall(page.read_text("utf-8")):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            name = target.split("#")[0]
            name = name if name.endswith(".md") else f"{name}.md"
            if not (WIKI / name).is_file():
                broken.append((page.name, target))
    assert broken == []


def test_s008_ac_008_43_voice_page_states_barge_in_covers_generation() -> None:
    text = read("Flujo-llamada-de-voz-IA.md")
    assert "barge-in también mientras el llm piensa" in text.lower()
    section = text.split("## Limitaciones", 1)
    assert len(section) == 2
    assert "barge-in" not in section[1].lower()


def test_s008_ac_008_48_publication_documented_and_not_automated() -> None:
    assert "scripts/publish_wiki.sh" in (ROOT / "README.md").read_text("utf-8")
    assert "scripts/publish_wiki.sh" in read("Operaciones-y-pruebas-E2E.md")
    workflows = (ROOT / ".github/workflows").glob("*")
    assert [w.name for w in workflows if "publish_wiki" in w.read_text("utf-8")] == []
