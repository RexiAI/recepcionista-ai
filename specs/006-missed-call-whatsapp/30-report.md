# Report — spec 006 missed-call WhatsApp

Stage 5a (Mutation Runner). Branch: spec/006-missed-call-whatsapp. Mode: full. Tier: mvp.

## Verifier verdict (carried forward)

PASS, attempt 1, phase 1 (`25-verification.md`). Failing gate IDs: none.

## Mutation score

skipped — mvp tier (mutation testing is a production-tier gate; docs/spec-pipeline/mutation-runner.md, coder.md §Conformance tiers). No mutation run, no survivors, no new tests added.

## Equivalent mutants

none (no mutation run).

## Complexity summary (carried from Refactorer / Verifier re-check)

- ruff C901 max-complexity 6: exit 0, "All checks passed!"
- check-code-principles.sh: 0 FAIL, 53 WARN (flagged to Architect). Heuristic CC WARNs on meta_inbound._reply_id (10), _profile_name (7), whatsapp_booking._price_line (7) are approximate; real linter passes. DRY WARNs: meta_webhooks.py:52 JSON-parse block, whatsapp_booking.py:74 choice-lookup block (review hints).
- 5 Hypothesis properties in tests/property/test_whatsapp_properties.py.

## Final test status

command: uv run pytest
exit: 0
at: 2026-11-26T11:35:35Z
Test-run hash: 3320e7d552d79908019a569156b9a358d306ab8dd61afcc3adfa573294378d7c
reused-from: 25-verification.md §Evidence: full test suite (test-run hash 3320e7d552d79908019a569156b9a358d306ab8dd61afcc3adfa573294378d7c)

470 passed, 1 warning. Reuse check: `scripts/test-run-reuse.sh --check specs/006-missed-call-whatsapp/25-verification.md` → exit 0, `REUSE 3320e7d5…78d7c` (tree unchanged; no tests written by this stage).

## Remediation record

none. No BLOCK occurred. `25-verification.md` shows attempt 1 PASS (SPEC_PHASE1_RETRIES=0, SPEC_PHASE2_RETRIES=0).

## Out-of-scope findings — proposed follow-up spec (not fixed here)

From the Verifier's security notes:
1. Meta webhook: add a body-size cap before JSON parse (`meta_webhooks.receive` parses before the per-tenant signature check; docs/SECURITY.md §Internal and Machine-Facing Endpoints).
2. Multi-entry payload: a later entry with a bad signature raises 403 after earlier entries were already processed (partial processing); validate all entries before processing any.
3. Sanitize the logged unknown `phone_number_id` (log-injection hygiene).

## PR Opener reminder

Spec-003 test AC-001-13 was legitimately changed (human-authorized, Task 1); the PR/commit body must record which assertion changed and why (TESTING.md §Tests That Encode a Defect step 6).

PR: https://github.com/RexiAI/recepcionista-ai/pull/13 (draft); commits on branch: 9 (8 task commits + this record commit)
