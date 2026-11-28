# 016 — Abandoned voice-turn booking cancel: independent verification

Spec: `specs/016-abandoned-turn-booking-cancel/`
Worktree: `/tmp/opencode/ra-016`
Branch: `spec/016-abandoned-turn-booking-cancel`
Mode: full
Attempt: 1 — phase 1
Telemetry env: `SPEC_LOOP_COUNT=0 SPEC_PHASE1_RETRIES=0 SPEC_PHASE2_RETRIES=0`

## Gate summary

| Gate ID | Check | Result | Exit |
|---|---|---|---|
| `traceability` | scenario traceability (`--spec 016-abandoned-turn-booking-cancel`) | PASS — 40/40 traced, no dangling IDs | 0 |
| `test-suite` | full `uv run pytest` (default `-m 'not e2e'`) | PASS — 1117 passed, 1 skipped (pre-existing env guard, W1), 0 failed | 0 |
| `complexity` | ruff (`C90`, max 6) + ruff + mypy strict + bandit on the change | PASS — all clean | 0 |
| `design-principles` | `.standards/scripts/check-code-principles.sh -BaseRef origin/main` | PASS — 0 FAIL, 19 WARN (recorded, flagged W4) | 0 |
| `spot-check` | 2 random scenarios + 2 mandatory-check scenarios read and executed | PASS — assertions match Given/When/Then (one fixture-literal note, W2) | 0 |
| `unaccounted` | diff skim | no unaccounted production behaviour | — |

Verdict: **PASS** — every gate ran and produced no finding. Failing gate IDs: none.

## Mandatory checks requested by the orchestrator

### 1. All 40 AC-016-NN have a `test_s016_` test

command: `for n in $(seq -w 1 40); do grep -rq "test_s016_ac_016_${n}_" tests/ --include='*.py' || echo "MISSING $n"; done; grep -rho "test_s016_ac_016_[0-9][0-9]_" tests/ --include='*.py' | sort -u | wc -l`
exit: 0
output: `done` then `40` — no `MISSING` line; the traceability script independently reports all 40 traced.

### 2. `tests/` diff vs `origin/main`: no merged assertion changed

command: `git diff origin/main --stat -- tests/`
output:

```
 tests/support/media.py      | 14 +++++++++++++-
 tests/support/selfhosted.py |  9 +++++++--
 tests/support/whatsapp.py   | 12 ++++++++++--
 3 files changed, 30 insertions(+), 5 deletions(-)
```

Read hunk-by-hunk (`git diff origin/main -- tests/`): only additive support changes.
`FakeCalendar` gains `cancel()` (protocol widening) plus `cancel_error` / `cancels`
fields; `sh_app` and `media_app` gain an optional `calendar=` kwarg; `FakeStt` gains
`say_nowait()` for AC-016-36. No existing assertion line was removed or rewritten; no
merged test file other than those three support modules changed. The eight new
`tests/.../test_s016_*` files are untracked additions, not edits.

### 3. Security (SSRF, logs, path quoting)

- **Calendly refuses off-host references with zero requests.** `_hosted()` requires
  scheme exactly `https`, netloc exactly `api.calendly.com`, a non-blank path, and no
  query/fragment; `_scheduled_event()` requires `^/scheduled_events/[^/]+$`.
  AC-016-17 (`https://evil.example/...` → `UNKNOWN_BOOKING`, `recorder.requests == []`),
  AC-016-18 (resolved `resource.event` off-host refused, only the `GET` sent), and the
  parametrised unit test (`scheduled_events/EV1`, bare host, bare host + `/`) all pass,
  each asserting zero requests. Non-http(s) or relative refs are refused by the same
  guard. The resolved address is always on the pinned host (never a caller-supplied
  host), satisfying `docs/SECURITY.md §SSRF` for this outbound path.
- **Cancel logs carry no caller data and no upstream body.**
  `StaffCalendarGateway._cancel_failed` logs only
  `booking cancel failed: tenant=%s status=%s kind=%s`; `BookingTools._cancel_failed`
  logs only `booking cancel failed: tenant=%s kind=%s`. Neither logs `response.text`,
  the booking reference, name, phone or email. AC-016-13 (500 body containing `Marta`,
  `+34600111222`, `marta@example.com`) and AC-016-26 (name/phone/email/`evt-1`) assert
  the forbidden strings absent from `caplog.text`; the transport-error unit test asserts
  `status=none`. Pass.
  Caveat recorded: the shared `ResilientHttpClient` keeps its pre-existing URL log; the
  task explicitly carves that out, and the logged URL contains only the provider booking
  reference (the same value `book` already logged), never caller data.
