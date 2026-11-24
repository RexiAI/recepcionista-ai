"""Acceptance tests for AC-002-01 to AC-002-25, AC-002-35 to AC-002-38 — urgency."""

from __future__ import annotations

import pytest

from app.domain.enums import Language, Urgency
from app.domain.urgency import SAFETY_INSTRUCTION, classify_urgency
from tests.support.builders import make_details


def classify(problem: str, urgency: Urgency = Urgency.SOON, **overrides: object):  # type: ignore[no-untyped-def]
    return classify_urgency(make_details(problem_description=problem, urgency=urgency, **overrides))


@pytest.mark.parametrize(
    ("number", "problem"),
    [
        pytest.param(1, "hay una inundacion en el sotano", id="ac-002-01"),
        pytest.param(2, "INUNDACIÓN EN LA COCINA", id="ac-002-02"),
        pytest.param(3, "se esta saliendo el agua del calentador", id="ac-002-03"),
        pytest.param(15, "tengo una fuga activa bajo el lavabo", id="ac-002-15"),
        pytest.param(16, "el baño se inundó", id="ac-002-16"),
        pytest.param(17, "el sotano esta inundado", id="ac-002-17"),
        pytest.param(18, "estamos sin agua desde ayer", id="ac-002-18"),
        pytest.param(19, "no hay agua en toda la casa", id="ac-002-19"),
        pytest.param(20, "no tengo aire y hace mucho calor", id="ac-002-20"),
        pytest.param(21, "sin aire acondicionado, la casa esta caliente", id="ac-002-21"),
        pytest.param(22, "no AC and hace calor", id="ac-002-22"),
    ],
)
def test_ac_002_normalization_and_spanish_keywords_are_emergencies(
    number: int, problem: str
) -> None:
    """AC-002-01/02/03/15..22: matching is accent/case-insensitive and bilingual."""
    classification = classify(problem)

    assert classification.is_emergency is True, number
    assert classification.safety_instruction is None, number


@pytest.mark.parametrize(
    ("number", "problem"),
    [
        pytest.param(4, "huele a gas en la casa", id="ac-002-04"),
        pytest.param(5, "hay olor a gas en el patio", id="ac-002-05"),
        pytest.param(6, "creo que hay una fuga de gas", id="ac-002-06"),
        pytest.param(7, "escape de gas en la estufa", id="ac-002-07"),
        pytest.param(8, "I think there is a gas leak", id="ac-002-08"),
        pytest.param(9, "the kitchen smells like gas", id="ac-002-09"),
        pytest.param(10, "I smell gas near the furnace", id="ac-002-10"),
        pytest.param(11, "the stove is leaking gas", id="ac-002-11"),
    ],
)
def test_ac_002_gas_phrases_yield_the_safety_instruction(number: int, problem: str) -> None:
    """AC-002-04..11: bilingual gas phrases yield emergency plus the instruction."""
    classification = classify(problem)

    assert classification.is_emergency is True, number
    assert classification.safety_instruction == SAFETY_INSTRUCTION, number


def test_ac_002_12_declared_language_does_not_gate_detection() -> None:
    """AC-002-12: declared language does not gate detection."""
    classification = classify("huele a gas en la casa", preferred_language=Language.EN)

    assert classification.is_emergency is True
    assert classification.safety_instruction == SAFETY_INSTRUCTION


@pytest.mark.parametrize(
    "problem",
    ["question about my gas bill", "derrame gasolina en el garaje"],
    ids=["ac-002-13-gas-bill", "ac-002-14-gasolina"],
)
def test_ac_002_13_14_gas_near_misses_are_not_emergencies(problem: str) -> None:
    """AC-002-13 and AC-002-14: near misses do not match."""
    classification = classify(problem, Urgency.QUOTE)

    assert classification.is_emergency is False
    assert classification.safety_instruction is None


@pytest.mark.parametrize(
    "problem",
    ["sin aire acondicionado en la oficina", "estoy sin cuenta y hace calor"],
    ids=["ac-002-23-no-heat", "ac-002-24-sin-cuenta"],
)
def test_ac_002_23_24_non_emergencies(problem: str) -> None:
    """AC-002-23 and AC-002-24: no-AC without heat and "sin cuenta" are not emergencies."""
    assert classify(problem).is_emergency is False


def test_ac_002_25_declared_emergency_now_still_wins() -> None:
    """AC-002-25: declared EMERGENCY_NOW still wins."""
    classification = classify("revisión del calentador", Urgency.EMERGENCY_NOW)

    assert classification.is_emergency is True
    assert classification.safety_instruction is None


def test_ac_002_35_flag_true_with_no_gas_words_triggers_instruction() -> None:
    """AC-002-35: flag true with no gas words triggers emergency and instruction."""
    classification = classify(
        "the furnace is making a weird noise", Urgency.QUOTE, gas_leak_suspected=True
    )

    assert classification.is_emergency is True
    assert classification.safety_instruction == SAFETY_INSTRUCTION


def test_ac_002_36_flag_true_regardless_of_declared_language() -> None:
    """AC-002-36: flag true regardless of declared language."""
    classification = classify(
        "algo raro en la cocina",
        Urgency.SOON,
        gas_leak_suspected=True,
        preferred_language=Language.EN,
    )

    assert classification.is_emergency is True
    assert classification.safety_instruction == SAFETY_INSTRUCTION


def test_ac_002_37_flag_false_falls_back_to_keyword_backstop() -> None:
    """AC-002-37: flag false still falls back to the keyword backstop."""
    classification = classify("huele a gas en la casa", gas_leak_suspected=False)

    assert classification.is_emergency is True
    assert classification.safety_instruction == SAFETY_INSTRUCTION


def test_ac_002_38_flag_false_and_no_keywords_is_not_an_emergency() -> None:
    """AC-002-38: flag false and no keywords is not an emergency."""
    classification = classify("question about my gas bill", Urgency.QUOTE, gas_leak_suspected=False)

    assert classification.is_emergency is False
    assert classification.safety_instruction is None
