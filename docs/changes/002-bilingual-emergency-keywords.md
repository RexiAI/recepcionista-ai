# 002-bilingual-emergency-keywords

> Spec pipeline archive. Original source: `specs/002-bilingual-emergency-keywords/` (deleted by this script).
> Archived: 2026-11-24

## Original ask

# 002 — Bilingual emergency keywords and backend-sourced booking success rate

Follow-up to spec 001 (archived at `docs/changes/001-bilingual-demo-receptionist.md`),
from leads found in the live E2E pass on PR #6.

## Design decision (human review, 2026-11-24)

Keyword matching alone is brittle. Emergency detection is two layers:

1. **Primary — the voice agent's AI decides.** The voice platform's agent
   already understands the conversation and already sends `urgency`. It must
   also send a structured `gasLeakSuspected` boolean (in the call-outcome
   payload the backend receives), defined in the agent's function schema. The
   backend trusts it: `gasLeakSuspected: true` → emergency + the existing
   bilingual safety instruction, in any language or phrasing. The field is
   optional; absent means "not reported", never an error (older agents keep
   working).
2. **Backstop — bilingual keyword rules** (Problem 1 below) stay as a small
   deterministic safety net for when the AI misses or mislabels a gas leak.
   Either layer alone is enough to flag the emergency.

Also decided at review:
- Report field name: `callsWithoutOutcome` (accepted).
- A `/outcome` that arrives after the end-of-call webhook leaves that call
  without a backend outcome; back-filling is out of scope (accepted).
- No existing database to preserve: no migration tooling.
- The keyword backstop matches the listed phrases (plus case/accent
  normalisation) only; broader understanding is the AI layer's job.

## Problem 1 — emergency detection only understands English

The product is bilingual (EN/ES), but `app/domain/urgency.py` only matches English
phrases. A Spanish caller saying "huele a gas en la casa" is classified
`isEmergency: false` with no safety instruction — a safety gap. Common English
variants are missed too ("gas leak", "smells like gas", "leaking gas").

What I want:

- Gas-smell detection that also triggers the existing bilingual safety
  instruction for Spanish phrasings ("huele a gas", "olor a gas", "fuga de gas",
  "escape de gas") and the missing English ones ("gas leak", "smells like gas",
  "smell gas", "leaking gas").
- Spanish equivalents for the other emergency keywords: active leak
  ("fuga activa", "se está saliendo el agua"), flooding ("inundación",
  "se inundó", "inundado"), no water ("sin agua", "no hay agua"), and no AC in
  heat ("no tengo aire", "sin aire acondicionado" together with heat words
  "calor", "caliente").
- Matching is case- and accent-insensitive ("inundacion" == "inundación").
- Detection runs on the problem description regardless of the caller's declared
  language (callers mix languages).
- No false positives on near misses: "gas" alone (e.g. "gas bill", "gasolina")
  is not an emergency; "sin cuenta" must not match "sin aire"-style rules.
- Keep it a pure domain function; the keyword lists live in one place.

## Problem 2 — booking success rate trusts the vendor

The cost report's booking success rate is computed from the outcome the voice
vendor reports in the end-of-call webhook. If the vendor says "booked" but the
backend's own booking returned NOT_BOOKED, the report still counts it as a
success (seen in E2E run C: rate 1.0 with every booking NOT_BOOKED).

What I want:

- The success rate is computed from the backend's own recorded booking outcome
  (BOOKED / NOT_BOOKED from `/v1/calls/{id}/outcome`), not the vendor-reported
  field.
- Calls with an end-of-call event but no backend outcome are counted separately
  (like `callsWithoutCost`) and excluded from the rate's denominator.
- HTTP report and CLI report keep showing identical numbers (one mapper).

## Out of scope

- Languages other than English and Spanish.
- Backend-side ML/LLM classification (the AI judgement lives in the voice agent, not the backend).
- Writing the vendor-console agent prompt itself (the backend only defines and accepts the field).
- Changing the safety instruction text.

## Tasks

# 002 — Tasks

Follow-up to spec 001 (`docs/changes/001-bilingual-demo-receptionist.md`).
Stack: Python/FastAPI, tier `mvp`. Scenario IDs: `AC-002-NN`.