- **Booking reference is quoted into the Cal.com path.** `CalcomCalendarGateway._cancel`
  uses `f"{BASE_URL}/bookings/{quote(booking_ref, safe='')}/cancel"`. AC-016-09 passes:
  `a/../b?x=1` becomes `a%2F..%2Fb%3Fx%3D1`, stays one segment, `/cancel` suffix, no
  query string.

### 4. Commit-boundary rule: a committed turn's booking is never cancelled

Tests read and executed: AC-016-31 (committed → `calendar.cancels == []`, saved
`BOOKED` with `evt-1`), AC-016-32 (earlier committed booking survives a later abandoned
turn → no cancel), AC-016-35 (barge-in mid-confirmation → no cancel, `BOOKED`), AC-016-37
(call ends mid-turn → no cancel). The abandoned side is pinned by AC-016-30/33/34. The
wiring in `CallProcessor._settle` calls `abandon_turn` only in the `was_cancelled` branch,
and `cleanup()`/`_discard` still do not cancel. Pass.

### 5. No new environment variables and no new YAML keys

command: `git diff origin/main --stat -- config/ .env.example`
output: empty (no diff). `git diff origin/main | grep -E '^\+.*(os\.environ|getenv)'`
found nothing; the only added `api_key_env` text is prose in README/docs. AC-016-39
asserts the README states "no new environment variable" and "no new YAML key". Pass.

### 6. Cited provider documentation URLs present

command: `grep -n "cal.com/docs/api-reference/v2/bookings/cancel-a-booking\|create-scheduled-event-cancellation\|create-event-invitee" docs/research/calendar-provider-access.md app/adapters/calendar/calcom.py app/adapters/calendar/calendly.py`
output:

```
docs/research/calendar-provider-access.md:104:- Source: https://cal.com/docs/api-reference/v2/bookings/cancel-a-booking
docs/research/calendar-provider-access.md:115:- Source: https://developer.calendly.com/api-docs/calendly-api/scheduled-events/create-scheduled-event-cancellation
docs/research/calendar-provider-access.md:116:- Invitee reference: https://developer.calendly.com/api-docs/calendly-api/scheduled-events/create-event-invitee
app/adapters/calendar/calcom.py:3:Cancelling cites <https://cal.com/docs/api-reference/v2/bookings/cancel-a-booking>:
app/adapters/calendar/calendly.py:4:<https://developer.calendly.com/api-docs/calendly-api/scheduled-events/create-scheduled-event-cancellation>
app/adapters/calendar/calendly.py:6:<https://developer.calendly.com/api-docs/calendly-api/scheduled-events/create-event-invitee>
```

AC-016-38 also asserts method, path, body key and success status per subsection; pass.

### 7. E2E collection and credential-free skip (Task 7)

command: `uv run pytest -m e2e --collect-only -q tests/e2e/test_s016_cancel_booking.py`
exit: 0 — `tests/e2e/test_s016_cancel_booking.py: 2` collected.

command: `uv run pytest -m e2e tests/e2e/test_s016_cancel_booking.py -rs -o addopts=`
exit: 0 — `2 skipped`, skip reasons name the missing variables:

```
SKIPPED [1] tests/e2e/test_s016_cancel_booking.py:86: missing env var(s): E2E_CALCOM_EVENT_TYPE_ID, E2E_RECIPIENT_PHONE, RECEPTIONIST_CALENDAR_API_KEY
SKIPPED [1] tests/e2e/test_s016_cancel_booking.py:100: missing env var(s): E2E_CALENDLY_EVENT_TYPE_URI, E2E_RECIPIENT_PHONE, RECEPTIONIST_CALENDAR_API_KEY_SECONDARY
```

Matches AC-016-40 (names both `RECEPTIONIST_CALENDAR_API_KEY` and
`RECEPTIONIST_CALENDAR_API_KEY_SECONDARY`; exit 0).

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --spec 016-abandoned-turn-booking-cancel --json
exit: 0
at: 2026-11-28T16:55:58Z

