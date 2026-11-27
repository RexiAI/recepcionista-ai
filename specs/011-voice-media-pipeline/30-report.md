# Report — 011-voice-media-pipeline

Pipeline mode: full. Conformance tier: mvp. Branch: spec/011-voice-media-pipeline.

## Verifier verdict (carried forward)

PASS (25-verification.md, re-verification attempt 2, phase 1). Attempt 1 FAILed on `traceability`, `test-suite`, `env-docs`; all three resolved at attempt 2.

## Mutation score

skipped — mvp tier (mutation testing is a production-tier gate, docs/spec-pipeline/coder.md §Conformance tiers). No survivors, no equivalent mutants.

## Equivalent mutants

none (mutation not run).

## Complexity summary (carried from Refactorer / Verifier)

command: uv run ruff check .   (C90 enabled, mccabe max-complexity = 6)
exit: 0
at: 2026-11-27T12:15:18Z

Design-principles gate: 0 FAIL, 98 WARN (spec-011 WARNs listed in 25-verification.md, flagged to Architect). bandit clean.

## Final test status

command: uv run pytest
exit: 0
at: 2026-11-27T12:27:46Z
Test-run hash: 7bf98f277977d2c853ad9fbfb15f9aa3aabf0c2b4046eb6299f3e126468e9e17
result: 853 passed, 5 deselected (own re-run; reuse check returned RERUN exit-nonzero because the recorded first evidence block was attempt 1's failing run). Hash identical before and after the run.

## Remediation record

- Phase 1: BLOCKs `traceability`, `test-suite`, `env-docs` — resolved at phase-1 attempt 2.
- Phase 2: none. Phase 3: none.

## Deviations and follow-ups

- **Python floor 3.11 (ADR 0002):** `requires-python` `>=3.10` → `>=3.11`; mypy `python_version` 3.11; `uv.lock` re-resolved (109 packages; `uv lock --check` exit 0). Follow-up: ruff `target-version = "py310"` is now below the floor and still needs raising.
- **Known voice limitations (to be validated in spec 008):**
  - no barge-in while the LLM is thinking;
  - disclosure-TTS failure is ignored by the caller;
  - Twilio Media Streams signature scheme unverified live;
  - Deepgram and Google providers never run live.
- **Docs added:** ADR 0001–0003, `docs/operations/` (incl. puesta-en-marcha).

PR: https://github.com/RexiAI/recepcionista-ai/pull/19 (10 task commits + docs commit + 1 record commit)