## Task 1 — Accent- and case-insensitive text normalization

Scope: `app/domain/urgency.py` (pure domain, no I/O).

- The problem description is normalized before matching: lowercased, whitespace runs
  collapsed to one space, and diacritics removed (Unicode NFKD decomposition with
  combining marks dropped), so `"INUNDACIÓN"`, `"inundación"` and `"inundacion"` all
  normalize to `inundacion`.
- `ñ` handling follows the same NFKD rule (becomes `n`); keyword lists are written in
  normalized form.
- Normalization is applied to the description only; it does not alter any value
  returned in `Classification`.
- Scenarios: `20-acceptance/AC-002-normalization.md`.

## Task 2 — Bilingual gas-smell detection with safety instruction

Scope: `app/domain/urgency.py`.

- Gas-smell phrases (matched on the normalized description, word-bounded):
  - existing: `gas smell`, `smell gas`, `smell of gas`
  - added English: `gas leak`, `smells like gas`, `smell gas`, `leaking gas`
  - added Spanish: `huele a gas`, `olor a gas`, `fuga de gas`, `escape de gas`
- A gas-smell match yields `is_emergency=True` and
  `safety_instruction == SAFETY_INSTRUCTION` (text unchanged from spec 001).
- The word `gas` alone, `gas bill`, and `gasolina` produce no gas match
  (`safety_instruction is None`; not an emergency unless another rule hits).
- Detection ignores the caller's declared language (`CallerDetails.language`): the same
  description classifies identically whether declared EN or ES.
- Scenarios: `20-acceptance/AC-002-gas-smell.md`.

## Task 3 — Spanish equivalents for the other emergency keywords

Scope: `app/domain/urgency.py`.

- Emergency (no safety instruction) when the normalized description contains, word-bounded:
  - active leak: `active leak`, `fuga activa`, `se esta saliendo el agua`
  - flooding: `flooding`, `inundacion`, `se inundo`, `inundado`
  - no water: `no water`, `sin agua`, `no hay agua`
- No-AC-in-heat: emergency only when a no-AC phrase AND a heat word are both present.
  - no-AC phrases: `no ac`, `no a/c`, `no tengo aire`, `sin aire acondicionado`
  - heat words: `heat`, `hot`, `calor`, `caliente`
  - Either list may combine with the other language's list (mixed-language callers).
- A no-AC phrase without a heat word is not an emergency; a heat word alone is not.
- Near misses do not match: `sin cuenta` (and `no account`) never satisfy a no-AC or
  no-water rule.
- Declared `EMERGENCY_NOW` urgency still forces `is_emergency=True` (unchanged).
- Scenarios: `20-acceptance/AC-002-spanish-keywords.md`.

## Task 4 — Keyword lists in one place

Scope: `app/domain/urgency.py`.

- Every keyword/phrase from tasks 2-3 is defined in exactly one module-level constant
  set in `app/domain/urgency.py`; no other module under `app/` contains these phrases
  (checkable with `grep -rn "huele a gas\|inundacion" app/` returning only `urgency.py`).
- `classify_urgency` remains a pure function: no imports from `app.repositories`,
  `app.services`, `app.api`, or any I/O module.
- No dedicated scenario file (structural criterion, checked by the Verifier by reading
  code); behaviour is covered by AC-002 gas-smell and spanish-keywords scenarios.

## Task 5 — Record the backend booking outcome on the call log

Scope: `app/domain/call_log.py`, `app/models/call_log.py`,
`app/repositories/sqlite_call_log.py`, end-of-call webhook handling.

- `CallLogEntry` gains `backend_outcome: CallOutcome | None`.
- When the end-of-call event is logged, `backend_outcome` is taken from the
  `CallResult.status` stored by `/v1/calls/{id}/outcome` for the same call id
  (via the existing `CallSessionStore`); if none is stored, it is `None`.
- The vendor-reported `outcome` field is still persisted unchanged.
- The SQLite row stores `backend_outcome` as a nullable column; round-trip through
  `SqliteCallLogStore.add` / `list_all` preserves `BOOKED`, `NOT_BOOKED`, and `None`.
