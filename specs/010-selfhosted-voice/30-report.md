# 30 — Report: 010-selfhosted-voice

Mode: full. Tier: mvp. Branch: spec/010-selfhosted-voice.

| Row | Value |
|---|---|
| Verifier verdict (carried forward) | PASS, attempt 1 (`25-verification.md`) |
| Mutation score | skipped — mvp tier (mutation testing is a production-tier gate) |
| Equivalent mutants | none (no mutation run) |
| Complexity summary (carried) | ruff C901 ≤6 PASS on 36 changed files; WARN-only CC>6 heuristics: `_find_slots` CC=8, `_routing_problems` CC=8, `llm.py build` CC=7; design-principles 0 FAIL, WARNs flagged |

## Evidence: mutation score

command: none — skipped, mvp tier
exit: 0
at: 2026-11-27T09:35:13Z

## Evidence: final test status

command: uv run pytest -q   (via scripts/agent-test-summary.sh --run /tmp/pipeline/010-mut-suite.log)
exit: 0
at: 2026-11-27T09:35:13Z
Test-run hash: 63c30555476a00a8d4bf2e6cda22bdf34c7b8f6ce0a86089c95520e221350081
Note: `test-run-reuse.sh --check` returned `RERUN hash-mismatch` (`fatal: Unable to hash .standards` — submodule); suite was therefore re-run. Pre- and post-run hash identical to the Verifier's (tree unchanged). Verifier's count: 786 passed.

## Remediation record

none — no BLOCK occurred. Verifier PASS at attempt 1 (phase 1, 0 retries; SPEC_PHASE1_RETRIES=0, SPEC_PHASE2_RETRIES=0).

## Scope and notes

- Real media pipeline is out of scope for this spec → spec 011.
- DeepSeek TTFT measured on a workstation, not the VPS: p50 507 ms / p95 752 ms.
- Follow-up: rename `test_s010_ac_001_03_slow_ttft_documents_the_groq_option` and `test_s010_ac_004_03_no_provider_branching_in_selection` — their IDs have no scenario in `20-acceptance/` (Verifier WARN, naming).

PR: https://github.com/RexiAI/recepcionista-ai/pull/18 (9 task commits + chore bump + test marker + 1 record commit)
