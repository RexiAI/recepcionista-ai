"""How collected details are rendered — one field set, two sinks.

The calendar event body and the owner SMS show the same collected fields, so
they share one renderer: the field set changes in one place or not at all.
"""

from __future__ import annotations

from app.domain.caller import CallerDetails


def render_details_lines(details: CallerDetails) -> list[str]:
    """The collected fields, one ``Label: value`` line each."""
    return [
        f"Name: {details.name}",
        f"Phone: {details.callback_phone}",
        f"Address: {details.service_address}",
        f"Problem: {details.problem_description}",
        f"Urgency: {details.urgency.value}",
        f"Language: {details.preferred_language.value}",
    ]


def render_event_description(details: CallerDetails) -> str:
    """The calendar event body carrying every collected field."""
    return "\n".join(render_details_lines(details))