- Scenarios: `20-acceptance/AC-002-backend-outcome.md`.

## Task 6 — Success rate from backend outcome

Scope: `app/services/report.py`, `app/schemas/reports.py`.

- `booking_success_rate = count(backend_outcome == BOOKED) /
  count(backend_outcome is not None)`; `0.0` when the denominator is 0.
- The vendor-reported `outcome` field is not read by the rate computation.
- New field `calls_without_outcome: int` (JSON alias `callsWithoutOutcome`) =
  count of entries with `backend_outcome is None`.
- `calls` still counts every entry.
- `CostReportOut.from_report` is the only mapper; `GET` report endpoint and CLI both
  render it, so both show `callsWithoutOutcome` and the same `bookingSuccessRate`.
- Scenarios: `20-acceptance/AC-002-success-rate.md`.

## Task 7 — Structured `gasLeakSuspected` from the voice agent (primary layer)

Scope: `app/schemas/calls.py` (`CallerDetailsIn`), `app/domain/caller.py`
(`CallerDetails`), `app/domain/urgency.py` (`classify_urgency`).

- `CallerDetailsIn` accepts optional `gasLeakSuspected` (Python `gas_leak_suspected`),
  type `bool | None`, default `None`; mapped by `to_domain()` onto a new
  `CallerDetails.gas_leak_suspected: bool | None = None`.
- Absent field → `None`; request is accepted (no 422) and behaves exactly as before.
- A value Pydantic cannot coerce to bool (e.g. `"maybe"`, `42`, `{}`) → HTTP 422 via
  the existing request-validation path; no booking or notification side effect runs.
- `classify_urgency`: `gas_leak_suspected is True` → `is_emergency=True` and
  `safety_instruction == SAFETY_INSTRUCTION`, regardless of problem text, declared
  language, or declared urgency.
- `False` or `None` → classification falls back to the keyword backstop (tasks 1-3);
  `False` does NOT suppress a keyword hit (either layer alone flags the emergency).
- `/v1/calls/{id}/outcome` response carries `isEmergency: true` and the safety
  instruction when `gasLeakSuspected: true` is sent.
- Scenarios: `20-acceptance/AC-002-gas-leak-flag.md` (AC-002-35 to AC-002-41).

## Resolved decisions (human review 2026-11-24)

1. Field name `callsWithoutOutcome` — accepted.
2. `/outcome` posted after the end-of-call webhook keeps `backend_outcome=None`;
   no back-fill — accepted.
3. No existing database to preserve; no migration tooling — accepted.
4. Keyword backstop matches only the listed phrases (plus normalization); e.g. bare
   `fuga` or `fuga de agua` is not an emergency — accepted.
5. Emergency detection is two layers: `gasLeakSuspected` (primary, trusted) and the
   keyword rules (backstop). Either alone flags the emergency.

## Acceptance scenarios

