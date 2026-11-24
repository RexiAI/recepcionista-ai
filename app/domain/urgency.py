"""Urgency classification — a pure function over what the call collected."""

from __future__ import annotations

import re
import unicodedata

from app.domain.caller import CallerDetails
from app.domain.enums import Urgency
from app.domain.outcomes import Classification

# A gas smell is the one emergency that changes what the caller must do.
SAFETY_INSTRUCTION = (
    "This may be a gas leak. Leave the house now and call 911 or the gas company "
    "from outside before anything else. / Esto puede ser una fuga de gas. Salga de "
    "la casa ahora y llame al 911 o a la compañía de gas desde afuera antes que nada."
)

# Keyword backstop, all in normalized form (lowercase, no diacritics). This is the
# single home of every phrase; the structured gas_leak_suspected flag is the primary layer.
_GAS_SMELL_PHRASES = frozenset(
    {
        "gas smell",
        "smell gas",
        "smell of gas",
        "gas leak",
        "smells like gas",
        "leaking gas",
        "huele a gas",
        "olor a gas",
        "fuga de gas",
        "escape de gas",
    }
)
_EMERGENCY_PHRASES = frozenset(
    {
        "active leak",
        "fuga activa",
        "se esta saliendo el agua",
        "flooding",
        "inundacion",
        "se inundo",
        "inundado",
        "no water",
        "sin agua",
        "no hay agua",
    }
)
_NO_AC_PHRASES = frozenset({"no ac", "no a/c", "no tengo aire", "sin aire acondicionado"})
_HEAT_WORDS = frozenset({"heat", "hot", "calor", "caliente"})


def _any_phrase(phrases: frozenset[str]) -> re.Pattern[str]:
    alternatives = "|".join(re.escape(phrase).replace(r"\ ", r"\s+") for phrase in sorted(phrases))
    return re.compile(rf"\b(?:{alternatives})\b")


_GAS_SMELL = _any_phrase(_GAS_SMELL_PHRASES)
_EMERGENCY = _any_phrase(_EMERGENCY_PHRASES)
_NO_AC = _any_phrase(_NO_AC_PHRASES)
_HEAT = _any_phrase(_HEAT_WORDS)


def _normalize(text: str) -> str:
    """Lowercase, collapse whitespace, and strip diacritics (NFKD, combining marks dropped)."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    stripped = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(stripped.split())


def classify_urgency(details: CallerDetails) -> Classification:
    """Classify a call as emergency or not, with the gas safety instruction attached."""
    problem = _normalize(details.problem_description)
    is_gas = details.gas_leak_suspected is True or _GAS_SMELL.search(problem) is not None
    keyword_hit = _EMERGENCY.search(problem) is not None
    no_ac_in_heat = _NO_AC.search(problem) is not None and _HEAT.search(problem) is not None
    declared = details.urgency is Urgency.EMERGENCY_NOW

    return Classification(
        is_emergency=is_gas or keyword_hit or no_ac_in_heat or declared,
        safety_instruction=SAFETY_INSTRUCTION if is_gas else None,
    )
