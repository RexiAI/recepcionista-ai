"""Spec 015 Task 6: the merged tests that recorded the old behaviour now assert the new one.

AC-015-18 and AC-015-19 only authorise these edits, so the check is on their source: the
scenario IDs are kept and the assertions describe what the system does now.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
E2E_VOICE = ROOT / "tests/e2e/test_s008_voice.py"
WIKI_TESTS = ROOT / "tests/unit/test_s008_wiki.py"
AC_008_31 = "test_s008_ac_008_31_utterance_during_llm_thinking"
AC_008_41 = "test_s008_ac_008_41_operations_covers_env_vars_and_limitations"
AC_008_43 = re.compile(r"def (test_s008_ac_008_43_\w+)\(")


def body(path: Path, name: str) -> str:
    """The source of one top-level function, without the functions that follow it."""
    text = path.read_text("utf-8")
    start = text.index(f"def {name}(")
    rest = text[start:]
    end = rest.find("\ndef ", 1)
    return rest if end == -1 else rest[:end]


def test_s015_ac_015_18_live_test_asserts_the_clear() -> None:
    source = body(E2E_VOICE, AC_008_31)

    assert 'wire.count("clear") >= 1' in source
    assert 'wire.count("media") > 0' in source
    assert "logging.ERROR" in source
    assert "_transcribe(pcm, rate)" in source
    assert "known limitation" not in source.lower()
    assert "test_s008_ac_008_31_utterance_during_llm_thinking" in E2E_VOICE.read_text("utf-8")


def test_s015_ac_015_19_wiki_tests_assert_the_new_documentation() -> None:
    text = WIKI_TESTS.read_text("utf-8")
    operations = body(WIKI_TESTS, AC_008_41)
    [voice_name] = AC_008_43.findall(text)
    voice = body(WIKI_TESTS, voice_name)

    assert "barge-in mientras piensa el llm" not in text.lower()
    assert "barge-in" not in operations.lower().split("for phrase in (", 1)[1].split(")", 1)[0]
    assert "no se envía `clear`" in operations
    assert "barge-in también mientras el llm piensa" in voice
    assert '"barge-in" not in section[1].lower()' in voice