## AC-002-01 — Unaccented Spanish matches accented keyword
## AC-002-02 — Uppercase accented text matches
## AC-002-03 — Accent-free "esta" matches "se está saliendo el agua"
## AC-002-04 — Spanish "huele a gas" triggers safety instruction
## AC-002-05 — Spanish "olor a gas"
## AC-002-06 — Spanish "fuga de gas"
## AC-002-07 — Spanish "escape de gas"
## AC-002-08 — English "gas leak"
## AC-002-09 — English "smells like gas"
## AC-002-10 — English "smell gas"
## AC-002-11 — English "leaking gas"
## AC-002-12 — Declared language does not gate detection
## AC-002-13 — "gas bill" is not an emergency
## AC-002-14 — "gasolina" is not a gas smell
## AC-002-15 — "fuga activa"
## AC-002-16 — "se inundó"
## AC-002-17 — "inundado"
## AC-002-18 — "sin agua"
## AC-002-19 — "no hay agua"
## AC-002-20 — "no tengo aire" with "calor"
## AC-002-21 — "sin aire acondicionado" with "caliente"
## AC-002-22 — Mixed-language no-AC plus heat
## AC-002-23 — No-AC without heat is not an emergency
## AC-002-24 — "sin cuenta" near miss
## AC-002-25 — Declared EMERGENCY_NOW still wins
## AC-002-26 — Backend NOT_BOOKED recorded despite vendor "booked"
## AC-002-27 — Backend BOOKED recorded
## AC-002-28 — No backend outcome recorded as None
## AC-002-29 — SQLite round-trip preserves backend outcome
## AC-002-30 — Vendor "booked" with backend NOT_BOOKED is not a success
## AC-002-31 — Rate uses backend outcome
## AC-002-32 — Calls without backend outcome excluded from denominator
## AC-002-33 — No backend outcomes at all yields zero rate
## AC-002-34 — HTTP and CLI show identical numbers
## AC-002-35 — Flag true with no gas words triggers emergency and instruction
## AC-002-36 — Flag true regardless of declared language
## AC-002-37 — Flag false still falls back to keyword backstop
## AC-002-38 — Flag false and no keywords is not an emergency
## AC-002-39 — Absent flag is accepted and uses keyword backstop
## AC-002-40 — Flag true over HTTP returns emergency and instruction
## AC-002-41 — Invalid flag type is rejected

## Verification

# 002 — Verification (stage 4)

Attempt 1, phase 1 (full run). Pipeline mode: full. Autopilot: false.
Branch: spec/002-bilingual-emergency-keywords. Tier: mvp. Stack: Python/FastAPI.

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --json
exit: 0
at: 2026-11-24T14:59:54Z

{
  "checks": [1, 2],
  "passes": ["AC-002-01 — traced to a test", "AC-002-02 — traced to a test", "AC-002-03 — traced to a test", "AC-002-04 — traced to a test", "AC-002-05 — traced to a test", "AC-002-06 — traced to a test", "AC-002-07 — traced to a test", "AC-002-08 — traced to a test", "AC-002-09 — traced to a test", "AC-002-10 — traced to a test", "AC-002-11 — traced to a test", "AC-002-12 — traced to a test", "AC-002-13 — traced to a test", "AC-002-14 — traced to a test", "AC-002-15 — traced to a test", "AC-002-16 — traced to a test", "AC-002-17 — traced to a test", "AC-002-18 — traced to a test", "AC-002-19 — traced to a test", "AC-002-20 — traced to a test", "AC-002-21 — traced to a test", "AC-002-22 — traced to a test", "AC-002-23 — traced to a test", "AC-002-24 — traced to a test", "AC-002-25 — traced to a test", "AC-002-26 — traced to a test", "AC-002-27 — traced to a test", "AC-002-28 — traced to a test", "AC-002-29 — traced to a test", "AC-002-30 — traced to a test", "AC-002-31 — traced to a test", "AC-002-32 — traced to a test", "AC-002-33 — traced to a test", "AC-002-34 — traced to a test", "AC-002-35 — traced to a test", "AC-002-36 — traced to a test", "AC-002-37 — traced to a test", "AC-002-38 — traced to a test", "AC-002-39 — traced to a test", "AC-002-40 — traced to a test", "AC-002-41 — traced to a test"],
  "fails": []
}

## Evidence: full test suite

command: uv run pytest -rs
exit: 0
at: 2026-11-24T14:59:55Z
Test-run hash: 762aa112c1c1beb13529991356de4c44daee4f0149836776a425c438ebd5e477

SUMMARY: mode=run exit=0 signal=0 log_lines=10 log=/tmp/pipeline/002-verifier-suite.log
Result line: 211 passed, 1 warning in 3.01s  (0 skipped, 0 failed)
Warning: StarletteDeprecationWarning from .venv fastapi/testclient.py (third-party, not a finding).
Pre-run hash equals post-run hash (tree unchanged during run).
full log: §Raw log: full test suite

## Evidence: complexity gate

command: uv run ruff check app tests && uv run ruff check --select C901 app tests && uv run mypy app
exit: 0
at: 2026-11-24T15:00:04Z

All checks passed!
All checks passed!
Success: no issues found in 55 source files

(ruff mccabe max-complexity = 6 per pyproject.toml.)

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh --json app
exit: 0
at: 2026-11-24T15:00:05Z

