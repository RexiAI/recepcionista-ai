# 015-voice-barge-in

> Spec pipeline archive. Original source: `specs/015-voice-barge-in/` (deleted by this script).
> Archived: 2026-11-28

## Original ask

# 015 — Voice barge-in while the LLM is thinking

Spec 011 left a known limitation (docs/operations/puesta-en-marcha.md
"Sin barge-in mientras el LLM piensa"; docs/wiki/Flujo-llamada-de-voz-IA.md;
AC-008 voice limitation test): if the caller speaks while the LLM is still
generating the reply, nothing is interrupted — the pending reply is spoken
anyway, and no `clear` is sent to the telephony media stream.

Wanted behavior:

- When the caller starts speaking (VAD / interim transcript) while a reply
  is being generated (LLM in flight) or spoken, the pending reply is
  cancelled: the in-flight LLM request is abandoned/ignored, no stale audio
  is played, and a `clear` is sent to the media stream if any audio was
  already queued.
- The caller's new utterance is then handled as the next turn, with the
  conversation history consistent (the abandoned reply is not recorded as
  said; the caller's interrupted turn and new turn are both kept).
- The opening disclosure stays non-interruptible (legal requirement from
  spec 010/011).
- Per-stage latency metrics keep working; a cancelled turn is logged as
  cancelled, not as a slow turn.
- No extra LLM cost beyond what was already requested; no orphaned tasks.

Update docs (puesta-en-marcha, wiki voice pages, E2E limitations page) to
remove the limitation, and change the spec-008 test that records the old
behavior — that is a merged-test change and is authorized here: it must now
assert the new behavior (stricter), keeping its scenario ID. Republish the
wiki is a manual step (scripts/publish_wiki.sh --push) after merge.

Cannot be verified live yet (no Twilio/Deepgram/Google credentials): test
with the existing fake transport/pipeline harness from specs 010/011.

## Tasks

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

## Acceptance scenarios

## AC-015-01 — A completed turn appends its reply to the history
## AC-015-02 — An abandoned turn does not record the reply that was never said
## AC-015-03 — An abandoned turn keeps the tool exchanges that happened
## AC-015-04 — A cancelled turn issues no further LLM request
## AC-015-05 — An LLM failure still becomes the generic error
## AC-015-06 — Caller speech while the reply is being generated cancels it
## AC-015-07 — The new utterance becomes the next turn after a cancel
## AC-015-08 — An interim transcript cancels a reply being generated
## AC-015-09 — A final transcript cancels the reply being generated and starts the new turn
## AC-015-10 — The disclosure stays non-interruptible
## AC-015-11 — Caller speech with nothing in flight does nothing
## AC-015-12 — A cancelled turn is logged as cancelled, not as a slow turn
## AC-015-13 — A turn interrupted while speaking keeps its latency record
## AC-015-14 — A call that ends while a reply is generating ends cleanly
## AC-015-15 — A turn that raises does not escape its task
## AC-015-16 — No shipped doc records the old limitation
## AC-015-17 — The docs state that barge-in covers generation
## AC-015-18 — The spec-008 live test asserts the clear
## AC-015-19 — The spec-008 wiki tests assert the new documentation
## AC-015-20 — The scripted LLM can be held in flight

## Verification

# 015 — Voice barge-in: independent verification

Attempt: **1, phase 1**. This is the first full run of stage 4 for this spec (no prior
`25-verification.md` existed), so nothing here is a scoped re-check of an earlier attempt. The
`test-suite` gate was executed twice on an *identical* worktree to classify one failure. The tree was
not modified between the two runs: the fingerprint recorded after the gate is the same
(`17ed9978…dc9e`) for both, and the only writes made in between were to evidence paths the
fingerprint deliberately excludes (`25-verification.md`, `runs.jsonl`).

## Verdict

**FAIL** — failing gate IDs: **`unaccounted`**, **`test-suite`** (run 1).

1. **`unaccounted`** — `CallProcessor._start_turn` → `_stop_in_flight` → `_stop` force-cancels the
   in-flight turn task (`await self.cancel_task(live.task)`), so a replaced turn never reaches
   `_settle` and `CallSession.abandon_turn` never runs for it. The tool exchanges that really
   happened are then dropped from the conversation history. `10-tasks.md` Task 1 and Resolved
   reading 2 require the opposite ("An abandoned turn keeps the tool exchanges that really
   happened ... Dropping the tool facts would make the next turn re-book a slot the caller already
   confirmed"). Reproduced, not theoretical — see §Evidence: unaccounted behaviour. No task,
   scenario or `45-decisions.md` entry authorises the force-cancel of a *replaced* turn.
2. **`test-suite`** — run 1 exited 1 (`1 failed, 1053 passed, 1 skipped, 28 deselected`). The
   failure is `tests/acceptance/test_s011_ac_008_e2e_hygiene.py::test_s011_ac_011_35_missing_credentials_skip_with_reason`,
   a file this diff does not touch: its nested `pytest tests/e2e` run let the live-server readiness
   poll (30 s) expire while uvicorn was importing under concurrent load from another worktree's test run, so 3
   `live_server` fixtures errored. The identical tree re-ran green (see the re-run block). Recorded
   as a red gate run plus a pre-existing flaky harness, not as a defect in this change.

> **Superseded by `# Attempt 2` below.** This attempt-1 section is kept verbatim as history;
> its evidence headings carry `(attempt 1)` so the audit gate reads the current attempt's blocks.

### Mandatory checks requested by the orchestrator

| # | Check | Result |
|---|---|---|
| 1 | All 20 `AC-015-NN` carry `test_s015_` tests | PASS — 20/20 traced (`test_s015_ac_015_01_*` … `test_s015_ac_015_20_*`), traceability exit 0 |
| 2 | `tests/` diff vs `origin/main` is only the 3 authorised merged-test changes | PASS — exactly AC-008-31, AC-008-41, AC-008-43; the AC-008-43 rename is authorised verbatim by `10-tasks.md` Task 6 item 3 |
| 3 | spec-011 voice tests (AC-011-14..31) pass unchanged; `processors.py` re-export keeps their imports working | PASS — no `test_s011_*` file in the diff; 37 tests green; `TurnClock` is imported from `processors` by two spec-011 test files and resolves |
| 4 | Disclosure still non-interruptible | PASS — `AC-015-10` test asserts zero `clear`, zero LLM calls and `(DISCLOSURE_ES, ES_VOICE, False)` as the only TTS call |
| 5 | `app/` diff carries no behaviour change outside the barge-in scope | **FAIL (in-scope defect)** — the split (`flow.py`, `output_tap.py`, `voice_turns.py`) is behaviour-preserving except the force-cancel path above; every hunk is classified below |
| 6 | `test_s015_*` async tests re-run 10× for flakiness | PASS — 250/250 green (25 tests × 10 iterations) |

## Evidence: scenario traceability (attempt 1)

command: .standards/scripts/check-scenario-traceability.sh --spec 015-voice-barge-in --json
exit: 0
at: 2026-11-28T12:59:55Z

```
{
  "checks": [1, 2],
  "passes": ["AC-015-01 — traced to a test", "AC-015-02 — traced to a test", "AC-015-03 — traced to a test", "AC-015-04 — traced to a test", "AC-015-05 — traced to a test", "AC-015-06 — traced to a test", "AC-015-07 — traced to a test", "AC-015-08 — traced to a test", "AC-015-09 — traced to a test", "AC-015-10 — traced to a test", "AC-015-11 — traced to a test", "AC-015-12 — traced to a test", "AC-015-13 — traced to a test", "AC-015-14 — traced to a test", "AC-015-15 — traced to a test", "AC-015-16 — traced to a test", "AC-015-17 — traced to a test", "AC-015-18 — traced to a test", "AC-015-19 — traced to a test", "AC-015-20 — traced to a test"],
  "fails": []
}
```

Every one of the 20 scenario IDs carries a `test_s015_ac_015_NN_*` test; the extra tests
(`test_s015_cancel_before_the_first_round_makes_no_request`,
`test_s015_committed_turn_keeps_the_tool_exchanges_in_order`,
`test_s015_history_holds_exactly_the_turns_that_happened`,
`test_s015_media_app_registers_the_injected_llm`,
`test_s015_scripted_llm_without_a_gate_returns_immediately`) and the Hypothesis property test cite
AC-015-02/03 in their module docstring and add coverage without inventing scenario IDs.

## Evidence: full test suite (attempt 1)

command: .standards/scripts/agent-test-summary.sh --run /tmp/opencode/pipeline/015-voice-barge-in-verifier-full-test-suite.log -- uv run pytest
exit: 1
at: 2026-11-28T13:00:01Z
Test-run hash: 17ed9978f555835c04a8928846624c2ce130f6e3cd836ed164b3b1a39e88dc9e

```
E       AssertionError: EEEsssssssssssssss..ssssssss                                             [100%]
E         E       TimeoutError: http://127.0.0.1:40891/health did not answer 200 within 30.0s
E         E       TimeoutError: http://127.0.0.1:40891/health did not answer 200 within 30.0s
E         E       TimeoutError: http://127.0.0.1:40891/health did not answer 200 within 30.0s
tests/acceptance/test_s011_ac_008_e2e_hygiene.py:26: AssertionError
FAILED tests/acceptance/test_s011_ac_008_e2e_hygiene.py::test_s011_ac_011_35_missing_credentials_skip_with_reason
SUMMARY: mode=run exit=1 signal=6 log_lines=226 log=/tmp/opencode/pipeline/015-voice-barge-in-verifier-full-test-suite.log
```

Run 1 totals: `1 failed, 1053 passed, 1 skipped, 28 deselected in 526.27s (0:08:46)`.
full log: §Raw log: full test suite

### Re-run of the same gate on the identical tree

command: .standards/scripts/agent-test-summary.sh --run /tmp/opencode/pipeline/015-voice-barge-in-verifier-full-test-suite-rerun.log -- uv run pytest
exit: 0
at: 2026-11-28T13:17:02Z
Test-run hash: 17ed9978f555835c04a8928846624c2ce130f6e3cd836ed164b3b1a39e88dc9e

```
1054 passed, 1 skipped, 28 deselected in 434.38s (0:07:14)
SUMMARY: mode=run exit=0 signal=0 log_lines=16 log=/tmp/opencode/pipeline/015-voice-barge-in-verifier-full-test-suite-rerun.log
```

The pre-run and post-run hashes are identical (`17ed9978…dc9e`), so this is the same tree and the
same code as run 1 — the failure did not reproduce. Classification: the red run was a pre-existing
flaky harness (`tests/e2e/harness.py` `wait_ready` with a 30 s deadline; the nested uvicorn import
exceeded it under concurrent load on the host — another worktree's full pytest run was active, load average 3.2 on 12 cores), in a file this diff does
not touch. It is recorded as this gate's run-1 result, not hidden: no test was edited, skipped,
xfailed or re-run "until green" — the one re-execution is on an unchanged tree and both outcomes are
above.
full log: §Raw log: full test suite (re-run)

## Evidence: complexity gate (attempt 1)

command: uv run ruff check --select C90 app tests
exit: 0
at: 2026-11-28T13:10:00Z

```
All checks passed!
```

The project's real linter is ruff with `C90` selected and `mccabe.max-complexity = 6`
(`pyproject.toml:69-77`); the same command over the whole tree (`uv run ruff check .`) also exited
0 (`All checks passed!`), as did `uv run ruff format --check .` (`363 files already formatted`).

## Evidence: design-principles gate (attempt 1)

command: .standards/scripts/check-code-principles.sh -BaseRef origin/main --json
exit: 0
at: 2026-11-28T13:09:47Z

```
{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [{ "message": "Possible duplication (2x identical 4-line block, first at ./app/adapters/voice/selfhosted/output_tap.py:19): super().__init__() /self._session = session /self._flow = flow /def __init__(self, session: CallSession, flow: CallFlow) -> None:", "file": "./app/adapters/voice/selfhosted/output_tap.py", "line": "19" }, { "message": "LSP: 7 isinstance checks in one file (python) — ./app/adapters/voice/selfhosted/processors.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "" }, { "message": "Naming: more than three parameters (CallSession) (./app/adapters/voice/selfhosted/media_pipeline.py:96)", "file": "./app/adapters/voice/selfhosted/media_pipeline.py", "line": "96" }, { "message": "Naming: noise word in type name (CallProcessor) (./app/adapters/voice/selfhosted/processors.py:52)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "52" }, { "message": "Naming: more than three parameters (_speak) (./app/adapters/voice/selfhosted/processors.py:189)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "189" }]
}
```

0 FAIL. The five WARNs above are the complete warn list for this change, all advisory, and all
reproduce shapes that existed before the diff (the moved `OutputTap.__init__`, the
`CallProcessor` type name, and `_speak`'s signature).

## Evidence: design-principles gate (whole tree, informational)

command: .standards/scripts/check-code-principles.sh --json
exit: 0
at: 2026-11-28T13:09:34Z

```
{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [ ... 90 entries, excerpt below ... ]
}
```

`"fails": []` verbatim; the 90 WARN entries are the whole tree's pre-existing findings in files this
diff does not touch (e.g. `./app/services/whatsapp_booking.py:50`, `./app/services/booking_tools.py:107`,
`./app/core/tenant_config.py:255`, `./app/adapters/messaging/meta_inbound.py:25`,
`./session-start-check.sh:25`, `./scripts/backup-sqlite.sh:6`). Per ADR 0006 D6 Python findings are
warn-only and never change the exit status. Excerpted under audit-contract §Evidence block format
("a representative excerpt for very long output"); the change-scoped block above carries this
diff's complete warn list verbatim.

## Evidence: scenario-to-behavior spot check (attempt 1)

command: uv run pytest tests/unit/selfhosted/test_s015_turn_lifecycle.py::test_s015_ac_015_02_abandoned_turn_records_no_reply tests/unit/selfhosted/test_s015_turn_lifecycle.py::test_s015_ac_015_03_abandoned_turn_keeps_its_tool_exchanges tests/acceptance/test_s015_ac_006_bargein_generation.py::test_s015_ac_015_10_disclosure_is_still_not_interruptible -v
exit: 0
at: 2026-11-28T13:16:50Z

```
============================== 3 passed in 0.79s ==============================
```

Three scenarios drawn at random from `20-acceptance/`, assertions read against their
Given/When/Then:

- **AC-015-02** (`test_s015_ac_015_02_abandoned_turn_records_no_reply`) — Given a begun-and-run
  first turn, When abandoned and a second turn completes, Then the second request is *system,
  "quiero cita", "el martes"* with no assistant message for the first turn, and the second reply
  follows. Test asserts exactly `[("system",…), ("user","quiero cita"), ("user","el martes")]` and
  `[("assistant","El martes a las 10."), ("user","gracias")]` on the following request. Matches.
- **AC-015-03** (`test_s015_ac_015_03_abandoned_turn_keeps_its_tool_exchanges`) — Given a
  `find_slots` first round and a cancellation predicate True from round two, Then one `complete` for
  that turn, history keeps `assistant[tool_calls]` + `role: tool` and gains no final assistant text,
  and the next request carries the exchange. Test asserts roles `[system, user, assistant, tool, user]`,
  `tool_call_id == "t1"` and `[m["content"] for m in assistants] == [""]`. Matches.
- **AC-015-10** (`test_s015_ac_015_10_disclosure_is_still_not_interruptible`) — Given the disclosure
  still playing, When VAD start + interim + final arrive, Then no `clear`, no LLM call, and the only
  TTS call is the disclosure with `interruptible=False`. Test asserts `wire.count("clear") == 0`,
  `rig.llm.seen == []`, `rig.tts.calls == [(DISCLOSURE_ES, ES_VOICE, False)]`. Matches.

## Evidence: merged-test diff authorisation

command: git diff origin/main -- tests/e2e/test_s008_voice.py tests/unit/test_s008_wiki.py
exit: 0
at: 2026-11-28T13:25:56Z

Changed test paths vs `origin/main` (`git diff --stat origin/main -- tests/` plus untracked):
`tests/e2e/test_s008_voice.py`, `tests/unit/test_s008_wiki.py`, `tests/support/media.py`,
`tests/support/selfhosted.py`, and 8 new untracked `tests/**/test_s015_*.py` files.

- **AC-008-31** — docstring rewritten, `assert wire.count("clear") >= 1` added, media/ERROR/`_transcribe`
  assertions kept, ID and function name kept. Authorised by Task 6 item 1.
- **AC-008-41** — `"barge-in mientras piensa el llm"` dropped from the phrase tuple, the other three
  kept, `assert "no se envía \`clear\`" not in lowered` added. Authorised by Task 6 item 2.
- **AC-008-43** — renamed `..._voice_page_states_the_barge_in_limitation` →
  `..._voice_page_states_barge_in_covers_generation` (prefix and AC-008-43 ID kept), asserts the page
  contains `"barge-in también mientras el llm piensa"` and that `## Limitaciones` contains no
  `"barge-in"`. **The rename is within authorisation**: `10-tasks.md` Task 6 item 3 states verbatim
  "keep the `test_s008_ac_008_43_` prefix and the ID; rename the suffix to
  `voice_page_states_barge_in_covers_generation`". `45-decisions.md:39-41` records the same rename.
- `tests/support/media.py`, `tests/support/selfhosted.py` — Task 7 harness only (optional `llm=`,
  `gate=`/`started`, bounded `GATE_TIMEOUT_SECONDS`); additive, no existing fixture argument or fake
  changed meaning.
- No other merged test file has any hunk: `tests/acceptance/test_s011_*`,
  `tests/unit/selfhosted/test_s011_*`, `tests/unit/selfhosted/test_s010_*`,
  `tests/acceptance/test_s010_*`, `tests/property/test_s011_*` are absent from the diff
  (`git diff --name-only origin/main -- tests/ | grep s011` → exit 1, no match).

## Evidence: spec-011 voice regression

command: uv run pytest tests/acceptance/test_s011_ac_004_disclosure.py tests/acceptance/test_s011_ac_005_turns_bargein.py tests/acceptance/test_s011_ac_006_latency.py tests/acceptance/test_s011_ac_007_end_of_call.py tests/unit/selfhosted/test_s011_media_unit.py tests/property/test_s011_voice_media_properties.py -q
exit: 0
at: 2026-11-28T13:10:36Z

```
.....................................                                    [100%]
```

37 tests, none skipped or failed. The files are byte-identical to `origin/main` (absent from the
diff). The re-export keeps their imports resolving:
`tests/property/test_s011_voice_media_properties.py:13` and
`tests/unit/selfhosted/test_s011_media_unit.py:11` both do
`from app.adapters.voice.selfhosted.processors import TurnClock`, and
`processors.py:49` still exports it (`__all__ = ["CallProcessor", "TurnClock", "generic_error_for"]`).

## Evidence: e2e suite without credentials

command: uv run pytest -m e2e -q --junitxml=/tmp/opencode/pipeline/e2e.xml
exit: 0
at: 2026-11-28T13:11:37Z

```
tests=28 failures=0 errors=0 skipped=23
ac_008_31: ['test_s008_ac_008_31_utterance_during_llm_thinking']
```

The rewritten AC-008-31 collects and skips with a reason (missing credentials) — 5 passed, 23
skipped, 0 failed, matching `10-tasks.md` §Acceptance criteria for the whole spec.

## Evidence: s015 async flake re-run (10×)

command: for i in 1..10: uv run pytest tests/acceptance/test_s015_ac_006_bargein_generation.py tests/acceptance/test_s015_ac_007_cancel_metrics.py tests/acceptance/test_s015_ac_008_task_lifetime.py tests/unit/selfhosted/test_s015_turn_lifecycle.py tests/unit/test_s015_docs.py tests/unit/test_s015_harness.py tests/unit/test_s015_merged_tests.py tests/property/test_s015_turn_lifecycle_properties.py -q --junitxml=/tmp/opencode/pipeline/s015-$i.xml
exit: 0
at: 2026-11-28T13:11:48Z

```
iter 1: tests=25 failures=0 errors=0 skipped=0 exit=0
iter 2: tests=25 failures=0 errors=0 skipped=0 exit=0
iter 3: tests=25 failures=0 errors=0 skipped=0 exit=0
iter 4: tests=25 failures=0 errors=0 skipped=0 exit=0
iter 5: tests=25 failures=0 errors=0 skipped=0 exit=0
iter 6: tests=25 failures=0 errors=0 skipped=0 exit=0
iter 7: tests=25 failures=0 errors=0 skipped=0 exit=0
iter 8: tests=25 failures=0 errors=0 skipped=0 exit=0
iter 9: tests=25 failures=0 errors=0 skipped=0 exit=0
iter 10: tests=25 failures=0 errors=0 skipped=0 exit=0
TOTAL: tests=250 failing=0 skipped=0
```

250/250 green. The Coder's claim was "260/260": the tree carries 25 `test_s015_*` test functions
(20 scenario tests, 4 extra unit tests and 1 Hypothesis property test), so ten iterations is 250,
not 260. The 10-count difference is a counting discrepancy in the claim, not a missing test — every
`test_s015_*` function in the tree was collected and passed in each iteration.

## Evidence: mypy --strict (claimed check, re-run)

command: uv run mypy --strict app tests
exit: 0
at: 2026-11-28T13:10:02Z

```
Success: no issues found in 314 source files
```

No new `# type: ignore` comment is added by the diff; one is removed
(`processors.py`, the old `broadcast_interruption()  # type: ignore[no-untyped-call]`).

## Evidence: bandit (claimed check, re-run)

command: uv run bandit -r app/ -q
exit: 0
at: 2026-11-28T13:10:02Z

```
(no output; exit 0)
```

## Evidence: unaccounted behaviour

command: uv run python /tmp/opencode/pipeline/scratch_015_tool_history.py
exit: 0
at: 2026-11-28T13:25:56Z

```
CALL 1 in asyncio_0 roles=['system', 'user']
CALL 2 in asyncio_0 roles=['system', 'user', 'assistant', 'tool']
CALL 3 in asyncio_1 roles=['system', 'user', 'user']
roles: ['system', 'user', 'user']
tool messages kept: 0
LOST
```

Findings and classification of every `app/` hunk:

**F1 — `unaccounted` (blocking).** Reproduced with the real pipeline and the Task 7 harness: turn 1
runs a `find_slots` round, its second model request is held in flight (the confirmation it is about
to compose), the caller's VAD start + final transcript arrive, and the turn is replaced. `CALL 2`'s
prompt shows the tool exchange exists (`system, user, assistant, tool`); `CALL 3`'s prompt — the next
turn — shows `system, user, user`: the `assistant[tool_calls]` message and its `role: tool` result
are gone. Cause: `processors.py:134-153` (`_start_turn` → `_stop_in_flight` → `_stop` →
`await self.cancel_task(live.task)`) cancels the task that awaits `asyncio.to_thread(run_turn, …)`,
so `_settle` never runs and `abandon_turn` is never called; the worker thread finishes and its
`TurnResult` is discarded. Nothing in `10-tasks.md` (Task 1, Task 2, Task 4), in `20-acceptance/`,
or in `45-decisions.md` authorises force-cancelling a *replaced* turn; only `cleanup()` (Task 4) is
required to cancel a live task. With a slow model (the case this spec exists for) the transcript
usually wins this race, and the next turn then re-books a slot the caller already confirmed —
exactly the inconsistency Resolved reading 2 forbids. It is also timing-dependent: when `_settle`
wins, AC-015-07's path correctly keeps the exchange, so the same call sequence produces different
histories.

Hunk classification (`git diff origin/main -- app/`, plus the three new modules):

- `app/services/voice_session.py` — Task 1: `begin_turn`/`run_turn`/`commit_turn`/`abandon_turn`,
  `respond` as begin+run+commit, `_system_prompt`/`_assistant_message`/`_converse`/`_run_tools`
  moved to `voice_turns.py` (`system_prompt`, `TurnEngine`), `_report_latency` inlined into
  `finish`. Behaviour-preserving: the message sequence, the fallback line, the `Err` warning and the
  `None`-LLM fallback are unchanged, and `finish` still reports only when `_first_response_ms` is set.
  One shape deviation from Task 1's literal text: `TurnResult.history` excludes the final assistant
  message and a new `reply_message` field carries it, so `abandon_turn` appends all of `history`
  instead of `history[:-1]`. Net session history is identical on the completion/abandon paths the
  scenarios cover; recorded so the human can accept or reject the alternative representation.
- `app/adapters/voice/selfhosted/processors.py` — Task 2 (interim/final/VAD cancel via `_interrupt`,
  `broadcast_frame(InterruptionFrame)` instead of `broadcast_interruption()`, one live turn, turn
  task, settlement), Task 3 (`turn cancelled` record, `TurnClock` reset), Task 4 (`cleanup`
  override, `try/except Exception` + `turn failed`, `cancel_task`). The `_start_turn` →
  `_stop_in_flight` force-cancel of a replaced turn is the unaccounted hunk (F1). `_observe`'s
  `elif` → `if` is safe (frame types are mutually exclusive). Disclosure stays non-interruptible
  (`disclosure_pending` gate + `interruptible=False` on the opening).
- `app/adapters/voice/selfhosted/flow.py` (new) — `TurnClock`, `CallFlow` (+ `generic_error` field),
  `LiveTurn`, `reply_at_risk`, `was_cancelled`, `generic_error_for`; moved code, plus the transition
  predicate the task asks for.
- `app/adapters/voice/selfhosted/output_tap.py` (new) — `OutputTap` moved verbatim (same first-audio
  detection, same `turn latency` record).
- `app/services/voice_turns.py` (new) — `Turn`, `TurnResult`, `TurnEngine`, `system_prompt`,
  `MAX_TOOL_ROUNDS`; moved logic from Task 1.
- `app/adapters/voice/selfhosted/media_pipeline.py` — Task 2 wiring: imports moved to the new
  modules, `CallFlow` built with `generic_error`, `build_pipeline(services, transport)` loses `ctx`
  (it was only used for the config/voice the flow now carries). Internal function; no test or doc
  references its old signature (`build_call_services` keeps its signature and its spec-011 test
  still passes).
- `app/adapters/voice/selfhosted/media_session.py` — the one call site updated for `build_pipeline`.
- `docs/operations/puesta-en-marcha.md`, `docs/wiki/Flujo-llamada-de-voz-IA.md`,
  `docs/wiki/Operaciones-y-pruebas-E2E.md` — Task 5 exactly: limitation entry removed from all three,
  the exact lead-in `Barge-in también mientras el LLM piensa` + one sentence in the two pages,
  operations list renumbered without gaps, Cal.com section unchanged, no `no se envía \`clear\`` or
  `no interrumpe la respuesta` left (`grep` exit 1). `docs/adr/0001-pipecat-voice-pipeline.md`
  untouched.

## Known limitation (to carry into `30-report.md`)

An abandoned turn can still have executed `book_slot` before the interruption, and nothing cancels
that calendar event (`10-tasks.md` §Open questions). F1 widens it: because such a turn's tool
exchanges are dropped from the history, the *next* turn does not know the slot was booked either, so
it may offer and book it again while the calendar already holds the event. Both halves are out of
this spec's scope (they need a calendar-cancel port); they are recorded here, not fixed.

## Gate summary

| Gate ID | Command | Exit | Result |
|---|---|---|---|
| `traceability` | `check-scenario-traceability.sh --spec 015-voice-barge-in --json` | 0 | PASS |
| `test-suite` | `agent-test-summary.sh --run … -- uv run pytest` | 1 | FAIL (run 1) — pre-existing e2e-hygiene flake, re-ran green on the identical tree |
| `complexity` | `uv run ruff check --select C90 app tests` | 0 | PASS |
| `design-principles` | `check-code-principles.sh -BaseRef origin/main --json` | 0 | PASS (0 FAIL, 5 WARN recorded) |
| `spot-check` | 3 random scenarios re-run + assertions read | 0 | PASS |
| `unaccounted` | scratch pipeline probe | 0 | **FAIL** — force-cancelled replaced turn drops its tool exchanges |

**Failing gate IDs: `unaccounted`, `test-suite`.** The pipeline stops here; the fix for `unaccounted`
belongs to the Coder (it is a behaviour defect, not structure), and the `test-suite` failure needs
either a re-run on a quiet host or a bounded readiness deadline in `tests/e2e/harness.py` — not a
change to this diff.

## Raw log: full test suite

command: .standards/scripts/agent-test-summary.sh --run /tmp/opencode/pipeline/015-voice-barge-in-verifier-full-test-suite.log -- uv run pytest
exit: 1
at: 2026-11-28T13:00:01Z

........................................................................ [  6%]
........................................................................ [ 13%]
........................................................................ [ 20%]
........................................................................ [ 27%]
........................................................................ [ 34%]
........................................................................ [ 40%]
........................................................................ [ 47%]
........................................................................ [ 54%]
................................................................F....... [ 61%]
........................................................................ [ 68%]
........................................................................ [ 75%]
........................................................................ [ 81%]
........................................................................ [ 88%]
...................s.................................................... [ 95%]
...............................................                          [100%]
=================================== FAILURES ===================================
___________ test_s011_ac_011_35_missing_credentials_skip_with_reason ___________

    def test_s011_ac_011_35_missing_credentials_skip_with_reason() -> None:
        env = {k: v for k, v in os.environ.items() if not k.startswith("RECEPTIONIST_")}
        run = subprocess.run(  # noqa: S603 - fixed argv, no shell
            [sys.executable, "-m", "pytest", str(E2E), "-m", "e2e", "-rs", "-p", "no:cacheprovider"],
            capture_output=True,
            text=True,
            env=env,
            cwd=ROOT,
            check=False,
        )
>       assert run.returncode == 0, run.stdout + run.stderr
E       AssertionError: EEEsssssssssssssss..ssssssss                                             [100%]
E         ==================================== ERRORS ====================================
E         _______ ERROR at setup of test_s008_ac_008_26_login_with_right_password ________
E         
E         tmp_path_factory = TempPathFactory(_given_basetemp=None, _trace=<pluggy._tracing.TagTracerSub object at 0x7d06eb6751c0>, _basetemp=PosixPath('/tmp/pytest-of-dbueno/pytest-358'), _retention_count=3, _retention_policy='all')
E         
E             @pytest.fixture(scope="session")
E             def live_server(tmp_path_factory: pytest.TempPathFactory) -> Iterator[LiveServer]:
E                 """uvicorn on a free port with its own tmp DB and tenants dir, ready once /health is 200."""
E                 tmp = tmp_path_factory.mktemp("live")
E                 password, secret = secrets.token_urlsafe(12), secrets.token_urlsafe(24)
E                 data = base_tenant(ADMIN_TENANT, admin={"password_hash_env": ADMIN_HASH_VAR})
E                 tenant_file = write_tenant(tmp / "tenants", data)
E                 port = free_port()
E                 env = server_env(
E                     tmp,
E                     {
E                         ADMIN_HASH_VAR: PasswordHasher().hash(password),
E                         "RECEPTIONIST_ADMIN_SESSION_SECRET": secret,
E                     },
E                 )
E                 base = f"http://{LOCALHOST}:{port}"
E         >       with launch(uvicorn_command(port), env, f"{base}/health", tmp / "server.log"):
E         
E         tests/e2e/conftest.py:61: 
E         _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
E         /usr/lib/python3.12/contextlib.py:137: in __enter__
E             return next(self.gen)
E                    ^^^^^^^^^^^^^^
E         tests/e2e/harness.py:142: in launch
E             wait_ready(health_url, deadline_s)
E         _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
E         
E         url = 'http://127.0.0.1:40891/health', deadline_s = 30.0
E         get = <function get at 0x7d0713644ae0>, clock = <built-in function monotonic>
E         pause = <built-in function sleep>
E         
E             def wait_ready(
E                 url: str,
E                 deadline_s: float = READY_DEADLINE,
E                 *,
E                 get: Callable[[str], Any] = httpx.get,
E                 clock: Callable[[], float] = time.monotonic,
E                 pause: Callable[[float], None] = time.sleep,
E             ) -> None:
E                 """Poll ``url`` until it answers 200; ``TimeoutError`` naming the URL on expiry."""
E                 end = clock() + deadline_s
E                 while clock() < end:
E                     if _answers_ok(get, url):
E                         return
E                     pause(POLL_INTERVAL)
E         >       raise TimeoutError(f"{url} did not answer 200 within {deadline_s}s")
E         E       TimeoutError: http://127.0.0.1:40891/health did not answer 200 within 30.0s
E         
E         tests/e2e/harness.py:117: TimeoutError
E         -------------------------------- e2e server log --------------------------------
E         /tmp/pytest-of-dbueno/pytest-358/live0/server.log
E         _____ ERROR at setup of test_s008_ac_008_27_wrong_password_gets_no_session _____
E         
E         tmp_path_factory = TempPathFactory(_given_basetemp=None, _trace=<pluggy._tracing.TagTracerSub object at 0x7d06eb6751c0>, _basetemp=PosixPath('/tmp/pytest-of-dbueno/pytest-358'), _retention_count=3, _retention_policy='all')
E         
E             @pytest.fixture(scope="session")
E             def live_server(tmp_path_factory: pytest.TempPathFactory) -> Iterator[LiveServer]:
E                 """uvicorn on a free port with its own tmp DB and tenants dir, ready once /health is 200."""
E                 tmp = tmp_path_factory.mktemp("live")
E                 password, secret = secrets.token_urlsafe(12), secrets.token_urlsafe(24)
E                 data = base_tenant(ADMIN_TENANT, admin={"password_hash_env": ADMIN_HASH_VAR})
E                 tenant_file = write_tenant(tmp / "tenants", data)
E                 port = free_port()
E                 env = server_env(
E                     tmp,
E                     {
E                         ADMIN_HASH_VAR: PasswordHasher().hash(password),
E                         "RECEPTIONIST_ADMIN_SESSION_SECRET": secret,
E                     },
E                 )
E                 base = f"http://{LOCALHOST}:{port}"
E         >       with launch(uvicorn_command(port), env, f"{base}/health", tmp / "server.log"):
E         
E         tests/e2e/conftest.py:61: 
E         _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
E         /usr/lib/python3.12/contextlib.py:137: in __enter__
E             return next(self.gen)
E                    ^^^^^^^^^^^^^^
E         tests/e2e/harness.py:142: in launch
E             wait_ready(health_url, deadline_s)
E         _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
E         
E         url = 'http://127.0.0.1:40891/health', deadline_s = 30.0
E         get = <function get at 0x7d0713644ae0>, clock = <built-in function monotonic>
E         pause = <built-in function sleep>
E         
E             def wait_ready(
E                 url: str,
E                 deadline_s: float = READY_DEADLINE,
E                 *,
E                 get: Callable[[str], Any] = httpx.get,
E                 clock: Callable[[], float] = time.monotonic,
E                 pause: Callable[[float], None] = time.sleep,
E             ) -> None:
E                 """Poll ``url`` until it answers 200; ``TimeoutError`` naming the URL on expiry."""
E                 end = clock() + deadline_s
E                 while clock() < end:
E                     if _answers_ok(get, url):
E                         return
E                     pause(POLL_INTERVAL)
E         >       raise TimeoutError(f"{url} did not answer 200 within {deadline_s}s")
E         E       TimeoutError: http://127.0.0.1:40891/health did not answer 200 within 30.0s
E         
E         tests/e2e/harness.py:117: TimeoutError
E         -------------------------------- e2e server log --------------------------------
E         /tmp/pytest-of-dbueno/pytest-358/live0/server.log
E         _____ ERROR at setup of test_s008_ac_008_28_saving_settings_rewrites_yaml ______
E         
E         tmp_path_factory = TempPathFactory(_given_basetemp=None, _trace=<pluggy._tracing.TagTracerSub object at 0x7d06eb6751c0>, _basetemp=PosixPath('/tmp/pytest-of-dbueno/pytest-358'), _retention_count=3, _retention_policy='all')
E         
E             @pytest.fixture(scope="session")
E             def live_server(tmp_path_factory: pytest.TempPathFactory) -> Iterator[LiveServer]:
E                 """uvicorn on a free port with its own tmp DB and tenants dir, ready once /health is 200."""
E                 tmp = tmp_path_factory.mktemp("live")
E                 password, secret = secrets.token_urlsafe(12), secrets.token_urlsafe(24)
E                 data = base_tenant(ADMIN_TENANT, admin={"password_hash_env": ADMIN_HASH_VAR})
E                 tenant_file = write_tenant(tmp / "tenants", data)
E                 port = free_port()
E                 env = server_env(
E                     tmp,
E                     {
E                         ADMIN_HASH_VAR: PasswordHasher().hash(password),
E                         "RECEPTIONIST_ADMIN_SESSION_SECRET": secret,
E                     },
E                 )
E                 base = f"http://{LOCALHOST}:{port}"
E         >       with launch(uvicorn_command(port), env, f"{base}/health", tmp / "server.log"):
E         
E         tests/e2e/conftest.py:61: 
E         _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
E         /usr/lib/python3.12/contextlib.py:137: in __enter__
E             return next(self.gen)
E                    ^^^^^^^^^^^^^^
E         tests/e2e/harness.py:142: in launch
E             wait_ready(health_url, deadline_s)
E         _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
E         
E         url = 'http://127.0.0.1:40891/health', deadline_s = 30.0
E         get = <function get at 0x7d0713644ae0>, clock = <built-in function monotonic>
E         pause = <built-in function sleep>
E         
E             def wait_ready(
E                 url: str,
E                 deadline_s: float = READY_DEADLINE,
E                 *,
E                 get: Callable[[str], Any] = httpx.get,
E                 clock: Callable[[], float] = time.monotonic,
E                 pause: Callable[[float], None] = time.sleep,
E             ) -> None:
E                 """Poll ``url`` until it answers 200; ``TimeoutError`` naming the URL on expiry."""
E                 end = clock() + deadline_s
E                 while clock() < end:
E                     if _answers_ok(get, url):
E                         return
E                     pause(POLL_INTERVAL)
E         >       raise TimeoutError(f"{url} did not answer 200 within {deadline_s}s")
E         E       TimeoutError: http://127.0.0.1:40891/health did not answer 200 within 30.0s
E         
E         tests/e2e/harness.py:117: TimeoutError
E         -------------------------------- e2e server log --------------------------------
E         /tmp/pytest-of-dbueno/pytest-358/live0/server.log
E         =========================== short test summary info ============================
E         SKIPPED [1] tests/e2e/test_s008_calendar.py:92: missing env var(s): E2E_CALCOM_EVENT_TYPE_ID, RECEPTIONIST_CALENDAR_API_KEY
E         SKIPPED [1] tests/e2e/test_s008_calendar.py:97: missing env var(s): E2E_CALCOM_EVENT_TYPE_ID, RECEPTIONIST_CALENDAR_API_KEY
E         SKIPPED [1] tests/e2e/test_s008_calendar.py:101: missing env var(s): E2E_CALCOM_EVENT_TYPE_ID, RECEPTIONIST_CALENDAR_API_KEY
E         SKIPPED [1] tests/e2e/test_s008_calendar.py:116: missing env var(s): E2E_CALENDLY_EVENT_TYPE_URI, E2E_RECIPIENT_PHONE, RECEPTIONIST_CALENDAR_API_KEY_SECONDARY
E         SKIPPED [1] tests/e2e/test_s008_calendar.py:131: missing env var(s): E2E_CALCOM_EVENT_TYPE_ID, RECEPTIONIST_CALENDAR_API_KEY
E         SKIPPED [1] tests/e2e/test_s008_flows.py:69: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
E         SKIPPED [1] tests/e2e/test_s008_flows.py:74: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
E         SKIPPED [1] tests/e2e/test_s008_flows.py:80: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
E         SKIPPED [1] tests/e2e/test_s008_flows.py:89: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
E         SKIPPED [1] tests/e2e/test_s008_flows.py:100: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
E         SKIPPED [1] tests/e2e/support.py:73: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
E         SKIPPED [1] tests/e2e/test_s008_flows.py:114: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
E         SKIPPED [1] tests/e2e/test_s008_flows.py:119: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
E         SKIPPED [1] tests/e2e/test_s008_flows.py:127: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
E         SKIPPED [1] tests/e2e/test_s008_flows.py:133: missing env var(s): E2E_MESSAGING_FOLLOWUP_TEMPLATE, E2E_MESSAGING_PHONE_NUMBER_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_MESSAGING_ACCESS_TOKEN, RECEPTIONIST_MESSAGING_APP_SECRET, RECEPTIONIST_TELEPHONY_AUTH_TOKEN
E         SKIPPED [1] tests/e2e/test_s008_voice.py:108: missing env var(s): E2E_PUBLIC_BASE_URL, E2E_TELEPHONY_FROM_NUMBER, E2E_VOICE_NUMBER, RECEPTIONIST_LLM_API_KEY, RECEPTIONIST_STT_API_KEY, RECEPTIONIST_TELEPHONY_ACCOUNT_SID, RECEPTIONIST_TELEPHONY_AUTH_TOKEN, RECEPTIONIST_TTS_CREDENTIALS
E         SKIPPED [1] tests/e2e/support.py:73: missing env var(s): E2E_PUBLIC_BASE_URL
E         SKIPPED [2] tests/e2e/support.py:73: missing env var(s): RECEPTIONIST_LLM_API_KEY, RECEPTIONIST_STT_API_KEY, RECEPTIONIST_TTS_CREDENTIALS
E         SKIPPED [2] tests/e2e/support.py:73: missing env var(s): RECEPTIONIST_STT_API_KEY
E         SKIPPED [2] tests/e2e/support.py:73: missing env var(s): RECEPTIONIST_TTS_CREDENTIALS
E         2 passed, 23 skipped, 3 errors in 33.11s
E         
E       assert 1 == 0
E        +  where 1 = CompletedProcess(args=['/tmp/opencode/ra-015/.venv/bin/python', '-m', 'pytest', '/tmp/opencode/ra-015/tests/e2e', '-m'...upport.py:73: missing env var(s): RECEPTIONIST_TTS_CREDENTIALS\n2 passed, 23 skipped, 3 errors in 33.11s\n', stderr='').returncode

tests/acceptance/test_s011_ac_008_e2e_hygiene.py:26: AssertionError
=========================== short test summary info ============================
FAILED tests/acceptance/test_s011_ac_008_e2e_hygiene.py::test_s011_ac_011_35_missing_credentials_skip_with_reason
1 failed, 1053 passed, 1 skipped, 28 deselected in 526.27s (0:08:46)

## Raw log: full test suite (re-run)

command: .standards/scripts/agent-test-summary.sh --run /tmp/opencode/pipeline/015-voice-barge-in-verifier-full-test-suite-rerun.log -- uv run pytest
exit: 0
at: 2026-11-28T13:17:02Z

........................................................................ [  6%]
........................................................................ [ 13%]
........................................................................ [ 20%]
........................................................................ [ 27%]
........................................................................ [ 34%]
........................................................................ [ 40%]
........................................................................ [ 47%]
........................................................................ [ 54%]
........................................................................ [ 61%]
........................................................................ [ 68%]
........................................................................ [ 75%]
........................................................................ [ 81%]
........................................................................ [ 88%]
...................s.................................................... [ 95%]
...............................................                          [100%]
1054 passed, 1 skipped, 28 deselected in 434.38s (0:07:14)

# Attempt 2 — phase 1 (scoped re-verification)

Attempt: **2, phase 1** (`SPEC_LOOP_COUNT=1`, `SPEC_PHASE1_RETRIES=1`). Re-triggered after the
Coder's fix for attempt 1's `unaccounted` finding. Per `verifier.md §Scoped re-verification` only the
two failing gates were re-run in the first instance — `unaccounted` and `test-suite` — plus scenario
traceability (requested) and the s015 flake re-run. `complexity`, `design-principles` and
`spot-check` were re-run too, because `processors.py` and one acceptance file changed after attempt 1;
their attempt-1 blocks above remain valid for the files that did not change.

## Verdict

**PASS** — every gate ran, no findings. Both attempt-1 findings are closed:

- **`unaccounted` — closed.** `_stop_in_flight` now sets the replaced turn's cancellation event and
  `await`s its task, so the turn settles itself and `abandon_turn` keeps its tool exchanges.
  `cancel_task` survives only inside `_discard`, called from `cleanup()` alone. Re-ran the exact F1
  scenario on the real pipeline harness: next prompt `system, user, assistant, tool, user`, three
  `complete` calls, the held reply neither in the prompt nor spoken, no orphan-task log. A
  deterministic regression test pins it (`test_s015_replaced_turn_keeps_its_tool_exchanges_for_the_next_prompt`).
- **`test-suite` — green on a quiet host.** 1056 tests: 1055 passed, 1 skipped, 0 failed, 0 errors
  (`--junitxml`), exit 0. Neither of the two contention flakes named in the brief
  (`test_s011_ac_011_35`, `test_s009_ac_009_14`) occurred, so no isolated re-run was needed.

New observation (recorded, not a finding): the fix defers the next turn until the replaced turn's
in-flight round returns, because `_start_turn` → `_stop_in_flight` `await`s the old task inside the
frame loop. That is what orders `abandon_turn` before the next `begin_turn`, and it is bounded by the
model client's own timeout (`REQUEST_TIMEOUT_SECONDS = 10.0`, `app/adapters/voice/selfhosted/llm.py:19`).
No scenario requires the next turn to start while the old request is still held; AC-015-09's test
re-sequences its gate release accordingly and still asserts the scenario's Then (clear sent, held
reply never spoken, next reply the only one after the disclosure).

## Evidence: unaccounted behaviour

command: uv run python /tmp/opencode/pipeline/scratch_015_f1_attempt2.py
exit: 0
at: 2026-11-28T13:58:20Z

```
CALL 1 roles=['system', 'user']
CALL 2 roles=['system', 'user', 'assistant', 'tool']
CALL 3 roles=['system', 'user', 'assistant', 'tool', 'user']
next-prompt roles: ['system', 'user', 'assistant', 'tool', 'user']
tool messages: 1
complete calls: 3
tts calls: [('Está hablando con un asistente de IA. Esta llamada se está grabando para calidad y precisión.', False), ('Perfecto.', True)]
held reply in prompt: False
orphan logs: []
RESULT: KEPT
```

Same scenario, same Task 7 harness as attempt 1: turn 1 runs `find_slots`, its second round is held,
the caller's VAD start + final transcript replace it, then the gate is released. Attempt 1's outcome
was `roles: ['system', 'user', 'user']` / `LOST`; it is now `system, user, assistant, tool, user` /
`KEPT`. `complete calls: 3` = turn 1 round 1 + turn 1 round 2 + turn 2 round 1 — the cancelled turn
issues no further request, and there is no retry of the abandoned one. `orphan logs: []` = no
`Task was destroyed but it is pending` and no `exception was never retrieved` in the captured log
records across the whole call, including teardown (0.5 s drained after the socket closed).

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --spec 015-voice-barge-in --json
exit: 0
at: 2026-11-28T13:58:03Z

```
{
  "checks": [1, 2],
  "passes": ["AC-015-01 — traced to a test", "AC-015-02 — traced to a test", "AC-015-03 — traced to a test", "AC-015-04 — traced to a test", "AC-015-05 — traced to a test", "AC-015-06 — traced to a test", "AC-015-07 — traced to a test", "AC-015-08 — traced to a test", "AC-015-09 — traced to a test", "AC-015-10 — traced to a test", "AC-015-11 — traced to a test", "AC-015-12 — traced to a test", "AC-015-13 — traced to a test", "AC-015-14 — traced to a test", "AC-015-15 — traced to a test", "AC-015-16 — traced to a test", "AC-015-17 — traced to a test", "AC-015-18 — traced to a test", "AC-015-19 — traced to a test", "AC-015-20 — traced to a test"],
  "fails": []
}
```

20/20 still traced after the test edits. The new regression test carries no scenario ID by design —
it is an extra test pinning an implementation invariant, like the other five `test_s015_*` extras;
check 2 confirms every cited `AC-NNN-NN` still resolves.

## Evidence: full test suite

command: .standards/scripts/agent-test-summary.sh --run /tmp/opencode/pipeline/015-voice-barge-in-verifier-full-test-suite-attempt2.log -- uv run pytest --junitxml=/tmp/opencode/pipeline/full-attempt2.xml
exit: 0
at: 2026-11-28T13:58:28Z
Test-run hash: 0b5ed072ddca0cfbca9e34aef5414958e6ece5b1aa712735b21281cd1de65e56

```
1055 passed, 1 skipped, 28 deselected in 517.75s (0:08:37)
SUMMARY: mode=run exit=0 signal=0 log_lines=16 log=/tmp/opencode/pipeline/015-voice-barge-in-verifier-full-test-suite-attempt2.log
```

Exact junit counts from `/tmp/opencode/pipeline/full-attempt2.xml`:
`tests=1056 failures=0 errors=0 skipped=1` — matching the Coder's 1056. The one skip is the
credential-gated e2e hygiene path (the same single skip attempt 1 recorded; a skipped test is not
treated as green here — it is the project's documented no-credentials skip, and `test_s011_ac_011_35`
passes because its nested run is all-pass/all-skip). The new regression test is collected:
`test_s015_replaced_turn_keeps_its_tool_exchanges_for_the_next_prompt`.

Host was quiet (load average 1.13 / 12 cores at start; no other worktree pytest active).
full log: §Raw log: full test suite (attempt 2)

## Evidence: complexity gate

command: uv run ruff check --select C90 app tests
exit: 0
at: 2026-11-28T14:07:54Z

```
All checks passed!
```

`uv run ruff check .` also exited 0 after the fix.

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh -BaseRef origin/main --json
exit: 0
at: 2026-11-28T14:07:54Z

```
{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [{ "message": "Possible duplication (2x identical 4-line block, first at ./app/adapters/voice/selfhosted/output_tap.py:19): super().__init__() /self._session = session /self._flow = flow /def __init__(self, session: CallSession, flow: CallFlow) -> None:", "file": "./app/adapters/voice/selfhosted/output_tap.py", "line": "19" }, { "message": "LSP: 7 isinstance checks in one file (python) — ./app/adapters/voice/selfhosted/processors.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "" }, { "message": "Naming: more than three parameters (CallSession) (./app/adapters/voice/selfhosted/media_pipeline.py:96)", "file": "./app/adapters/voice/selfhosted/media_pipeline.py", "line": "96" }, { "message": "Naming: noise word in type name (CallProcessor) (./app/adapters/voice/selfhosted/processors.py:52)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "52" }, { "message": "Naming: more than three parameters (_speak) (./app/adapters/voice/selfhosted/processors.py:203)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "203" }]
}
```

0 FAIL, the same five advisory WARNs as attempt 1 (`_speak` moved 189 → 203). The fix adds no
findings: the new `_discard`/`_stop_in_flight` split keeps `process_frame`'s complexity and the
verdict branch inside `_settle` untouched.

## Evidence: scenario-to-behavior spot check

command: uv run pytest tests/unit/selfhosted/test_s015_turn_lifecycle.py::test_s015_ac_015_02_abandoned_turn_records_no_reply tests/unit/selfhosted/test_s015_turn_lifecycle.py::test_s015_ac_015_03_abandoned_turn_keeps_its_tool_exchanges tests/acceptance/test_s015_ac_006_bargein_generation.py::test_s015_ac_015_10_disclosure_is_still_not_interruptible tests/acceptance/test_s015_ac_006_bargein_generation.py::test_s015_ac_015_09_final_transcript_cancels_and_starts_the_new_turn tests/acceptance/test_s015_ac_006_bargein_generation.py::test_s015_replaced_turn_keeps_its_tool_exchanges_for_the_next_prompt -v
exit: 0
at: 2026-11-28T14:08:06Z

```
============================== 5 passed in 1.85s ==============================
```

The three attempt-1 spot checks (AC-015-02, AC-015-03, AC-015-10) still assert their
Given/When/Then unchanged (assertions re-read; the acceptance file's edits touched only AC-015-09's
ordering and added the regression test). AC-015-09 now asserts, in this order: disclosure done →
held turn starts → final transcript → `clear` sent and no `media` after it → release the held
request → the only reply after the disclosure is the new turn's `ANSWER`. That is the scenario's
Then exactly, and it no longer asserts a second LLM call *before* the held request is released —
which the fixed settlement order makes impossible and the scenario never required. The new
regression test asserts the F1 invariant directly: `["system","user","assistant","tool","user"]`,
`find_slots` in the tool_call, `tool_call_id == "t1"`, the unsaid reply absent, only `ANSWER` spoken.

## Evidence: s015 async flake re-run (10×)

command: for i in 1..10: uv run pytest tests/acceptance/test_s015_ac_006_bargein_generation.py tests/acceptance/test_s015_ac_007_cancel_metrics.py tests/acceptance/test_s015_ac_008_task_lifetime.py tests/unit/selfhosted/test_s015_turn_lifecycle.py tests/unit/test_s015_docs.py tests/unit/test_s015_harness.py tests/unit/test_s015_merged_tests.py tests/property/test_s015_turn_lifecycle_properties.py -q --junitxml=/tmp/opencode/pipeline/s015-a2-$i.xml
exit: 0
at: 2026-11-28T14:08:12Z

```
iter 1: tests=26 failing=0 skipped=0
iter 2: tests=26 failing=0 skipped=0
iter 3: tests=26 failing=0 skipped=0
iter 4: tests=26 failing=0 skipped=0
iter 5: tests=26 failing=0 skipped=0
iter 6: tests=26 failing=0 skipped=0
iter 7: tests=26 failing=0 skipped=0
iter 8: tests=26 failing=0 skipped=0
iter 9: tests=26 failing=0 skipped=0
iter 10: tests=26 failing=0 skipped=0
TOTAL: tests=260 failing=0 skipped=0
```

260/260 green — now 26 tests per iteration (attempt 1's 25 plus the new regression test), so the
Coder's earlier "260" figure matches this run's arithmetic.

## Evidence: merged tests unchanged since attempt 1

command: find app tests docs -newermt "2026-11-28 13:30" -type f -not -path "*/__pycache__/*"; git diff --stat origin/main -- tests/e2e/test_s008_voice.py tests/unit/test_s008_wiki.py tests/support/
exit: 0
at: 2026-11-28T13:58:03Z

```
app/adapters/voice/selfhosted/processors.py
specs/015-voice-barge-in/25-verification.md
tests/acceptance/test_s015_ac_006_bargein_generation.py
tests/property/test_s015_turn_lifecycle_properties.py

 tests/e2e/test_s008_voice.py |  9 +++++----
 tests/support/media.py       |  4 +++-
 tests/support/selfhosted.py  | 20 +++++++++++++++++---
 tests/unit/test_s008_wiki.py |  7 ++++---
 4 files changed, 29 insertions(+), 11 deletions(-)
```

The three authorised merged tests and both harness support files were **not** touched by the fix:
their mtimes are `12:51:51`–`12:56:10`, before attempt 1's run at `13:00`, and the diff against
`origin/main` is byte-for-byte the attempt-1 diff (same stat, same `clear >= 1` assertion, same
dropped `"barge-in mientras piensa el llm"` phrase, same AC-008-43 rename and limits assertion).
The only files written after attempt 1 are `processors.py` (the fix), the s015 acceptance file
(AC-015-09 re-sequenced + the new test) and `tests/property/test_s015_turn_lifecycle_properties.py`
(mtime `13:45:48`; every section — docstring, strategy, `recorded`/`observed`, the four invariant
assertions — reads identically to attempt 1's version and the invariant is unchanged).

## Gate summary — attempt 2

| Gate ID | Command | Exit | Result |
|---|---|---|---|
| `unaccounted` | F1 probe on the real pipeline harness | 0 | PASS — tool exchange kept, 3 completes, no orphan task |
| `traceability` | `check-scenario-traceability.sh --spec 015-voice-barge-in --json` | 0 | PASS — 20/20 |
| `test-suite` | `agent-test-summary.sh --run … -- uv run pytest --junitxml=…` | 0 | PASS — 1056 tests, 1055 passed, 1 skip, 0 failed |
| `complexity` | `uv run ruff check --select C90 app tests` | 0 | PASS |
| `design-principles` | `check-code-principles.sh -BaseRef origin/main --json` | 0 | PASS — 0 FAIL, 5 WARN recorded |
| `spot-check` | 5 scenarios re-run + assertions read | 0 | PASS |

**Verdict: PASS. No failing gate IDs.** The pipeline may proceed to stage 5a (Mutation Runner).
Carried forward as a known limitation, not fixed here: an abandoned turn may already have executed
`book_slot` and nothing cancels the calendar event (`10-tasks.md` §Open questions); the tool
exchanges are now kept, so the next turn knows about the booking.

## Raw log: full test suite (attempt 2)

command: .standards/scripts/agent-test-summary.sh --run /tmp/opencode/pipeline/015-voice-barge-in-verifier-full-test-suite-attempt2.log -- uv run pytest --junitxml=/tmp/opencode/pipeline/full-attempt2.xml
exit: 0
at: 2026-11-28T13:58:28Z

........................................................................ [  6%]
........................................................................ [ 13%]
........................................................................ [ 20%]
........................................................................ [ 27%]
........................................................................ [ 34%]
........................................................................ [ 40%]
........................................................................ [ 47%]
........................................................................ [ 54%]
........................................................................ [ 61%]
........................................................................ [ 68%]
........................................................................ [ 75%]
........................................................................ [ 81%]
........................................................................ [ 88%]
....................s................................................... [ 95%]
................................................                         [100%]
1055 passed, 1 skipped, 28 deselected in 517.75s (0:08:37)

# Post-PR CI check — round 1 (phase 2)

Round **1 of 3** (phase 2, `SPEC_LOOP_COUNT=2`, `SPEC_PHASE2_RETRIES=0`). PR
https://github.com/RexiAI/recepcionista-ai/pull/26, head
`2005471de677c68edb2ae8862e83391d4ee6c0e9` — the worktree's `HEAD` and branch
(`spec/015-voice-barge-in`) match it, working tree clean. Workflows were polled
(`gh pr checks --watch`, interval 20 s) until every check reached a terminal bucket.

## Verdict — round 1

**PASS.** 12 checks: **9 pass, 3 skipping, 0 failing.** No check-run has
`conclusion == "failure"`, so no failing check IDs to route and no failed-log excerpt to quote.

| Check | Workflow | State | Bucket |
|---|---|---|---|
| `Build image` | Deploy | SUCCESS | pass |
| `Contract Tests` | CI | SUCCESS | pass |
| `Integration Tests` | CI | SUCCESS | pass |
| `Lint & Format` | CI | SUCCESS | pass |
| `Security Scan` | CI | SUCCESS | pass |
| `Typecheck` | CI | SUCCESS | pass |
| `Unit Tests` | CI | SUCCESS | pass |
| `security / CodeQL SAST` | Security scans | SUCCESS | pass |
| `security / Trivy Filesystem Scan` | Security scans | SUCCESS | pass |
| `Build & Release` | CI | SKIPPED | skipping |
| `Deploy with Kamal` | Deploy | SKIPPED | skipping |
| `Docker Build & Push` | CI | SKIPPED | skipping |

**The three skips are push-only jobs, not failures.** `Build & Release` and
`Docker Build & Push` carry `if: github.event_name == 'push' && github.ref_name ==
github.event.repository.default_branch` (`ci-python.yml:195,221`); `Deploy with Kamal` carries the
same condition (`deploy.yml:60`) and would then decide via `scripts/deploy-guard.sh`. A
`pull_request` run skips all three by design.

**Unit Tests count: 1056 collected — `1055 passed, 1 skipped, 28 deselected in 346.09s (0:05:46)`.**
That matches the local attempt-2 run exactly (`--junitxml`: `tests=1056 failures=0 errors=0
skipped=1`), so CI and the Verifier's own gate agree on the suite.

**Known contention flakes: neither failed.** `test_s011_ac_011_35` and `test_s009_ac_009_14` are not
in any failed/errored output; the job is `SUCCESS` and its pytest line reports `0 failed`. (Had
either failed, this round would be reported FAIL with its log excerpt — a flake is not green.)

## Evidence: post-PR CI checks (round 1)

command: gh pr checks 26 --repo RexiAI/recepcionista-ai --json name,state,bucket,workflow,link
exit: 0
at: 2026-11-28T14:25:11Z

```
total 12
pass      | Build image                      | Deploy          | SUCCESS
pass      | Contract Tests                   | CI              | SUCCESS
pass      | Integration Tests                | CI              | SUCCESS
pass      | Lint & Format                    | CI              | SUCCESS
pass      | Security Scan                    | CI              | SUCCESS
pass      | Typecheck                        | CI              | SUCCESS
pass      | Unit Tests                       | CI              | SUCCESS
pass      | security / CodeQL SAST           | Security scans  | SUCCESS
pass      | security / Trivy Filesystem Scan | Security scans  | SUCCESS
skipping  | Build & Release                  | CI              | SKIPPED
skipping  | Deploy with Kamal                | Deploy          | SKIPPED
skipping  | Docker Build & Push              | CI              | SKIPPED
```

## Evidence: post-PR CI runs and failing check-runs (round 1)

command: gh run list --commit 2005471de677c68edb2ae8862e83391d4ee6c0e9 --json databaseId,workflowName,status,conclusion; gh api repos/RexiAI/recepcionista-ai/commits/2005471de677c68edb2ae8862e83391d4ee6c0e9/check-runs --jq '[.check_runs[] | select(.conclusion=="failure") | {id:.id,name:.name,conclusion:.conclusion}]'
exit: 0
at: 2026-11-28T14:24:59Z

```
46153570657 CI completed success
46153570860 Security scans completed success
46153570628 Deploy completed success
=== failing check-runs:
[]
```

## Evidence: post-PR CI Unit Tests log (round 1)

command: gh run view 46153570657 --repo RexiAI/recepcionista-ai --job 141005280033 --log | grep -E "1055 passed|failed|FAILED"
exit: 0
at: 2026-11-28T14:25:29Z

```
Unit Tests	Run uv run pytest --cov=app --cov-report=term --cov-report=xml --cov-fail-under="$COVERAGE_FLOOR"	2026-11-28T14:20:05.1982443Z 1055 passed, 1 skipped, 28 deselected in 346.09s (0:05:46)
```

## Phase routing

Round 1 is green, so the phase-2 loop ends here and phase 3 (deploy verification) is not blocked by
CI. Nothing to hand back to an implementer; no commit, push or merge was made by this stage.

## Quality gates

# 30-report — 015-voice-barge-in (stage 5a, Mutation Runner)

Pipeline mode: full. Conformance tier: mvp (README.md line 8). Branch: `spec/015-voice-barge-in`.

## Verifier verdict (carried forward)

PASS — `25-verification.md`, re-verification **attempt 2, phase 1**. Attempt 1 FAILed on
gate IDs `unaccounted` and `test-suite`; both closed at attempt 2 (`unaccounted`: `_stop_in_flight`
now awaits the replaced turn so it settles and `abandon_turn` keeps its tool exchanges;
`test-suite`: green on a quiet host, 1056 tests / 1055 passed / 1 skip / 0 failed / 0 errors).

## Mutation score

**skipped — `mvp` tier.** Mutation testing is a `production`-tier gate
(`docs/spec-pipeline/mutation-runner.md`; `docs/spec-pipeline/coder.md` §Conformance tiers; the
tier table marks "Architect — mutation testing: skip" for `mvp`). No scope pass, no survivor pass,
no mutation-kill tests written, and no `reports/mutation/mutation.json` exists in this worktree.

## Evidence: tier determination (why mutation was skipped)

command: grep -in "conformance tier" README.md
exit: 0
at: 2026-11-28T14:12:45Z

```
8:- **Conformance tier: mvp**
```

## Equivalent mutants

none — mutation testing did not run (mvp tier), so there are no survivors and no mutants to
classify as equivalent.

## Complexity summary (carried from the Refactorer, re-recorded by the Verifier)

command: uv run ruff check --select C90 app tests
exit: 0
at: 2026-11-28T14:07:54Z

```
All checks passed!
```

`pyproject.toml` enables `C90` with `mccabe.max-complexity = 6`; `uv run ruff check .` also exited 0
after the attempt-1 fix. Design-principles gate (`.standards/scripts/check-code-principles.sh
-BaseRef origin/main --json`) exited 0 with **0 FAIL, 5 WARN**, all advisory and all
pre-existing shapes: `OutputTap.__init__` moved-block duplication (`output_tap.py:19`), 7 `isinstance`
checks in `processors.py`, `CallSession` >3 params (`media_pipeline.py:96`), `CallProcessor` noise
word (`processors.py:52`), `_speak` >3 params (`processors.py:203`). Carried as WARNs, not blockers.

## Final test status (full suite, one final time)

Reuse decision — mutation testing is skipped at `mvp` tier, so no mutation-kill work added tests and
the worktree is unchanged since the Verifier's attempt-2 run. The reuse check passed, so the
Verifier's run is reused verbatim (`docs/spec-pipeline/mutation-runner.md §Full suite, one final
time`, branch 3). No test command was executed a second time.

## Evidence: final test status reuse check

command: .standards/scripts/test-run-reuse.sh --check specs/015-voice-barge-in/25-verification.md
exit: 0
at: 2026-11-28T14:12:36Z

```
REUSE 0b5ed072ddca0cfbca9e34aef5414958e6ece5b1aa712735b21281cd1de65e56
```

The hash matches the attempt-2 `Test-run hash:` exactly: the tree is the one the full suite already
ran on.

## Evidence: full test suite (reused)

command: .standards/scripts/agent-test-summary.sh --run /tmp/opencode/pipeline/015-voice-barge-in-verifier-full-test-suite-attempt2.log -- uv run pytest --junitxml=/tmp/opencode/pipeline/full-attempt2.xml
exit: 0
at: 2026-11-28T13:58:28Z
reused-from: 25-verification.md §Evidence: full test suite (test-run hash 0b5ed072ddca0cfbca9e34aef5414958e6ece5b1aa712735b21281cd1de65e56)

```
1055 passed, 1 skipped, 28 deselected in 517.75s (0:08:37)
junit: tests=1056 failures=0 errors=0 skipped=1
```

The single skip is the documented credential-gated e2e hygiene path, not a green substitute for a
test.

## Authorized merged-test changes (recorded, not hidden)

Three merged spec-008 tests were edited because they encoded the old "no barge-in while the LLM is
thinking" behaviour; each keeps its AC-008 scenario ID. Authorisation: `10-tasks.md` Task 6,
confirmed by the Verifier (§Evidence: merged-test diff authorisation), recorded in
`45-decisions.md:8-41`.

- **AC-008-31** — `tests/e2e/test_s008_voice.py`: docstring rewritten, `assert wire.count("clear") >= 1`
  added; media/ERROR/`_transcribe` assertions and the ID/function name kept.
- **AC-008-41** — `tests/unit/test_s008_wiki.py`: phrase `"barge-in mientras piensa el llm"` dropped
  from the required tuple (other three kept), `assert "no se envía \`clear\`" not in lowered` added.
- **AC-008-43** — `tests/unit/test_s008_wiki.py`: renamed to
  `test_s008_ac_008_43_voice_page_states_barge_in_covers_generation` (prefix and ID kept, as
  `10-tasks.md` Task 6 item 3 states verbatim); now asserts the page contains
  `"barge-in también mientras el llm piensa"` and that `## Limitaciones` contains no `"barge-in"`.

No other merged test file has a hunk.

## Limitations (carried forward, not fixed here)

- **`book_slot` is not rolled back.** An abandoned turn may already have executed `book_slot`, and
  nothing cancels that calendar event — cancelling needs a calendar-cancel port that does not exist.
  Needs a follow-up spec.
- **The next turn waits for the replaced turn's in-flight LLM round.** `_start_turn` →
  `_stop_in_flight` awaits the old task inside the frame loop (this is what orders `abandon_turn`
  before the next `begin_turn`); the wait is bounded by the model client's
  `REQUEST_TIMEOUT_SECONDS = 10.0` (`app/adapters/voice/selfhosted/llm.py:19`).
- **Not verified live.** No Twilio / Deepgram / Google credentials were available, so no live call
  was placed; the credential-gated e2e paths skip with their missing-env-var reason.
- **Contention flakes.** `test_s011_ac_011_35` (nested e2e `wait_ready` 30 s deadline under host
  load) and `test_s009_ac_009_14` were seen flaking in this spec's runs; neither occurred in the
  attempt-2 run. Pre-existing harness behaviour, untouched by this diff — follow-up.
- **Wiki must be republished after merge.** `scripts/publish_wiki.sh --push` has not been run; the
  wiki copies under `docs/wiki/` are correct on the branch but the published wiki lags until that
  command runs post-merge.

## Remediation record

- **Phase 1: BLOCK `unaccounted`** (replaced turn lost its tool exchanges because
  `CallProcessor._start_turn` force-cancelled the in-flight turn task). Resolved at **phase-1
  attempt 2** — the Coder's `_stop_in_flight` fix, re-verified PASS in `25-verification.md` §Attempt 2.
- **Phase 1: BLOCK `test-suite`** (attempt 1, run 1: one pre-existing e2e-hygiene flake in a file this
  diff does not touch; identical tree re-ran green). Resolved at **phase-1 attempt 2** — the gate is
  green in the reused attempt-2 run (exit 0, hash `0b5ed072…65e56`).
- **Phase 2:** none. **Phase 3:** none.
- Mutation stage: no BLOCK — the gate is skipped by tier, not failed, so no budget was consumed.

Source: `25-verification.md` attempt-1 and attempt-2 sections plus the orchestrator's brief; nothing
in this record is inferred beyond those two artifacts.
PR: https://github.com/RexiAI/recepcionista-ai/pull/26 (8 commits)

## 40-deploy.md

# 015 — Voice barge-in: deploy verification (stage 5c)

Phase-3 attempts used: **0 (of 3)**. This stage exited at repo classification: no
preview deployment was waited on, no build was inspected, no health check and no
E2E run were executed, so no phase-3 budget was consumed.

Precondition recorded: phase 2 (post-PR CI) is green on PR #26 head
`2005471de677c68edb2ae8862e83391d4ee6c0e9` — every non-PR-gated check SUCCESS
(`Build & Release`, `Docker Build & Push`, `Deploy with Kamal` SKIPPED by design in
the PR context). Phase 3 was therefore allowed to start; it then classified the repo.

## Verdict

Verdict: SKIPPED — Non-frontend repo — deploy verification not applicable

Repo classification: **non-frontend** (Python / FastAPI backend). None of the three
frontend signals the stage relies on is present — no `vercel.json`, no
`package.json` declaring Angular / React / Next.js / Ionic, no `.vercel` directory
(no linked Vercel project). The service is a FastAPI voice/SMS/calendar backend
(`pyproject.toml`), so Vercel preview verification does not apply. A non-frontend
repo never fails the deploy gate.

The Kamal/VPS lane that does exist for this repo is the documented unconfigured
state, not a failure: `.github/workflows/deploy.yml` runs `scripts/deploy-guard.sh`,
which requires `DEPLOY_HOST`, `DEPLOY_SSH_KEY`, `APP_DOMAIN`, `REGISTRY_HOST`,
`REGISTRY_TOKEN`; with any missing it prints `deploy skipped: secrets not
configured`, writes `configured=false`, and exits 0. Repository secrets are empty
(evidence below), matching the live `Deploy with Kamal = SKIPPED` check run. Build
status, health check, and E2E are all recorded as **skip**, not pass.

## Evidence: repo classification signals

command: for f in vercel.json package.json .vercel; do [ -e "$f" ] && echo "present: $f" || echo "absent: $f"; done; grep -n '^\s*"fastapi' pyproject.toml
exit: 0
at: 2026-11-28T14:26:37Z

```
absent: vercel.json
absent: package.json
absent: .vercel
9:    "fastapi>=0.115.0",
```

No `vercel.json`, no `package.json` (so no Angular/React/Next.js/Ionic dependency), no
`.vercel` link, and an active FastAPI dependency. Classification: non-frontend.

## Evidence: phase-2 CI state on the PR head (precondition for phase 3)

command: gh pr view 26 --repo RexiAI/recepcionista-ai --json headRefOid,isDraft,statusCheckRollup --jq '"head=" + .headRefOid, "draft=" + (.isDraft|tostring), (.statusCheckRollup[] | .workflowName + " / " + .name + " = " + .conclusion)'
exit: 0
at: 2026-11-28T14:26:39Z

```
head=2005471de677c68edb2ae8862e83391d4ee6c0e9
draft=false
CI / Unit Tests = SUCCESS
Deploy / Build image = SUCCESS
Security scans / security / CodeQL SAST = SUCCESS
Deploy / Deploy with Kamal = SKIPPED
CI / Lint & Format = SUCCESS
Security scans / security / Trivy Filesystem Scan = SUCCESS
CI / Typecheck = SUCCESS
CI / Security Scan = SUCCESS
CI / Contract Tests = SUCCESS
CI / Integration Tests = SUCCESS
CI / Build & Release = SKIPPED
CI / Docker Build & Push = SKIPPED
```

Phase 2 is green (round 1): no `FAILURE`, `CANCELLED` or `TIMED_OUT` check. The three
SKIPPED checks are gated on `push` to the default branch, so they are expected on a PR
and were not treated as failures.

## Evidence: deploy credentials absent (Kamal/VPS lane)

command: gh secret list --repo RexiAI/recepcionista-ai
exit: 0
at: 2026-11-28T14:26:41Z

```
```

Empty output — no repository secrets are configured. Confirms the guard path in
`scripts/deploy-guard.sh` and the live `Deploy with Kamal = SKIPPED` check run; the
backend deploy lane is intentionally unconfigured until a VPS exists.

## Recorded statuses

| Field | Value |
|---|---|
| Deploy URL | none — no Vercel project linked, no backend host configured |
| Build status | skip (non-frontend repo; image build is the separate GHCR lane, SUCCESS on PR) |
| Health check | skip (no live deployment to check) |
| E2E verdict | skip (see note below) |
| Timestamp | 2026-11-28T14:26:41Z |
| Phase-3 attempt count | 0 of 3 |
| Verdict | SKIPPED — Non-frontend repo — deploy verification not applicable |

E2E note: the agentic E2E standard (`skills/e2e-testing/SKILL.md`) and the
`e2e-runner` delegation cover TS/Node and React Native child repos; this repo is
Python/FastAPI and its E2E layer runs under the Python standard
(`language-specific/python/TESTING.md` §E2E) in the weekly CI lane. No live preview
URL exists to point an E2E run at, so none was launched against a local dev server.

## Working-tree observation (not a stop for this stage)

At entry the worktree carried two dirty paths, both pipeline-owned tail artifacts:
`runs.jsonl` (+1 line, the append-only ledger stage 5d commits) and
`specs/015-voice-barge-in/25-verification.md` (+93 lines, the stage-4 report). No
stash, commit, or revert was performed; this file is the only write made by stage 5c.

## Next stage

Stage 5d (Archiver) may run: this file carries a recorded skip, which the pipeline
accepts in place of a PASS.

## 45-decisions.md

Condition: Pipeline mode for /tmp/opencode/ra-015/specs/015-voice-barge-in
Options: lite, full
Chosen: full
Why: classifier: 32 named path(s) include '.venv/lib/python3.12/site-packages/pipecat/', outside docs/, specs/, *.md and scripts/
Reversibility: append a new entry with an explicit lite or full token
At: 2026-11-28T11:39:04Z

## Merged-test edits (authorised by 10-tasks.md Task 6)

These three merged tests recorded the old behaviour. Each keeps its AC-008 scenario ID.
No other merged test changed.

### 1. tests/e2e/test_s008_voice.py — AC-008-31

`test_s008_ac_008_31_utterance_during_llm_thinking`

Before: docstring "Known limitation: no ``clear`` is sent while the LLM is thinking."; assertions
`wire.count("media") > 0`, no ERROR record, `_transcribe(pcm, rate)`.

After: docstring "A second caller utterance interrupts the reply being generated; the call ends
cleanly."; assertions `wire.count("media") > 0`, `wire.count("clear") >= 1`, no ERROR record,
`_transcribe(pcm, rate)`.

### 2. tests/unit/test_s008_wiki.py — AC-008-41

`test_s008_ac_008_41_operations_covers_env_vars_and_limitations`

Before: required-phrase tuple was ("barge-in mientras piensa el llm", "la firma de twilio media
streams", "deepgram/google en vivo", "cal.com plan gratuito").

After: the tuple keeps the same three phrases minus "barge-in mientras piensa el llm", and the
test adds `assert "no se envía \`clear\`" not in lowered`.

### 3. tests/unit/test_s008_wiki.py — AC-008-43

Before: `test_s008_ac_008_43_voice_page_states_the_barge_in_limitation` asserted the voice page's
`## Limitaciones` section contained "barge-in" and "llm piensa".

After: renamed to `test_s008_ac_008_43_voice_page_states_barge_in_covers_generation`; asserts the
page contains "barge-in también mientras el llm piensa" and that its `## Limitaciones` section
contains no "barge-in".


