# 015 — Voice barge-in while the LLM is thinking: tasks

Scenarios live in `20-acceptance/`, one file per task, scenario IDs `AC-015-01` .. `AC-015-20`.
New tests use the `test_s015_` prefix and carry the scenario ID in the name
(`test_s015_ac_015_01_completed_turn_commits_reply`), same convention as `test_s011_ac_011_21_...`.

## Context to read before Task 1

- Pipeline (spec 011): `transport.input → VadProcessor → STT → CallProcessor → TTS → OutputTap →
  transport.output` (`app/adapters/voice/selfhosted/media_pipeline.py:110-127`).
- `CallProcessor` (`app/adapters/voice/selfhosted/processors.py`) owns the call's turns.
  `_on_transcript` (lines 121-132) `await`s `_respond`, which runs `CallSession.respond` in a worker
  thread; `_on_speech_start` (lines 108-113) returns early unless `flow.bot_speaking`, so a caller who
  speaks while the reply is being *generated* cancels nothing and the reply is spoken anyway.
- Pipecat **1.17.0** (`pyproject.toml:13`, `uv.lock`). The facts this spec builds on, with the pinned
  source in `.venv/lib/python3.12/site-packages/pipecat/`:
  - A `FrameProcessor` processes non-system frames **one at a time** from a single process queue
    (`processors/frame_processor.py:1380-1395`), so any `await` inside `process_frame` holds every VAD
    and transcript frame queued behind it. That is the whole reason barge-in fails while the LLM is
    thinking — not a missing pipecat feature.
  - `FrameProcessor.broadcast_interruption()` (`frame_processor.py:1048-1053`) resets the process queue
    and broadcasts an `InterruptionFrame` both upstream and downstream. It is safe to call from inside
    `process_frame` (it resets queues; only an *incoming* `InterruptionFrame` cancels the task).
  - `TwilioFrameSerializer` maps an `InterruptionFrame` to `{"event":"clear","streamSid":<sid>}`
    (`serializers/twilio.py:234-237`). Twilio treats a `clear` with an empty playback buffer as a no-op.
  - `TTSService._handle_interruption` drops **interruptible** audio contexts and preserves
    non-interruptible ones (`services/tts_service.py:1548-1573`); `TTSSpeakFrame.interruptible=False`
    preserves synthesis and audio through an interruption (`frames/frames.py:1125-1140`). That is why
    the disclosure survives and a reply does not.
  - Pipecat's `LLMService` can cancel its own generation on `InterruptionFrame`
    (`services/llm_service.py:1174,1289`) — but **we do not use it**. `CallSession` calls our
    `LlmClient` port in `asyncio.to_thread`, so the in-flight HTTP request cannot be recalled. The
    turn must be *ignored*: no retry, no second request for it.
  - `InterimTranscriptionFrame` is a sibling of `TranscriptionFrame` (`frames/frames.py:628,666`), so
    today's `isinstance(frame, TranscriptionFrame)` never sees interim frames.
  - `FrameProcessor.create_task` / `cancel_task` exist and named tasks are tracked; the base
    `cleanup()` cancels only the processor's internal tasks and documents that an override releases
    tasks created with `create_task` (`frame_processor.py:681-695`). `Pipeline.cleanup()` calls every
    processor's `cleanup()` (`pipeline/pipeline.py:181-184`); `PipelineWorker._cleanup` calls it
    (`pipeline/worker.py:1500-1514`).

## Resolved readings

Recorded so the Coder does not have to re-decide them, and so the human can overrule one in review.
No `BLOCKED` line: none of these is a missing requirement.

1. **`clear` is broadcast on every post-disclosure barge-in cancel, even with no audio queued.** The
   informal spec says "a `clear` is sent ... if any audio was already queued". Twilio's `clear` is a
   documented no-op on an empty buffer, pipecat's serializer emits it unconditionally for an
   interruption, and an unconditional clear is what makes the live test `AC-008-31` deterministic.
2. **An abandoned turn keeps the tool exchanges that really happened** (the assistant message carrying
   `tool_calls` plus the `role: tool` results) and drops only the final assistant **text** message that
   was never spoken. Dropping the tool facts would make the next turn re-book a slot the caller already
   confirmed — exactly the conversation-history inconsistency the informal spec forbids.
3. **The in-flight LLM request is not aborted** (impossible through `asyncio.to_thread`, and already
   paid for). "Abandoned" means: its result is never spoken and never committed as the reply, and no
   further `complete` call is issued for that turn.
4. **No new ADR.** Nothing external changes (no dependency, provider, port or boundary).
   `docs/adr/0001-pipecat-voice-pipeline.md:33` keeps its "known gaps at time of writing" sentence:
   it is a historical record, and no test asserts it.