{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [{ "message": "Possible duplication (2x identical 4-line block, first at app/domain/call_log.py:5): from dataclasses import dataclass /from datetime import datetime /from app.domain.enums import CallOutcome, Language /from __future__ import annotations", "file": "app/domain/call_log.py", "line": "5" }, { "message": "Possible duplication (2x identical 4-line block, first at app/adapters/voice/vapi.py:25): from __future__ import annotations /from collections.abc import Mapping /from datetime import datetime /\"\"\"", "file": "app/adapters/voice/vapi.py", "line": "25" }, { "message": "Possible duplication (2x identical 4-line block, first at app/domain/call_log.py:16): duration_seconds: int /detected_languages: tuple[Language, ...] /outcome: CallOutcome /call_id: str", "file": "app/domain/call_log.py", "line": "16" }, { "message": "Possible duplication (2x identical 4-line block, first at app/adapters/voice/retell.py:30): RawEndOfCall, /build_event, /parse_payload, /from app.adapters.voice.normalize import (", "file": "app/adapters/voice/retell.py", "line": "30" }, { "message": "LSP: 3 isinstance checks in one file (python) — app/services/booking_service.py (suggests broken substitutability or type dispatch)", "file": "app/services/booking_service.py", "line": "" }, { "message": "Naming: more than three parameters () (app/adapters/voice/vapi.py:8)", "file": "app/adapters/voice/vapi.py", "line": "8" }, { "message": "Naming: more than three parameters (__init__) (app/api/errors.py:12)", "file": "app/api/errors.py", "line": "12" }, { "message": "Naming: more than three parameters (__init__) (app/services/end_of_call.py:29)", "file": "app/services/end_of_call.py", "line": "29" }]
}

command: .standards/scripts/check-code-principles.sh --json tests
exit: 0
at: 2026-11-24T15:00:12Z

{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [{ "message": "Naming: more than three parameters (datetime) (tests/support/builders.py:27)", "file": "tests/support/builders.py", "line": "27" }, { "message": "Naming: more than three parameters (datetime) (tests/support/builders.py:35)", "file": "tests/support/builders.py", "line": "35" }, { "message": "Naming: more than three parameters (post_signed) (tests/support/rig.py:49)", "file": "tests/support/rig.py", "line": "49" }]
}

0 FAIL. 11 WARN (8 app, 3 tests) recorded and flagged to the Architect; Python findings are WARN-only per ADR 0006 D6.
Scoped to app/ and tests/ (as in spec 001).

## Evidence: scenario-to-behavior spot check

command: manual read of specs/002-bilingual-emergency-keywords/20-acceptance/{AC-002-normalization.md,AC-002-success-rate.md,AC-002-gas-smell.md} against tests/acceptance/test_ac_002_{urgency,report}.py
exit: 0
at: 2026-11-24T15:00:42Z

- AC-002-01/02/03: inputs "hay una inundacion en el sotano", "INUNDACIÓN EN LA COCINA", "se esta saliendo el agua del calentador" with urgency SOON (classify() default) assert is_emergency is True — matches Given/When/Then.
- AC-002-32: entries BOOKED/None/None → asserts booking_success_rate == 1.0, calls_without_outcome == 2, calls == 3 — matches exactly.
- AC-002-33: two None entries → rate 0.0, calls_without_outcome 2 — matches.
- AC-002-04..11: gas phrases assert is_emergency True and safety_instruction == SAFETY_INSTRUCTION — matches.
No false greens found.

## Task 4 (structural, no scenario) — code reading

- grep -rn "huele a gas\|inundacion" app/ → only app/domain/urgency.py:29, :41 (plus its .pyc). PASS.
- All phrases live in module-level frozensets _GAS_SMELL_PHRASES, _EMERGENCY_PHRASES, _NO_AC_PHRASES, _HEAT_WORDS in urgency.py.
- urgency.py imports: re, unicodedata, app.domain.caller, app.domain.enums, app.domain.outcomes — no repositories/services/api/I/O. classify_urgency is pure. PASS.

## No unaccounted behavior

