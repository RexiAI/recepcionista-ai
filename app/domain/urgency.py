"""Urgency classification — a pure function over what the call collected."""

from __future__ import annotations

import re

from app.domain.caller import CallerDetails
from app.domain.enums import Urgency
from app.domain.outcomes import Classification

# A gas smell is the one emergency that changes what the caller must do.
SAFETY_INSTRUCTION = (
    "This may be a gas leak. Leave the house now and call 911 or the gas company "
    "from outside before anything else. / Esto puede ser una fuga de gas. Salga de "
    "la casa ahora y llame al 911 o a la compañía de gas desde afuera antes que nada."
)

_GAS_SMELL = re.compile(r"\b(?:gas\s+smell|smell\s+(?:of\s+)?gas)\b")

# Emergency keywords from 10-tasks.md task 7. Word boundaries keep "no account"
# from matching "no AC".
_EMERGENCY_KEYWORDS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bactive\s+leak\b"),
    re.compile(r"\bflooding\b"),
    re.compile(r"\bno\s+water\b"),
    _GAS_SMELL,
)

_NO_AC = re.compile(r"\bno\s+a/?c\b")
_HEAT = re.compile(r"\b(?:heat|hot)\b")


def _normalize(text: str) -> str:
    return " ".join(text.lower().split())


def classify_urgency(details: CallerDetails) -> Classification:
    """Classify a call as emergency or not, with the gas safety instruction attached."""
    problem = _normalize(details.problem_description)
    is_gas = _GAS_SMELL.search(problem) is not None
    keyword_hit = any(pattern.search(problem) is not None for pattern in _EMERGENCY_KEYWORDS)
    no_ac_in_heat = _NO_AC.search(problem) is not None and _HEAT.search(problem) is not None
    declared = details.urgency is Urgency.EMERGENCY_NOW

    return Classification(
        is_emergency=is_gas or keyword_hit or no_ac_in_heat or declared,
        safety_instruction=SAFETY_INSTRUCTION if is_gas else None,
    )
