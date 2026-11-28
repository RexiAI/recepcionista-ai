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
