"""The owner SMS text — one pure mapper from a call result to the message body."""

from __future__ import annotations

from app.domain.enums import CallOutcome
from app.domain.outcomes import CallResult
from app.domain.rendering import render_details_lines

BOOKED_TIME_FORMAT = "%Y-%m-%d %H:%M"

# The literal the owner sees when nothing could be booked (10-tasks.md task 11).
NOT_BOOKED_MARKER = "NOT BOOKED - call back"


def compose_owner_summary(result: CallResult) -> str:
    """Render the owner-facing summary for one call."""
    lines = ["Receptionist summary", *render_details_lines(result.details), _booking_line(result)]
    if result.safety_instruction is not None:
        lines.append(f"SAFETY: {result.safety_instruction}")
    return "\n".join(lines)


def _booking_line(result: CallResult) -> str:
    if result.status is CallOutcome.BOOKED and result.slot is not None:
        return f"Booked: {result.slot.start.strftime(BOOKED_TIME_FORMAT)}"
    return f"Status: {NOT_BOOKED_MARKER}"
