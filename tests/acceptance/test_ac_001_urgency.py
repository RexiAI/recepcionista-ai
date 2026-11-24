"""Acceptance tests for AC-001-16, AC-001-17, AC-001-18, AC-001-19 — urgency."""

from __future__ import annotations

import pytest

from app.domain.enums import Urgency
from app.domain.urgency import classify_urgency
from tests.support.builders import make_details


@pytest.mark.parametrize(
    "problem",
    [
        "there is an active leak under the sink",
        "the bathroom is flooding",
        "we have no water since this morning",
        "it is very hot in here and we have no AC",
    ],
    ids=["active-leak", "flooding", "no-water", "no-ac-in-heat"],
)
def test_ac_001_16_emergency_keywords_classify_emergency(problem: str) -> None:
    """AC-001-16: emergency keywords classify emergency."""
    classification = classify_urgency(
        make_details(problem_description=problem, urgency=Urgency.SOON)
    )

    assert classification.is_emergency is True


def test_ac_001_17_gas_smell_yields_emergency_plus_a_safety_instruction() -> None:
    """AC-001-17: gas smell yields emergency plus a safety instruction."""
    classification = classify_urgency(
        make_details(
            problem_description="there is a gas smell in the kitchen", urgency=Urgency.QUOTE
        )
    )

    assert classification.is_emergency is True
    instruction = classification.safety_instruction or ""
    assert "leave the house" in instruction.lower()
    assert "911" in instruction
    assert "gas company" in instruction.lower()


@pytest.mark.parametrize("urgency", [Urgency.SOON, Urgency.QUOTE], ids=["soon", "quote"])
def test_ac_001_18_ordinary_problem_is_not_an_emergency(urgency: Urgency) -> None:
    """AC-001-18: ordinary problem is not an emergency."""
    classification = classify_urgency(
        make_details(problem_description="the kitchen faucet is dripping", urgency=urgency)
    )

    assert classification.is_emergency is False
    assert classification.safety_instruction is None


def test_ac_001_19_declared_emergency_now_forces_emergency() -> None:
    """AC-001-19: declared emergency now forces emergency."""
    classification = classify_urgency(
        make_details(
            problem_description="the kitchen faucet is dripping", urgency=Urgency.EMERGENCY_NOW
        )
    )

    assert classification.is_emergency is True
