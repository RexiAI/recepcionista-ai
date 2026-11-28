# 30-report — 016-abandoned-turn-booking-cancel (stage 5a, Mutation Runner)

Pipeline mode: full. Conformance tier: mvp (README.md line 8). Branch:
`spec/016-abandoned-turn-booking-cancel`. Worktree: `/tmp/opencode/ra-016`.

## Verifier verdict (carried forward)

**PASS** — `25-verification.md`, re-verification **attempt 1, phase 1**. Failing gate IDs: none.
Full suite at verification: **1117 passed, 1 skipped, 30 deselected** (exit 0). The single skip is
the pre-existing env-guarded spec-008 hygiene test (`E2E_RECIPIENT_PHONE` unset; AC-008-08 asserts
the skip), unrelated to spec 016 (W1).

## Mutation score

**skipped — `mvp` tier.** Mutation testing is a `production`-tier gate
(`docs/spec-pipeline/mutation-runner.md`; `docs/spec-pipeline/coder.md` §Conformance tiers). At
`mvp` this stage is skipped entirely: no scope pass, no survivor pass, no mutation-kill tests
written, and no `reports/mutation/mutation.json` exists in this worktree. The skip is recorded as
green, not as a failed score — it consumes no Phase 1/2/3 remediation budget.

## Evidence: mutation score (skipped by tier)

command: none executed — mutation testing is a `production`-tier gate and this project is `mvp`
exit: 0
at: 2026-11-28T17:08:09Z

```
skipped — mvp tier. No Stryker/PiTest/Gremlins run, no scoped score, no survivors.
```

## Evidence: tier determination (why mutation was skipped)

command: grep -in "conformance tier" README.md
exit: 0
at: 2026-11-28T17:08:09Z

```
8:- **Conformance tier: mvp**
```

## Equivalent mutants

none — mutation testing did not run (`mvp` tier), so there are no survivors and therefore no
mutant to classify as equivalent.

## Complexity summary (carried from the Refactorer, re-recorded by the Verifier)

The Refactorer leaves no report artifact by contract (`docs/spec-pipeline/audit-contract.md`); its
claimed checks were re-run by the Verifier, so the numbers below are the independently re-recorded
ones, not the Refactorer's own assertions.

- **Cyclomatic complexity ≤ 6 (`ruff C90`)**: clean.

  command: uv run ruff check --select C90 app tests
  exit: 0
  at: 2026-11-28T17:06:31Z

  ```
  All checks passed!
  ```

- **Lint**: `uv run ruff check app tests` → exit 0, `All checks passed!`
- **Types**: `uv run mypy app tests` (strict) → exit 0, `Success: no issues found in 325 source files`
- **Security static scan**: `uv run bandit -r app -q` → exit 0, no findings
- **Design principles** (`.standards/scripts/check-code-principles.sh -BaseRef origin/main --json`):
  exit 0, **0 FAIL / 19 WARN**, all advisory (ADR 0006 D6: Python findings warn-only). Notable
  change-touching shape: `Possible duplication (3x identical 4-line block, first at
  ./app/adapters/calendar/calcom.py:72)` introduced by the shared cancel send; plus pre-existing
  `_find_slots` CC=8 heuristic, `booking_tools`/`ports` god-file and `isinstance` counts, and
  provider `_send`/`_cancel_send` parameter counts. Recorded (W4), not blocking; no threshold
  changed.

## Final test status (full suite, one final time)