```
{
  "checks": [1, 2],
  "passes": ["AC-016-01 — traced to a test", "AC-016-02 — traced to a test", "AC-016-03 — traced to a test", "AC-016-04 — traced to a test", "AC-016-05 — traced to a test", "AC-016-06 — traced to a test", "AC-016-07 — traced to a test", "AC-016-08 — traced to a test", "AC-016-09 — traced to a test", "AC-016-10 — traced to a test", "AC-016-11 — traced to a test", "AC-016-12 — traced to a test", "AC-016-13 — traced to a test", "AC-016-14 — traced to a test", "AC-016-15 — traced to a test", "AC-016-16 — traced to a test", "AC-016-17 — traced to a test", "AC-016-18 — traced to a test", "AC-016-19 — traced to a test", "AC-016-20 — traced to a test", "AC-016-21 — traced to a test", "AC-016-22 — traced to a test", "AC-016-23 — traced to a test", "AC-016-24 — traced to a test", "AC-016-25 — traced to a test", "AC-016-26 — traced to a test", "AC-016-27 — traced to a test", "AC-016-28 — traced to a test", "AC-016-29 — traced to a test", "AC-016-30 — traced to a test", "AC-016-31 — traced to a test", "AC-016-32 — traced to a test", "AC-016-33 — traced to a test", "AC-016-34 — traced to a test", "AC-016-35 — traced to a test", "AC-016-36 — traced to a test", "AC-016-37 — traced to a test", "AC-016-38 — traced to a test", "AC-016-39 — traced to a test", "AC-016-40 — traced to a test"],
  "fails": []
}
```

## Evidence: full test suite

command: .standards/scripts/agent-test-summary.sh --run /tmp/pipeline/016-abandoned-turn-booking-cancel-verifier-tests.log -- uv run pytest
exit: 0
at: 2026-11-28T16:56:01Z
Test-run hash: fca5ac6d64727d45c0d725fad65de25056b1a93fd0e35eef3cb923d482902f7b

```
SUMMARY: mode=run exit=0 signal=0 log_lines=17 log=/tmp/pipeline/016-abandoned-turn-booking-cancel-verifier-tests.log
```

Raw-result line from the captured log: `1117 passed, 1 skipped, 30 deselected in 433.60s (0:07:13)`.
The single skip is the pre-existing, env-guarded spec-008 test
`tests/unit/test_s008_repo_hygiene.py::test_s008_ac_008_07_recipient_phone_absent_from_tracked_files`
(`missing env var(s): E2E_RECIPIENT_PHONE`), also recorded by specs 013 and 015; AC-008-08
asserts that skip. It is unrelated to spec 016 and not hidden (W1).
full log: §Raw log: full test suite

## Evidence: complexity gate

command: uv run ruff check --select C90 app tests
exit: 0
at: 2026-11-28T17:06:31Z

```
All checks passed!
```

Supporting runs on the same change (all exit 0):
- `uv run ruff check app tests` → `All checks passed!`
- `uv run mypy app tests` (strict, `pyproject.toml`) → `Success: no issues found in 325 source files`
- `uv run bandit -r app -q` → no findings
- `uv run ruff check app/adapters/calendar/{calcom,calendly,in_memory,staff_calendar}.py app/adapters/voice/selfhosted/processors.py app/domain/{errors,ports}.py app/services/{booking_tools,voice_session}.py tests/support/{media,selfhosted,whatsapp}.py tests/acceptance/test_s016_*.py tests/e2e/test_s016_*.py tests/property/test_s016_*.py tests/unit/*/test_s016_*.py` → `All checks passed!`

No new `# type: ignore` was needed; C90 (max complexity 6) stays clean.

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh -BaseRef origin/main --json
exit: 0
at: 2026-11-28T17:04:56Z