## Task 1 — Turn lifecycle in `CallSession` (history commits only on completion)

Files: `app/services/voice_session.py`.
Scenarios: `20-acceptance/AC-015-turn-lifecycle.md` (`AC-015-01` .. `AC-015-05`).

- `CallSession.respond(text, detected_language=None) -> Utterance` keeps its signature, its voice
  selection and its generic-error behaviour; merged callers
  (`tests/unit/selfhosted/test_s010_session_unit.py`, `tests/acceptance/test_s010_ac_009_end_of_call.py`)
  pass unchanged.
- New turn lifecycle on `CallSession`, with these four methods:
  - `begin_turn(text, detected_language=None) -> Turn` — appends `{"role": "user", "content": text}`
    to the history exactly once and returns a `Turn` value object holding the caller text, the
    detected language tag and an **independent copy** of the history including that user message.
  - `run_turn(turn, cancelled: Callable[[], bool]) -> TurnResult` — runs the existing tool loop
    (`MAX_TOOL_ROUNDS`, same `_converse` semantics) over `turn.messages` and **does not mutate any
    `CallSession` state**, so it is safe to run in a worker thread. It evaluates `cancelled()` before
    each LLM round and stops when it returns True.
  - `commit_turn(turn, result) -> Utterance` — appends every `result.history` message to the session
    history in order, then returns `Utterance(result.text, self.voice_for(turn.language))`.
  - `abandon_turn(turn, result) -> None` — appends `result.history[:-1]` (everything except the final
    assistant text) and returns `None`.
- `TurnResult` is a frozen dataclass with `text: str` (empty when cancelled before any reply),
  `history: tuple[dict[str, Any], ...]` and `cancelled: bool`.
- `respond(text, language)` is exactly `begin_turn` + `run_turn(..., cancelled=lambda: False)` +
  `commit_turn`; for a completed turn it appends the same sequence of `role`/`content` messages
  today's `_converse` appends (assistant with `tool_calls` when there are tool calls, the `role: tool`
  results, then the final assistant text).
- `cancelled()` True before the first round ⇒ zero `LlmClient.complete` calls, `TurnResult("", (), True)`.
  `cancelled()` True between tool rounds ⇒ no further `complete` call, `cancelled=True`, and the
  messages produced so far are in `history` (ending with the last `role: tool` result).
- An `Err` from the LLM still yields the tenant's `generic_error` text as the committed (and spoken)
  reply, exactly as today.
- No module-level or class-level mutable state is added; all state stays per `CallSession` instance.

## Task 2 — Non-blocking turns and barge-in while the reply is being generated

Files: `app/adapters/voice/selfhosted/processors.py` (`CallProcessor`, `CallFlow`, `TurnClock` usage).
Scenarios: `20-acceptance/AC-015-barge-in-thinking.md` (`AC-015-06` .. `AC-015-11`).

- `CallProcessor.process_frame` never awaits `CallSession.run_turn`/`respond`: a `TranscriptionFrame`
  begins the turn, creates the turn task with `self.create_task(...)` (which runs
  `asyncio.to_thread(session.run_turn, turn, cancel_event.is_set)`) and returns. The frame loop stays
  free, so a VAD or interim frame that arrives while the LLM is in flight is processed before the
  reply exists.
- `CallFlow` (or `CallProcessor`) keeps at most one live turn: the `Turn`, the `asyncio.Task`, and a
  `threading.Event` used as the cancellation flag. The handle is cleared when the turn commits or is
  abandoned.
- The turn task, on completion: `commit_turn` + push `TTSUpdateSettingsFrame(delta=TTSSettings(voice=...))`
  and `TTSSpeakFrame(text)` with `interruptible=True` when the cancellation flag is unset; call
  `abandon_turn` and push nothing when it is set.
- Cancel trigger, only when `flow.disclosure_pending` is False and the caller starts speaking while a
  reply is **in flight or being spoken** — i.e. a live turn exists **or** `flow.bot_speaking` is True —
  on any of a `VADUserStartedSpeakingFrame`, an `InterimTranscriptionFrame` with non-empty text, or a
  `TranscriptionFrame`:
  - run only on a transition: skip the whole cancel when the live turn's cancellation event is
    already set and `flow.bot_speaking` is False, so one speech episode sends one `clear`,
  - set the live turn's cancellation event (when a live turn exists),
  - set `flow.bot_speaking = False` and `flow.turn.awaiting_first_audio = False`,
  - reset the `TurnClock` (`speech_end`, `final_transcript`, `reply_text` to `None`),
  - `await self.broadcast_frame(InterruptionFrame)` — this is what puts
    `{"event": "clear", "streamSid": <call streamSid>}` on the wire through `TwilioFrameSerializer`.
    Do **not** use `broadcast_interruption()` here: it also calls `__reset_process_task()`
    (`frame_processor.py:1048-1053`), which would drop this processor's own queued frames — including
    the very `TranscriptionFrame` that must start the next turn. `broadcast_frame`
    (`frame_processor.py:1069-1085`) pushes one `InterruptionFrame` each way and leaves the queue alone;
    every downstream processor runs its own interruption handling when it receives the frame.
