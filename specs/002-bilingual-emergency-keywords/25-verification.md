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
