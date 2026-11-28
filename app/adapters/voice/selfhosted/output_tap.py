"""After TTS: spots the first audio frame of a reply and reports its per-stage latency."""

from __future__ import annotations

import logging

from pipecat.frames.frames import Frame, TTSAudioRawFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

from app.adapters.voice.selfhosted.flow import CallFlow
from app.services.voice_session import CallSession

log = logging.getLogger(__name__)


class OutputTap(FrameProcessor):
    """After TTS: spots the first audio frame of a reply and reports its latency."""

    def __init__(self, session: CallSession, flow: CallFlow) -> None:
        super().__init__()
        self._session = session
        self._flow = flow

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, TTSAudioRawFrame) and self._flow.turn.awaiting_first_audio:
            self._first_audio()
        await self.push_frame(frame, direction)

    def _first_audio(self) -> None:
        flow = self._flow
        flow.turn.awaiting_first_audio = False
        stages = flow.turn.stage_ms(flow.clock())
        flow.turn.speech_end = None
        self._session.mark_first_audio()
        if stages is None:
            return
        fields = {**stages, "tenant_id": flow.tenant_id, "call_id": flow.call_id}
        log.info(
            "turn latency: tenant=%s call=%s stt_ms=%d llm_ms=%d tts_ms=%d",
            flow.tenant_id,
            flow.call_id,
            stages["stt_ms"],
            stages["llm_ms"],
            stages["tts_ms"],
            extra={"fields": fields},
        )