Reuse decision — mutation testing is skipped at `mvp` tier, so no mutation-kill work added tests and
the worktree is unchanged since the Verifier's attempt-1 run. The reuse check passed, so the
Verifier's run is reused verbatim (`docs/spec-pipeline/mutation-runner.md §Full suite, one final
time`, branch 3). **No test command was executed a second time.**

## Evidence: final test status reuse check

command: .standards/scripts/test-run-reuse.sh --check specs/016-abandoned-turn-booking-cancel/25-verification.md
exit: 0
at: 2026-11-28T17:07:58Z

```
REUSE fca5ac6d64727d45c0d725fad65de25056b1a93fd0e35eef3cb923d482902f7b
```

The hash matches the Verifier's `Test-run hash:` exactly — the tree is the one the full suite
already ran on.

## Evidence: full test suite (reused)

command: .standards/scripts/agent-test-summary.sh --run /tmp/pipeline/016-abandoned-turn-booking-cancel-verifier-tests.log -- uv run pytest
exit: 0
at: 2026-11-28T16:56:01Z
reused-from: 25-verification.md §Evidence: full test suite (test-run hash fca5ac6d64727d45c0d725fad65de25056b1a93fd0e35eef3cb923d482902f7b)

```
SUMMARY: mode=run exit=0 signal=0 log_lines=17 log=/tmp/pipeline/016-abandoned-turn-booking-cancel-verifier-tests.log
1117 passed, 1 skipped, 30 deselected in 433.60s (0:07:13)
```

The skipped test remains the documented env-gated spec-008 hygiene check, not a green substitute
for a test.

## Behaviour notes required by the orchestrator

### Commit-boundary rule — a committed turn's booking is never cancelled

The cancel applies **only to a booking made by an abandoned (uncommitted) turn**.
`CallProcessor._settle` routes the abandoned branch (`was_cancelled(result, live.cancel)`) to
`CallSession.abandon_turn`, which calls `BookingTools.cancel_unconfirmed` over the turn's history
and replaces each booking result with an annotated cancelled/failed copy; the committed branch calls
`commit_turn` only and never the cancel path. `cleanup()`/`_discard` still do not cancel. Pinned by
AC-016-30/33/34 (abandoned cancels) and AC-016-31/32/35/37 (committed, earlier committed, barge-in
mid-confirmation, call-end mid-turn — all keep the booking; `calendar.cancels == []`).

### Provider cancel APIs

- **Cal.com v2**: `POST /v2/bookings/{bookingUid}/cancel` with header
  `cal-api-version: 2026-02-25` (the cancel page's version). Booking creation deliberately keeps
  `2024-08-13` and slot reads keep their own version — each endpoint follows its own cited page
  rather than one shared constant (`CANCEL_VERSION = "2026-02-25"`, `BOOKINGS_VERSION =
  "2024-08-13"` in `app/adapters/calendar/calcom.py`). The booking reference is URL-quoted into the
  path (`quote(booking_ref, safe='')`), pinned by AC-016-09.
- **Calendly**: cancellation is `POST /scheduled_events/{uuid}/cancellation`. A booking returns an
  invitee reference, so the adapter first resolves it — `GET` the invitee and read its documented
  `resource.event` scheduled-event URI — then posts the cancellation to that URI. Off-host or
  non-`https://api.calendly.com` references are refused before any request (SSRF guard), pinned by
  AC-016-17/18 and the parametrised unit test, each asserting `recorder.requests == []` or only the
  expected `GET`.
- Sources: `docs/research/calendar-provider-access.md` lines 104–116, cited in both adapter
  docstrings; AC-016-38 pins method, path, body key and success status per subsection.

### Limitation — not exercised against real providers

No sandbox credentials were available (`E2E_CALCOM_EVENT_TYPE_ID`, `E2E_CALENDLY_EVENT_TYPE_URI`,
`E2E_RECIPIENT_PHONE`, `RECEPTIONIST_CALENDAR_API_KEY[_SECONDARY]` unset), so both e2e tests skip
with a named missing-env-var reason and exit 0 (Task 7 / AC-016-40). Live request shapes therefore
rest on the cited provider docs plus the fake HTTP recorder, not on a real Cal.com/Calendly call.
Recorded, not a failure of this stage.

### Limitation — a slow cancel delays the next turn's model request

Cancellation runs in a worker thread (`asyncio.to_thread`), so the frame loop stays free, but
`_settle` awaits `abandon_turn` before the next turn proceeds; a slow provider cancel (up to the
client's 3 attempts) delays the next model request. This ordering is deliberate: the next prompt
must know the slot is free. Recorded as a known trade-off in `10-tasks.md` §Open questions (2).

### Process note W3 — Refactorer information-barrier breach

The Refactorer disclosed that it opened `10-tasks.md`, which the information barrier forbids (stage
3 judges structure only, not requirements). Recorded as a process note. No gate result depends on
the Refactorer's claims: every gate above was independently re-executed by the Verifier.

### Advisory WARNs — 19 change-scoped, 0 FAIL

`.standards/scripts/check-code-principles.sh -BaseRef origin/main --json` exited 0 with 0 FAIL and
19 WARN (complexity/god-file/LSP/duplication/naming shapes), plus 97 whole-tree pre-existing WARNs
in files this diff does not touch. All advisory; recorded, not a stop; flagged to the Architect
(W4).

## Remediation record

- **Phase 1:** no BLOCK occurred. The Verifier returned PASS on **attempt 1** (`25-verification.md`
  header: `Attempt: 1 — phase 1`; telemetry `SPEC_LOOP_COUNT=0 SPEC_PHASE1_RETRIES=0`); the
  orchestrator's `runs.jsonl` entry for this slug records `loopCount: 0`, `phase1Retries: 0`. No
  re-delegation to the Coder or Refactorer was needed.
- **Phase 2:** none — this stage runs pre-PR; `runs.jsonl` records `phase2Retries: 0`.
- **Phase 3:** none — deploy verification is stage 5c, not reached here.
- **Mutation stage:** no BLOCK — the gate is skipped by tier, not failed, so no budget was consumed.

Source: `25-verification.md` attempt information and the orchestrator's `runs.jsonl` entry for
`016-abandoned-turn-booking-cancel`. Nothing here is inferred beyond those artifacts.

## Stage outcome

GREEN (mutation gate skipped by `mvp` tier; reused full suite green). No commit, no push, no PR —
that is stage 5b's job.
PR: https://github.com/RexiAI/recepcionista-ai/pull/28 (8 commits)
