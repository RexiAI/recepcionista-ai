"""Spec 015 Task 5: no shipped doc records the old barge-in limitation (AC-015-16, AC-015-17)."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUESTA_EN_MARCHA = ROOT / "docs/operations/puesta-en-marcha.md"
VOICE_PAGE = ROOT / "docs/wiki/Flujo-llamada-de-voz-IA.md"
OPERATIONS_PAGE = ROOT / "docs/wiki/Operaciones-y-pruebas-E2E.md"
DOCS = (PUESTA_EN_MARCHA, VOICE_PAGE, OPERATIONS_PAGE)
NEW_BEHAVIOUR = "Barge-in también mientras el LLM piensa"


def read(path: Path) -> str:
    return path.read_text("utf-8")


def limitations(text: str, heading: str) -> str:
    """The text of the limitations section: from its heading to the next ``## `` heading."""
    after = text.split(heading, 1)[1]
    return after.split("\n## ", 1)[0]


def test_s015_ac_015_16_no_doc_records_the_old_limitation() -> None:
    for path in DOCS:
        text = read(path).lower()
        assert "no se envía `clear`" not in text, path
        assert "no interrumpe la respuesta" not in text, path

    sections = (
        limitations(read(PUESTA_EN_MARCHA), "## Limitaciones conocidas de la voz").lower(),
        limitations(read(VOICE_PAGE), "## Limitaciones").lower(),
        limitations(read(OPERATIONS_PAGE), "## Limitaciones conocidas").lower(),
    )
    for section in sections:
        assert "barge-in" not in section or "piensa" not in section


def test_s015_ac_015_17_docs_state_barge_in_covers_generation() -> None:
    for path in (PUESTA_EN_MARCHA, VOICE_PAGE):
        text = read(path)
        assert NEW_BEHAVIOUR in text, path
        assert "se descarta" in text, path
        assert "clear" in text, path

    operations = read(OPERATIONS_PAGE)
    assert "barge-in" not in limitations(operations, "## Limitaciones conocidas").lower()
    assert "la firma de twilio media streams" in operations.lower()
    assert "deepgram/google en vivo" in operations.lower()
    assert "## Cal.com plan gratuito" in operations
