# 25 — Verification: 010-selfhosted-voice

Attempt 1, phase 1 (full run). Mode: full. SPEC_LOOP_COUNT=0 SPEC_PHASE1_RETRIES=0 SPEC_PHASE2_RETRIES=0.
Worktree: /tmp/opencode/ra-010, branch spec/010-selfhosted-voice. Working tree carries the uncommitted spec-010 implementation (expected pre-PR; .standards bumped to 4c9d350 intentionally).

**Verdict: PASS** — every gate ran, exit 0, no FAIL findings. Failing gate IDs: none. WARNs flagged to the Architect (below).

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --spec 010-selfhosted-voice --json
exit: 0
at: 2026-11-27T09:32:35Z

{
  "checks": [1, 2],
  "passes": ["AC-001-01 — traced to a test", "AC-001-02 — traced to a test", "AC-002-01 — traced to a test", "AC-002-02 — traced to a test", "AC-002-03 — traced to a test", "AC-002-04 — traced to a test", "AC-002-05 — traced to a test", "AC-002-06 — traced to a test", "AC-002-07 — traced to a test", "AC-002-08 — traced to a test", "AC-002-09 — traced to a test", "AC-002-10 — traced to a test", "AC-003-01 — traced to a test", "AC-003-02 — traced to a test", "AC-003-03 — traced to a test", "AC-004-01 — traced to a test", "AC-004-02 — traced to a test", "AC-005-01 — traced to a test", "AC-005-02 — traced to a test", "AC-005-03 — traced to a test", "AC-005-04 — traced to a test", "AC-005-05 — traced to a test", "AC-005-06 — traced to a test", "AC-005-07 — traced to a test", "AC-005-08 — traced to a test", "AC-006-01 — traced to a test", "AC-006-02 — traced to a test", "AC-006-03 — traced to a test", "AC-006-04 — traced to a test", "AC-007-01 — traced to a test", "AC-007-02 — traced to a test", "AC-007-03 — traced to a test", "AC-007-04 — traced to a test", "AC-007-05 — traced to a test", "AC-008-01 — traced to a test", "AC-008-02 — traced to a test", "AC-008-03 — traced to a test", "AC-008-04 — traced to a test", "AC-008-05 — traced to a test", "AC-008-06 — traced to a test", "AC-008-07 — traced to a test", "AC-009-01 — traced to a test", "AC-009-02 — traced to a test", "AC-009-03 — traced to a test", "AC-009-04 — traced to a test"],
  "fails": []
}

Reconciliation: 45 scenario headings in 20-acceptance/ (AC-001..AC-009, incl. AC-008-07) = 45 passes, 0 fails — matches the Specifier's count of 45.
Collision check (IDs shared with archived specs): every one of the 45 IDs has a `test_s010_ac_NNN_NN` test (grep of `def test_s010_` names: all 45 present). Two extra s010 test names, `test_s010_ac_001_03_slow_ttft_documents_the_groq_option` and `test_s010_ac_004_03_no_provider_branching_in_selection`, carry IDs with no scenario in 20-acceptance/; they trace to 10-tasks.md Task 1 bullet "If measured TTFT p95 > 800 ms … groq" and Task 4 bullet "Switching provider requires only a YAML change". WARN (naming), not a FAIL.

## Evidence: full test suite

command: uv run pytest -q
exit: 0
at: 2026-11-27T09:24:47Z
Test-run hash: 63c30555476a00a8d4bf2e6cda22bdf34c7b8f6ce0a86089c95520e221350081

SUMMARY: mode=run exit=0 signal=0 log_lines=17 log=/tmp/pipeline/010-verifier-suite.log
Pre-run hash identical (63c30555…0081) — tree unchanged during run.
Real count (re-run with summary line, `uv run pytest -o addopts="" -q -p no:warnings`, exit 0, 2026-11-27T09:31:38Z): `786 passed in 120.73s (0:02:00)` — 0 failed, 0 skipped. Claim "786 green" confirmed.
full log: §Raw log: full test suite

## Evidence: complexity gate

