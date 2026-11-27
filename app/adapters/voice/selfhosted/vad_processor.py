"""Voice activity detection as a pipecat processor: caller audio in, VAD start/stop frames out."""

from __future__ import annotations

from pipecat.audio.vad.vad_analyzer import VADAnalyzer
from pipecat.audio.vad.vad_controller import VADController
from pipecat.frames.frames import (
    Frame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.processors.frame_processor import (
    FrameDirection,
    FrameProcessor,
    FrameProcessorSetup,
)


class VadProcessor(FrameProcessor):
    """Turns caller audio into VAD start/stop frames (broadcast both ways)."""

    def __init__(self, analyzer: VADAnalyzer) -> None:
        super().__init__()
        self._vad = VADController(analyzer)
        self._vad.add_event_handler("on_speech_started", self._started)
        self._vad.add_event_handler("on_speech_stopped", self._stopped)
        self._vad.add_event_handler("on_speech_activity", self._ignore)
        self._vad.add_event_handler("on_push_frame", self._ignore)
        self._vad.add_event_handler("on_broadcast_frame", self._ignore)

    async def setup(self, setup: FrameProcessorSetup) -> None:  # type: ignore[override]
        await super().setup(setup)
        await self._vad.setup(setup)

    async def cleanup(self) -> None:
        await super().cleanup()  # type: ignore[no-untyped-call]
        await self._vad.cleanup()  # type: ignore[no-untyped-call]

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        await self._vad.process_frame(frame)
        await self.push_frame(frame, direction)

    async def _started(self, controller: VADController) -> None:
        await self.broadcast_frame(VADUserStartedSpeakingFrame)

    async def _stopped(self, controller: VADController) -> None:
        await self.broadcast_frame(VADUserStoppedSpeakingFrame)

    async def _ignore(self, controller: VADController, *args: object, **kwargs: object) -> None:
        return None