Finding: none. Diff (14 files, +113/-27) traces to tasks: urgency.py → T1-3,7; caller.py/schemas/calls.py gas_leak_suspected → T7; call_log domain/model/sqlite + end_of_call from_event(backend_outcome=result.status) → T5; report.py/schemas/reports.py → T6. Test edits to spec-001 assertions are the 4 human-authorized rewrites in 45-decisions.md.

## Verdict

**PASS** — every gate ran, no findings. Failing gate IDs: none. Routing: n/a. WARNs (design-principles, 11) flagged to the Architect.

## Raw log: full test suite

command: uv run pytest -rs
exit: 0
at: 2026-11-24T14:59:55Z

........................................................................ [ 34%]
........................................................................ [ 68%]
...................................................................      [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/fastapi/testclient.py:1
  /home/dbueno/projects/recepcionista-ai/.venv/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
211 passed, 1 warning in 3.01s

## Post-PR CI check

### Round 1 (phase 2, SPEC_PHASE2_RETRIES=0)

PR: https://github.com/RexiAI/recepcionista-ai/pull/9 — head 72c16bc670779c03bf2519adb2123b49df66ce4d (confirmed via `gh pr view 9 --json headRefOid`)

command: gh pr checks 9 --repo RexiAI/recepcionista-ai --watch ; gh pr checks 9 --repo RexiAI/recepcionista-ai --json name,state,bucket,workflow,link
exit: 0
at: 2026-11-24T15:03:37Z

| Check | Workflow | bucket | Result |
|---|---|---|---|
| Unit Tests (138539404631) | CI | pass | PASS |
| Integration Tests (138539757058) | CI | pass | PASS |
| Contract Tests (138539584963) | CI | pass | PASS |
| Lint & Format (138539404818) | CI | pass | PASS |
| Typecheck (138539403784) | CI | pass | PASS |
| Security Scan (138539404533) | CI | pass | PASS |
| security / CodeQL SAST (138539350818) | Security scans | pass | PASS |
| security / Trivy Filesystem Scan (138539351259) | Security scans | pass | PASS |
| Build & Release (138539891475) | CI | skipping | not a fail (main-only job) |
| Docker Build & Push (138539893530) | CI | skipping | not a fail (main-only job) |

command: gh api repos/RexiAI/recepcionista-ai/commits/72c16bc670779c03bf2519adb2123b49df66ce4d/check-runs
exit: 0
Check runs with conclusion == "failure": none.

Failing check IDs: none. Last log excerpt: n/a (no failure).
Round 1 verdict: **PASS** — CI green; phase-2 budget unused (0/3).

## Quality gates

# 002 — Report (stage 5a, Mutation Runner)

Pipeline mode: full. Autopilot: false. Tier: mvp. Stack: Python/FastAPI.
Branch: spec/002-bilingual-emergency-keywords.

## Verifier verdict (carried forward)

PASS — `25-verification.md`, phase 1, attempt 1, 211 passed, 0 findings.

## Mutation score

skipped — mvp tier (mutation testing is a production-tier gate per
`docs/spec-pipeline/coder.md §Conformance tiers`; no mutation run performed,
no survivors, no mutation-kill tests written).

## Complexity summary

Gate: ruff mccabe max-complexity = 6 (C901) over app/ and tests/, plus mypy
over 55 source files — all passed (Verifier evidence). Refactorer output
unchanged. Design-principles gate: 0 FAIL, 11 WARN (8 app, 3 tests;
duplication/isinstance/>3-parameter hints, Python WARN-only per ADR 0006 D6),
flagged here for the human reviewer; none block.

## Equivalent mutants

none — mutation skipped.

## Final test status

command: uv run pytest -rs
exit: 0
at: 2026-11-24T14:59:55Z
Test-run hash: 762aa112c1c1beb13529991356de4c44daee4f0149836776a425c438ebd5e477
reused-from: 25-verification.md §Evidence: full test suite (test-run hash 762aa112c1c1beb13529991356de4c44daee4f0149836776a425c438ebd5e477)

Result: 211 passed, 1 warning (third-party Starlette deprecation).

Reuse check:

command: .standards/scripts/test-run-reuse.sh --check specs/002-bilingual-emergency-keywords/25-verification.md
exit: 0
at: 2026-11-24T15:01:03Z

REUSE 762aa112c1c1beb13529991356de4c44daee4f0149836776a425c438ebd5e477

## Remediation record

none — no BLOCK occurred. `25-verification.md` shows a single phase-1
attempt (attempt 1) resolving as PASS; no phase-2 or phase-3 attempts yet.

## Human decisions (from `45-decisions.md`)

- Pipeline mode: full (classifier; app/ paths changed). At 2026-11-24T14:55:30Z.
- Four authorized test-assertion rewrites (TESTING.md §Tests That Encode a
  Defect), human-authorized 2026-11-24: `test_ac_001_35_report_computes_booking_success_rate`,
  `test_ac_001_36_report_is_exposed_over_http_and_cli`,
  `tests/unit/services/test_report.py::test_success_rate_counts_only_booked_calls`,
  `tests/unit/api/test_reports.py::test_empty_database_reports_zeros`.
  Reason: old assertions encoded the vendor-reported booking success rate;
  task 6 mandates the backend-sourced rate. Scenario IDs preserved.
  Revert with task 6.
- AC-002-28 webhook contract: kept 404 CALL_SESSION_NOT_FOUND for end-of-call
  without a session (never logged); verified at `CallLogEntry.from_event`.
  Follow-up spec may accept-and-log with `backend_outcome` null.

## Verdict

GREEN. Nothing committed or pushed; no thresholds changed.

PR: https://github.com/RexiAI/recepcionista-ai/pull/9
Commits: 5 (+ this record commit)

## 40-deploy.md

# 40-deploy.md — Deploy verification

Repo classification: non-frontend (Python/FastAPI backend)

## Classification check
command: ls vercel.json package.json .vercel; git ls-files | grep -i -E "vercel|ci-nextjs"
exit: 0 (no vercel.json, no package.json, no .vercel, no Vercel Git integration signal)
at: 2026-11-24T15:04:04Z

Deploy URL: n/a
Build status: skip
Health check status: skip
E2E verdict: skip
Timestamp: 2026-11-24T15:04:04Z
Phase-3 attempts: 0
PR: https://github.com/RexiAI/recepcionista-ai/pull/9 (head 72c16bc)
No vercel deploy was run.

Verdict: SKIPPED — Non-frontend repo — deploy verification not applicable

## 45-decisions.md

Condition: Pipeline mode for /home/dbueno/projects/recepcionista-ai/specs/002-bilingual-emergency-keywords
Options: lite, full
Chosen: full
Why: classifier: 16 named path(s) include 'app/', outside docs/, specs/, *.md and scripts/
Reversibility: append a new entry with an explicit lite or full token
At: 2026-11-24T14:55:30Z


## Human authorization — rewritten test assertions (TESTING.md §Tests That Encode a Defect)

Condition: Coder rewrote 4 spec-001 tests asserting the vendor-reported booking success rate, replaced by spec 002 task 6.
Options: authorize; review diffs first
Chosen: authorize (human, 2026-11-24)
Why: assertions encode the old vendor-sourced rate; task 6 mandates the backend-sourced rate. Tests: test_ac_001_35_report_computes_booking_success_rate, test_ac_001_36_report_is_exposed_over_http_and_cli, tests/unit/services/test_report.py::test_success_rate_counts_only_booked_calls, tests/unit/api/test_reports.py::test_empty_database_reports_zeros. Scenario IDs preserved.
Reversibility: revert the test changes with task 6.
At: 2026-11-24T14:58:47Z

## Human decision — AC-002-28 webhook contract

Condition: end-of-call webhook for a call with no session (no /outcome) returns 404 CALL_SESSION_NOT_FOUND, so it is never logged.
Options: keep 404; accept and log with backend_outcome null
Chosen: keep 404 (human, 2026-11-24)
Why: no API contract change; AC-002-28 is verified at CallLogEntry.from_event.
Reversibility: follow-up spec can accept-and-log.
At: 2026-11-24T14:58:47Z