command: uv run ruff check --select C901 <36 changed/new app/*.py files vs origin/main> (pyproject: mccabe max-complexity = 6)
exit: 0
at: 2026-11-27T09:31:38Z

All checks passed!

command: uv run ruff check .
exit: 0
at: 2026-11-27T09:31:38Z

All checks passed!

command: uv run bandit -q -r app/
exit: 0
at: 2026-11-27T09:31:38Z

(no output — no issues)

command: uv run mypy app
exit: 0
at: 2026-11-27T09:31:39Z

Success: no issues found in 119 source files

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh --json
exit: 0
at: 2026-11-27T09:31:39Z

{"tier":"mvp","gates":["complexity","dry","yagni","solid","component-per-file","property-tests","comments","naming","null-discipline"],"fails":[], "warns":[84 entries]}
FAIL lines: none.
WARN lines on files changed/added by spec 010 (verbatim):
WARN: Cyclomatic complexity >6 (python): ./app/services/booking_tools.py:107:121:_find_slots:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/core/tenant_config.py:255:263:_routing_problems:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/adapters/voice/selfhosted/llm.py:104:118:build:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: SRP: possible god file (python) — ./app/services/voice_session.py: 176 lines, 16 methods (split by responsibility)
WARN: SRP: possible god file (python) — ./app/core/tenant_config.py: 304 lines, 18 methods (split by responsibility)
WARN: SRP: possible god file (python) — ./app/core/tenant_factories.py: 145 lines, 18 methods (split by responsibility)
WARN: SRP: possible god file (python) — ./app/domain/ports.py: 102 lines, 16 methods (split by responsibility)
WARN: LSP: 5 isinstance checks in one file (python) — ./app/services/booking_tools.py (suggests broken substitutability or type dispatch)
WARN: Naming: more than three parameters (__init__) (./app/adapters/voice/selfhosted/llm.py:28)
WARN: Naming: more than three parameters () (./app/adapters/voice/selfhosted/llm.py:68)
WARN: Naming: more than three parameters (_check_signature) (./app/api/routers/twilio_webhooks.py:59)
WARN: Naming: more than three parameters (_check_signature) (./app/api/routers/twilio_webhooks.py:105)
WARN: Naming: more than three parameters (Factories) (./app/core/tenant_factories.py:136)
WARN: Naming: more than three parameters () (./app/core/tenant_loader.py:19)
WARN: Naming: more than three parameters (send_buttons) (./app/domain/ports.py:60)
WARN: Naming: more than three parameters (send_list) (./app/domain/ports.py:62)
WARN: Naming: more than three parameters (record_call) (./app/domain/ports.py:100)
WARN: Naming: more than three parameters (record_call) (./app/repositories/voice_usage.py:18)
WARN: Naming: more than three parameters (_add_seconds) (./app/repositories/voice_usage.py:36)
WARN: Naming: more than three parameters (_book) (./app/services/booking_tools.py:141)
WARN: Naming: more than three parameters (record_first_response) (./app/services/first_response.py:43)
WARN: Naming: more than three parameters (report_first_response) (./app/services/first_response.py:49)
WARN: Naming: more than three parameters (should_connect) (./app/services/selfhosted_inbound.py:27)
WARN: Naming: more than three parameters (handle) (./app/services/selfhosted_inbound.py:31)
(Remaining 62 WARNs are on files untouched by this spec.) Note: heuristic CC WARNs (_find_slots CC=8, _routing_problems CC=8, llm build CC=7) are contradicted by the real linter (ruff mccabe max 6, exit 0); per ADR 0006 the heuristic is warn-phase. Flagged to Architect.
Property tests: 5 `@given` properties in tests/property/test_s010_selfhosted_properties.py (claim "5 properties" confirmed).

## Evidence: scenario-to-behavior spot check

command: manual read of scenario vs test assertions (AC-008-07, AC-005-06), both tests passed in the suite run above
exit: 0
at: 2026-11-27T09:33:00Z

AC-008-07 (remaining 400 s, media URL unset → 503 MEDIA_STREAM_NOT_CONFIGURED, no <Stream>): test_s010_ac_008_07 sets media_url=None, uses 5000 of 5400 s (90 min plan → 400 s remaining), asserts status 503, code MEDIA_STREAM_NOT_CONFIGURED, "<Stream" not in body. Matches Given/When/Then.
AC-005-06 (duplicate book_slot returns first booking, book called once): test_s010_ac_005_06 calls book_slot("s1") twice after find_slots, asserts first == second and len(calendar.booked) == 1. Matches.

## Finding: no unaccounted behavior

- Merged-test changes vs origin/main (`git diff --stat origin/main -- tests`): exactly 2 files, both authorized in 10-tasks.md §Authorized changes: tests/acceptance/test_s003_ac_008_remove_retell_vapi.py (AC-008-05 vendor map now {"in_memory","selfhosted"}) and tests/property/test_s005_admin_properties.py (`@settings(deadline=None)` on wrong-password property). No other merged test changed.
- Task 1 evidence: docs/research/voz-ia-self-hosted.md §Verificación spec 010 cites sources (api-docs.deepseek.com pricing + thinking_mode, twilio.com/en-us/voice/pricing/es), dates 2026-11-27, TTFT p50 507 ms / p95 752 ms n=24; Twilio ES inbound recorded as NO PUBLICADO. Secret-pattern grep (sk-, gsk_, AKIA, Twilio SID, 40+ char tokens) on doc and config/tenants/example.yml: no hits beyond a GitHub URL.
- No real media pipeline claimed: app/ has no Pipecat/Deepgram streaming/WebSocket implementation; only `SttVendor = Literal["deepgram"]` config, the env-supplied stream URL, and the 503 when unset — consistent with 10-tasks.md §Out of scope (→ spec 011).
- WARN: two s010 test names use non-scenario IDs (AC-001-03, AC-004-03); behavior traces to Task 1 / Task 4 bullets. Suggest renaming in a follow-up; not a gate failure.

## Gate summary

| Gate | Exit | Result |
|---|---|---|
| traceability | 0 | PASS (45/45) |
| test-suite | 0 | PASS (786 passed, 0 skipped) |
| complexity (ruff C901 ≤6, ruff, bandit, mypy) | 0 | PASS |
| design-principles | 0 | PASS (0 FAIL, WARNs flagged) |
| spot-check | — | PASS |
| unaccounted | — | PASS (1 naming WARN) |

Verdict: **PASS**. Failing gate IDs: none.

## Raw log: full test suite

command: uv run pytest -q
exit: 0
at: 2026-11-27T09:24:47Z

........................................................................ [  9%]
........................................................................ [ 18%]
........................................................................ [ 27%]
........................................................................ [ 36%]
........................................................................ [ 45%]
........................................................................ [ 54%]
........................................................................ [ 64%]
........................................................................ [ 73%]
........................................................................ [ 82%]
........................................................................ [ 91%]
..................................................................       [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/fastapi/testclient.py:1
  /tmp/opencode/ra-010/.venv/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