- A `TranscriptionFrame` that triggered the cancel also starts the new turn with its text, after the
  cancel work above, so the caller's new utterance is the next turn.
- While `flow.disclosure_pending` is True, VAD start, interim and final frames cause no cancel, no
  `clear`, no `LlmClient.complete` call and no new `TTSSpeakFrame` (`AC-011-14/15/16` keep passing
  unchanged).
- Interim transcripts never start a turn and never call `respond` (`AC-011-20` keeps passing unchanged).
- `flow.languages` still accumulates the language of every final transcript, including one whose turn
  was cancelled, so the end-of-call `detected_languages` is unchanged.
- With no live turn and `flow.bot_speaking` False, caller speech does nothing: no `clear`, no LLM call,
  no `TTSSpeakFrame`.
- Exactly one `clear` per cancel; a repeated VAD start during the same silent episode sends nothing.
- `AC-011-21` (barge-in mid-speech, merged) keeps passing unchanged: one `clear`, zero `media` after
  it, the next transcript produces the next spoken reply.

## Task 3 — Cancellation logging and per-stage latency

Files: `app/adapters/voice/selfhosted/processors.py`.
Scenarios: `20-acceptance/AC-015-cancel-metrics.md` (`AC-015-12` .. `AC-015-13`).

- A cancelled turn emits exactly one `log.info` record whose message starts `turn cancelled` and whose
  `extra={"fields": {...}}` carries `tenant_id` and `call_id` (same field shape as the latency record).
- A turn cancelled before its first audio frame emits **no** `turn latency` record and never calls
  `CallSession.mark_first_audio()` (the `awaiting_first_audio` gate is already cleared at cancel).
- A turn cancelled **after** its first audio frame keeps the single `turn latency` record it already
  emitted and additionally emits the `turn cancelled` record.
- The next turn after a cancel emits its own `turn latency` record with `stt_ms`, `llm_ms`, `tts_ms`
  computed from fresh timestamps — the cancelled turn's `speech_end`/`final_transcript`/`reply_text`
  are cleared at cancel, so nothing leaks into the next turn's `tts_ms`.
- No log record contains a credential or token value (unchanged).

## Task 4 — Turn task lifetime: no orphaned tasks, no swallowed crash

Files: `app/adapters/voice/selfhosted/processors.py`.
Scenarios: `20-acceptance/AC-015-task-lifetime.md` (`AC-015-14` .. `AC-015-15`).

- `CallProcessor.cleanup()` overrides `FrameProcessor.cleanup()`: set the live turn's cancellation
  event, `await self.cancel_task(task)` for a live task (swallowing `asyncio.CancelledError`), clear
  the handle, then `await super().cleanup()`.
- No exception from a turn task escapes: the task coroutine wraps `run_turn` in
  `try/except Exception` and logs `turn failed: tenant=%s call=%s` (the message `_respond` logs today).
  An uncancelled turn then speaks the tenant's generic error, as today; a turn whose cancellation flag
  is already set is abandoned silently (no speech, no commit), so a broken model cannot end the call
  either way.
- After the pipeline is cleaned up no turn task is pending on the loop, and no
  `Task was destroyed but it is pending` / `exception was never retrieved` is logged.
- `media_session.run_media_call` is unchanged: `CallEnd.run` still runs exactly once, in its `finally`,
  after the worker/pipeline finished; usage minutes and the call log still record once per `call_id`.

## Task 5 — Remove the limitation from every shipped doc

Files: `docs/operations/puesta-en-marcha.md`, `docs/wiki/Flujo-llamada-de-voz-IA.md`,
`docs/wiki/Operaciones-y-pruebas-E2E.md`.
Scenarios: `20-acceptance/AC-015-docs.md` (`AC-015-16` .. `AC-015-17`).

- The "Sin barge-in mientras el LLM piensa" entry is removed from
  `puesta-en-marcha.md` §Limitaciones conocidas de la voz, `Flujo-llamada-de-voz-IA.md` §Limitaciones
  and `Operaciones-y-pruebas-E2E.md` §Limitaciones conocidas (spec 011).