```
{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [{ "message": "Cyclomatic complexity >6 (python): ./app/services/booking_tools.py:176:190:_find_slots:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]", "file": "./app/services/booking_tools.py", "line": "176" }, { "message": "Possible duplication (3x identical 4-line block, first at ./app/adapters/calendar/calcom.py:72): if isinstance(sent, Err): /return sent /try: /)", "file": "./app/adapters/calendar/calcom.py", "line": "72" }, { "message": "SRP: possible god file (python) — ./app/services/booking_tools.py: 230 lines, 19 methods (split by responsibility)", "file": "./app/services/booking_tools.py", "line": "" }, { "message": "SRP: possible god file (python) — ./app/domain/ports.py: 106 lines, 17 methods (split by responsibility)", "file": "./app/domain/ports.py", "line": "" }, { "message": "LSP: 10 isinstance checks in one file (python) — ./app/services/booking_tools.py (suggests broken substitutability or type dispatch)", "file": "./app/services/booking_tools.py", "line": "" }, { "message": "LSP: 7 isinstance checks in one file (python) — ./app/adapters/voice/selfhosted/processors.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "" }, { "message": "LSP: 4 isinstance checks in one file (python) — ./app/adapters/calendar/staff_calendar.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "" }, { "message": "LSP: 6 isinstance checks in one file (python) — ./app/adapters/calendar/calendly.py (suggests broken substitutability or type dispatch)", "file": "./app/adapters/calendar/calendly.py", "line": "" }, { "message": "Naming: more than three parameters (_send) (./app/adapters/calendar/calcom.py:46)", "file": "./app/adapters/calendar/calcom.py", "line": "46" }, { "message": "Naming: more than three parameters (__init__) (./app/adapters/calendar/staff_calendar.py:52)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "52" }, { "message": "Naming: more than three parameters (_fetch_slots) (./app/adapters/calendar/staff_calendar.py:70)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "70" }, { "message": "Naming: more than three parameters (request) (./app/adapters/calendar/staff_calendar.py:118)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "118" }, { "message": "Naming: more than three parameters (request) (./app/adapters/calendar/staff_calendar.py:151)", "file": "./app/adapters/calendar/staff_calendar.py", "line": "151" }, { "message": "Naming: noise word in type name (CallProcessor) (./app/adapters/voice/selfhosted/processors.py:52)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "52" }, { "message": "Naming: more than three parameters (_speak) (./app/adapters/voice/selfhosted/processors.py:204)", "file": "./app/adapters/voice/selfhosted/processors.py", "line": "204" }, { "message": "Naming: more than three parameters (send_buttons) (./app/domain/ports.py:64)", "file": "./app/domain/ports.py", "line": "64" }, { "message": "Naming: more than three parameters (send_list) (./app/domain/ports.py:66)", "file": "./app/domain/ports.py", "line": "66" }, { "message": "Naming: more than three parameters (record_call) (./app/domain/ports.py:104)", "file": "./app/domain/ports.py", "line": "104" }, { "message": "Naming: more than three parameters (_book) (./app/services/booking_tools.py:210)", "file": "./app/services/booking_tools.py", "line": "210" }]
}
```

0 FAIL / 19 WARN, change-scoped to the diff. The 19 WARNs are advisory (ADR 0006 D6:
Python findings are warn-only). They reproduce pre-existing shapes (`_find_slots` CC=8,
`booking_tools`/`ports` god-file and `isinstance` counts, provider `_send`/`_cancel_send`
parameter counts) plus one duplication shape at `calcom.py:72` introduced by the shared
cancel send, flagged W4 below.

## Evidence: design-principles gate (whole tree, informational)

command: .standards/scripts/check-code-principles.sh --json
exit: 0
at: 2026-11-28T17:04:42Z

```
{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [ ... 97 entries, excerpt below ... ]
}
```

`"fails": []` verbatim. 97 whole-tree WARNs, all in pre-existing code including files
this diff does not touch (e.g. `./app/services/whatsapp_booking.py:50`,
`./app/core/tenant_config.py:255`, `./app/adapters/messaging/meta_inbound.py:25`,
`./session-start-check.sh:25`, `./scripts/backup-sqlite.sh:6`). Excerpted under
audit-contract §Evidence block format ("a representative excerpt for very long output");
the change-scoped block above carries this diff's complete warn list verbatim. Raw
whole-tree transcript: `/tmp/pipeline/016-principles.json` (scratch).

## Evidence: scenario-to-behavior spot check

command: uv run pytest -v -o addopts= tests/acceptance/test_s016_ac_016_docs_e2e.py::test_s016_ac_016_39_readme_states_the_unconfirmed_booking_rule tests/acceptance/test_s016_ac_016_calendly_cancel.py::test_s016_ac_016_20_upstream_cancellation_failure_is_failed tests/acceptance/test_s016_ac_016_calendly_cancel.py::test_s016_ac_016_17_reference_off_api_calendly_is_refused_before_any_request tests/acceptance/test_s016_ac_016_session_cancel.py::test_s016_ac_016_31_committed_booking_is_kept
exit: 0
at: 2026-11-28T17:05:49Z

```
tests/acceptance/test_s016_ac_016_docs_e2e.py::test_s016_ac_016_39_readme_states_the_unconfirmed_booking_rule PASSED [ 25%]
tests/acceptance/test_s016_ac_016_calendly_cancel.py::test_s016_ac_016_20_upstream_cancellation_failure_is_failed PASSED [ 50%]
tests/acceptance/test_s016_ac_016_calendly_cancel.py::test_s016_ac_016_17_reference_off_api_calendly_is_refused_before_any_request PASSED [ 75%]
tests/acceptance/test_s016_ac_016_session_cancel.py::test_s016_ac_016_31_committed_booking_is_kept PASSED [100%]

============================== 4 passed in 0.14s ===============================
```

Two scenarios drawn at random from `20-acceptance/` (AC-016-39, AC-016-20), plus AC-016-17
and AC-016-31 from the mandatory checks; assertions read against their Given/When/Then:

