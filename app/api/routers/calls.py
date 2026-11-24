"""The per-call flow endpoint the voice agent calls."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import OrchestratorDep
from app.schemas.calls import CallerDetailsIn, CallResultOut

router = APIRouter(prefix="/calls", tags=["calls"])


@router.post("/{call_id}/outcome")
def run_call_flow(
    call_id: str, payload: CallerDetailsIn, orchestrator: OrchestratorDep
) -> CallResultOut:
    """Classify the call, book a slot, notify the owner, and return the outcome."""
    return CallResultOut.from_result(orchestrator.run(call_id, payload.to_domain()))
