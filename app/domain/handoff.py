"""Where the owner answers a handed-off customer, and what coexistence onboarding allows."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

Transport = Literal["coexistence_app", "web_inbox"]


@dataclass(frozen=True)
class OnboardingResult:
    """Outcome of WhatsApp Business app coexistence onboarding; ``error_code`` is Meta's."""

    success: bool
    error_code: str | None = None


@dataclass(frozen=True)
class OnboardingRecord:
    result: OnboardingResult
    recorded_at: datetime


def effective_transport(configured: Transport, onboarding: OnboardingResult | None) -> Transport:
    """Coexistence only when configured *and* onboarding succeeded; anything else is the inbox."""
    if configured == "coexistence_app" and onboarding is not None and onboarding.success:
        return "coexistence_app"
    return "web_inbox"
