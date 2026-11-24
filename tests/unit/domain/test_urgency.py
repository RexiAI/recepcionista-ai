"""Unit tests for urgency classification boundaries."""

from __future__ import annotations

from app.domain.enums import Urgency
from app.domain.urgency import classify_urgency
from tests.support.builders import make_details


def test_matching_is_case_insensitive() -> None:
    classification = classify_urgency(
        make_details(problem_description="The Basement Is FLOODING", urgency=Urgency.QUOTE)
    )

    assert classification.is_emergency is True


def test_no_ac_without_heat_context_is_not_an_emergency() -> None:
    classification = classify_urgency(
        make_details(
            problem_description="we have no AC and the weather is mild", urgency=Urgency.SOON
        )
    )

    assert classification.is_emergency is False


def test_word_boundaries_prevent_false_positives() -> None:
    classification = classify_urgency(
        make_details(
            problem_description="there is no account created for me", urgency=Urgency.QUOTE
        )
    )

    assert classification.is_emergency is False


def test_non_gas_emergency_has_no_safety_instruction() -> None:
    classification = classify_urgency(
        make_details(problem_description="there is an active leak", urgency=Urgency.SOON)
    )

    assert classification.is_emergency is True
    assert classification.safety_instruction is None


def test_gas_smell_is_emergency_without_a_declared_urgency() -> None:
    classification = classify_urgency(
        make_details(problem_description="I can smell gas", urgency=Urgency.QUOTE)
    )

    assert classification.is_emergency is True


def test_gas_smell_still_carries_the_instruction_when_declared_emergency() -> None:
    classification = classify_urgency(
        make_details(problem_description="gas smell", urgency=Urgency.EMERGENCY_NOW)
    )

    assert classification.is_emergency is True
    assert classification.safety_instruction is not None


def test_normalization_strips_enye_and_collapses_whitespace() -> None:
    from app.domain.urgency import _normalize

    assert _normalize("  SE   INUNDÓ el  baño ") == "se inundo el bano"


def test_heat_word_alone_is_not_an_emergency() -> None:
    classification = classify_urgency(
        make_details(problem_description="hace mucho calor", urgency=Urgency.SOON)
    )

    assert classification.is_emergency is False


def test_bare_fuga_de_agua_is_not_an_emergency() -> None:
    classification = classify_urgency(
        make_details(problem_description="hay una fuga de agua", urgency=Urgency.SOON)
    )

    assert classification.is_emergency is False
