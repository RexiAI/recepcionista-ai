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