- **AC-016-39** — Given `README.md`, When the calendar-providers section is read, Then it
  says a booking is cancelled when its turn was abandoned before the confirmation was
  spoken and that no new env var / YAML key is introduced. The test splits the section and
  asserts `"cancelled"`, `"abandoned"`, `"confirmation was never spoken"`,
  `"no new environment variable"`, `"no new YAML key"`. The README hunk contains all five
  sentences. Matches.
- **AC-016-20** — Given a calendly gateway whose cancellation `POST` always replies 500,
  When a scheduled-event reference is cancelled, Then exactly three requests were sent and
  the result is `Err(CANCEL_FAILED)`. The test asserts `len(recorder.requests) == 3` and
  `actual.error.kind is CalendarErrorKind.CANCEL_FAILED`; the shared client retries the
  500 three times and `_cancel_send` maps the exhausted `Err` to `CANCEL_FAILED`. Matches.
- **AC-016-17** — off-host reference → `UNKNOWN_BOOKING` with `recorder.requests == []`.
  Matches the SSRF requirement.
- **AC-016-31** — committed turn → `calendar.cancels == []`, saved `(BOOKED, "evt-1")`.
  Matches the commit-boundary rule.

## No unaccounted behaviour

Skimmed the complete `git diff origin/main` (9 production modules, 3 test-support modules,
README, research doc) and the 12 new test files. Every production hunk traces to a task:
`ports`/`errors` cancel result + kinds (Task 1), in-memory cancel and monotonic ids
(Task 2), staff `_cancel`/`_cancel_send` + Cal.com request (Task 3), Calendly resolve +
hosted guard + cancel (Task 4), `BookingTools.cancel_unconfirmed` and annotations
(Task 5), `abandon_turn`/`_settle` ordering (Task 6), docs/README/e2e (Task 7). Nothing
else was found.

## Warnings recorded (not gate failures)

- **W1 — 1 skipped test.** `tests/unit/test_s008_repo_hygiene.py::test_s008_ac_008_07_recipient_phone_absent_from_tracked_files`
  skips with `missing env var(s): E2E_RECIPIENT_PHONE` when the env var is unset. This is
  a pre-existing spec-008 env guard (AC-008-08 asserts the skip), unrelated to spec 016 and
  outside its scope; specs 013 and 015 recorded the same skip. Flagged, not a stop.
- **W2 — AC-016-21 fixture literal differs from the scenario Given.** The test uses the
  pre-existing `CALENDLY_INVITEE_OK` fixture (`https://api.calendly.com/invitees/INV1`)
  rather than the scenario's `.../scheduled_events/EV1/invitees/INV1`. The asserted
  behaviour (book returns `resource.uri`; spec 004 AC-007-03 unchanged) is correct and
  `book` is untouched by the diff, but the scenario's exact literal is not reproduced.
  Specifier fixture/literal mismatch, not a code defect; flagged for the Architect.
- **W3 — information-barrier breach (process).** The Refactorer disclosed that it opened
  `10-tasks.md`. The barrier says stage 3 judges structure only and must not read the
  requirements. This is a process violation, recorded per the orchestrator's instruction.
  The code was judged on the tests and the diff; every gate above was re-executed
  independently, so no result depends on the Refactorer's claims.
- **W4 — design-principles WARNs.** 0 FAIL; 19 change-scoped WARNs recorded verbatim in
  the evidence block above (complexity/god-file/LSP/duplication/naming), plus 97 whole-tree
  pre-existing WARNs. Notable change-touching shape: `Possible duplication (3x identical
  4-line block, first at ./app/adapters/calendar/calcom.py:72)` — advisory, flagged to the
  Architect, not a stop.

## Verdict

**PASS** — all gates ran (traceability, full suite, complexity, design principles,
spot check) and produced no finding; mandatory checks 1–6 pass. Failing gate IDs: none.
## Raw log: full test suite

command: .standards/scripts/agent-test-summary.sh --run /tmp/pipeline/016-abandoned-turn-booking-cancel-verifier-tests.log -- uv run pytest
exit: 0
at: 2026-11-28T16:56:01Z

........................................................................ [  6%]
........................................................................ [ 12%]
........................................................................ [ 19%]
........................................................................ [ 25%]
........................................................................ [ 32%]
........................................................................ [ 38%]
........................................................................ [ 45%]
........................................................................ [ 51%]
........................................................................ [ 57%]
........................................................................ [ 64%]
........................................................................ [ 70%]
........................................................................ [ 77%]
........................................................................ [ 83%]
........................................................................ [ 90%]
..........s............................................................. [ 96%]
......................................                                   [100%]
1117 passed, 1 skipped, 30 deselected in 433.60s (0:07:13)
