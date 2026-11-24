"""In-flight call state, joined with the vendor's report at end of call.

The voice agent's tool calls produce a ``CallResult`` mid-call; the vendor's
end-of-call webhook arrives later with only the call id. This store is the join
between the two. Process-local on purpose: the demo is single-process and the
result is only needed for the seconds between the two events.
"""

from __future__ import annotations

from app.domain.outcomes import CallResult


class InMemoryCallSessionStore:
    """Call results keyed by the vendor's call id."""

    def __init__(self) -> None:
        self._results: dict[str, CallResult] = {}

    def save(self, call_id: str, result: CallResult) -> None:
        self._results[call_id] = result

    def get(self, call_id: str) -> CallResult | None:
        return self._results.get(call_id)