- `puesta-en-marcha.md` and `Flujo-llamada-de-voz-IA.md` state the new behaviour with the exact lead-in
  **`Barge-in también mientras el LLM piensa`**, followed by one sentence saying the pending reply is
  discarded and a `clear` is sent to the Twilio stream.
- `Operaciones-y-pruebas-E2E.md` keeps its other items (Twilio Media Streams handshake signature,
  Deepgram/Google live) and renumbers its list without gaps; the Cal.com section is unchanged.
- None of the three files contains the sentence part ``no se envía `clear` `` or `no interrumpe la respuesta`.
- `docs/adr/0001-pipecat-voice-pipeline.md` is untouched. `scripts/publish_wiki.sh --push` is a manual
  post-merge step and is neither run nor automated here.

## Task 6 — Merged tests that recorded the old behaviour (authorised: exactly these three)

Files: `tests/e2e/test_s008_voice.py`, `tests/unit/test_s008_wiki.py`.
Scenarios: `20-acceptance/AC-015-merged-tests.md` (`AC-015-18` .. `AC-015-19`).

1. `tests/e2e/test_s008_voice.py::test_s008_ac_008_31_utterance_during_llm_thinking` — keep the
   function name and the AC-008-31 ID; rewrite the docstring from "known limitation" to the new
   behaviour; assertions become `wire.count("media") > 0`, **`wire.count("clear") >= 1`** (the caller's
   second utterance interrupts the reply being generated), no `ERROR` record, and the existing
   `_transcribe` assertion for the second utterance.
2. `tests/unit/test_s008_wiki.py::test_s008_ac_008_41_operations_covers_env_vars_and_limitations` —
   keep the ID and function name; drop `"barge-in mientras piensa el llm"` from the required phrase
   tuple (keep the other three), and add a substring assertion that the operations page does not
   contain ``no se envía `clear` ``.
3. `tests/unit/test_s008_wiki.py::test_s008_ac_008_43_voice_page_states_the_barge_in_limitation` —
   keep the `test_s008_ac_008_43_` prefix and the ID; rename the suffix to
   `voice_page_states_barge_in_covers_generation`; assert the voice page contains
   `"barge-in también mientras el llm piensa"` (lowercased) **and** that its `## Limitaciones` section
   contains no `"barge-in"`.

No other merged test changes. In particular these must pass **unchanged**:
`tests/acceptance/test_s011_ac_004_disclosure.py` (AC-011-14/15/16),
`tests/acceptance/test_s011_ac_005_turns_bargein.py` (AC-011-17..22),
`tests/unit/selfhosted/test_s011_media_unit.py`, `tests/property/test_s011_voice_media_properties.py`,
every `tests/acceptance/test_s010_ac_*.py` and every `tests/unit/selfhosted/test_s010_*.py`.

## Task 7 — Test harness: hold the LLM in flight

Files: `tests/support/selfhosted.py`, `tests/support/media.py`.
Scenarios: `20-acceptance/AC-015-test-harness.md` (`AC-015-20`).

- `ScriptedLlm` gains an optional keyword `gate: threading.Event | None = None`. `complete()` sets a
  public `started: threading.Event` and, when a gate is given, waits on `gate.wait(timeout)` with a
  bounded timeout so a stuck test fails instead of hanging; the scripted reply is returned afterwards.
  `ScriptedLlm([...])` with no gate behaves exactly as today (immediate return) for every existing
  caller.
- `tests/support/media.py::media_app` gains an optional `llm=` parameter, registered like `stt=`/`tts=`,
  so a test can inject a gated or failing `LlmClient`; `rig.llm` keeps exposing it.
- Additive only: no existing fixture argument, fake or assertion changes meaning.

## Acceptance criteria for the whole spec

- `uv run pytest` (default suite, `-m 'not e2e'`) is green, and `uv run pytest -m e2e` collects the
  rewritten AC-008-31 without import errors (it skips without credentials).
- `scripts/check-scenario-traceability.sh --spec 015-voice-barge-in` passes: every `AC-015-NN` above
  appears in a test name.
- `scripts/check-code-principles.sh` reports no new FAIL; ruff `C90` (max complexity 6) stays clean;
  mypy stays clean without new `# type: ignore` comments.

## Open questions

None blocking. One scope note for the human, not a decision this spec takes: an abandoned turn can
still have executed `book_slot` before the interruption. Its tool exchanges are kept (resolved reading
2), so the next turn knows about the booking, but nothing cancels the calendar event. Rolling that back
would need a calendar-cancel port and is a separate spec.
