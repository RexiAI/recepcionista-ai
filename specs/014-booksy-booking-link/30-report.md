# Report — 014-booksy-booking-link (stage 5a, Mutation Runner)

Pipeline mode: full (`45-decisions.md`, classifier: 20 named paths include `app/`).
Conformance tier: **`mvp`** (`README.md` line 8, `Conformance tier: mvp`; no production
tier declared — `check-code-principles.sh` auto-detects the same value).
Branch `spec/014-booksy-booking-link`, base HEAD `47f0487` (merge-base with `origin/main`
is the same commit). Worktree `/home/dbueno/projects/recepcionista-ai-014`.

Worktree state at entry: the spec's own change surface is uncommitted by design (the PR
Opener commits at stage 5b), plus `runs.jsonl` gate telemetry. Nothing was stashed,
committed, or pushed by this stage.

## Verifier verdict (carried forward)

**PASS** — `25-verification.md`, `Attempt: attempt 1, phase 1`
(`SPEC_LOOP_COUNT=0`, `SPEC_PHASE1_RETRIES=0`, `SPEC_PHASE2_RETRIES=0`). This stage ran
only after reading that verdict.

Warnings carried, recorded, not stops and not re-run here:

- **W1 test-suite**: 1 skipped —
  `tests.unit.test_s008_repo_hygiene::test_s008_ac_008_07_recipient_phone_absent_from_tracked_files`
  ("missing env var(s): E2E_RECIPIENT_PHONE"). Pre-existing spec 008 env guard
  (AC-008-08 asserts the skip); file unmodified by spec 014. The Verifier's targeted
  re-run with a fresh dummy value `E2E_RECIPIENT_PHONE=+34900000000123` → 1 passed
  (2026-11-28T14:39:07Z).
- **W2 design-principles**: 0 FAIL, 99 WARN (exit 0) — Python findings are WARN-only at
  `mvp` tier per ADR 0006 D6. One WARN grew because of this spec:
  `app/core/tenant_config.py` god-file heuristic now 322 lines / 20 methods (HEAD: 304 /
  18), from the Task 1 field + validator and the Refactorer's `_routing_problems` /
  `_price_problems` split. The file was already over the >15-method hint before this
  spec; flagged to the Architect as a follow-up candidate (extracting the URL rule into
  its own module would not remove the field).
- **W3 complexity**: `ruff` C901 on `app tests` and on every changed file is clean;
  `mypy --strict app tests` clean. No new complexity finding.

## Mutation score

**skipped — `mvp` tier.** Mutation testing is a `production`-tier gate
(`docs/spec-pipeline/coder.md §Conformance tiers`; `docs/TESTING.md §Mutation Testing`).
No scope pass and no survivor pass were run, and no mutation-killing test was written.

command: .standards/scripts/check-code-principles.sh --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["tier"])'
exit: 0
at: 2026-11-28T14:42:02Z

mvp

Supporting facts for the skip (not gate evidence, recorded so the decision is auditable):

- No mutation tooling is configured in this repo. There is no `stryker.config.{mjs,cjs,js,json}`,
  no `package.json` (JS/TS lane), no `reports/mutation/mutation.json` to consume, and no
  `mutmut` in `pyproject.toml` or `uv.lock`. The Python lane's documented tool is `mutmut`,
  and `.github/workflows/ci-python.yml` states it "is a production-tier gate and is
  deliberately NOT wired into this pipeline" (repo is single-service, `mvp` tier).
- The requested change surface, for the record only — four production files changed vs
  base `47f0487` (`git diff --stat 47f0487 -- app/` → 4 files, 42 insertions, 9 deletions):
  `app/core/tenant_config.py`, `app/domain/message_catalog.py`,
  `app/services/slot_offer.py`, `app/services/followup.py`.
- Because the stage is skipped entirely at this tier, the "two passes, then stop" budget
  (`docs/spec-pipeline/mutation-runner.md §Bounded runs`) consumed zero passes. No
  threshold verdict is implied: there is no scoped score to report, and none is presented
  as one.

## Equivalent mutants

none — no mutation run (the `mvp`-tier skip above). No survivor was ever observed, so no
mutant was classified as equivalent and no un-killable-mutant reason is owed.

## Complexity summary (carried from the Refactorer, re-checked by the Verifier)

command: uv run ruff check --select C901 app tests
exit: 0
at: 2026-11-28T14:33:48Z

All checks passed!

command: .standards/scripts/check-code-principles.sh --json
exit: 0
at: 2026-11-28T14:32:36Z

{ "tier": "mvp", "fails": [], "warns": [ … 99 entries … ] }

- Cyclomatic complexity: `ruff` C901 clean (`[tool.ruff.lint.mccabe] max-complexity = 6`),
  tree-wide and per changed file. `mypy --strict app tests` clean (310 source files).
- Refactorer's behaviour-preserving work in `app/core/tenant_config.py`: `_routing_problems`
  narrowed, `_price_problems` extracted, `_whatsapp_problems` yields from both — same
  conditions, same messages, same order; verified against the HEAD body line by line by the
  Verifier (`25-verification.md §Evidence: unaccounted behavior`).
- Duplication / design WARNs: the 99 WARN entries are pre-existing, tree-wide signals; none
  is a FAIL and none blocks at `mvp` tier. The single WARN that grew from this spec is the
  `tenant_config.py` god-file heuristic (W2 above).
- No complexity figure changed between the Verifier's re-check and this stage — this stage
  modified no production or test file.

## Final test status

No test file and no production file was added or modified by this stage (`mvp` tier → no
mutation-kill work), so the Verifier's full-suite run is reusable on an exact worktree-hash
match. Decision per `docs/spec-pipeline/mutation-runner.md §Full suite, one final time`,
exit-0 branch: the suite is **reused, not re-executed**. The run did happen, then; its
values are carried verbatim:

command: .standards/scripts/agent-test-summary.sh --run /tmp/pipeline/014-booksy-booking-link-verifier-test-suite.log -- uv run pytest
exit: 0
at: 2026-11-28T14:31:53Z
reused-from: 25-verification.md §Evidence: full test suite (test-run hash a9739974f61e823a6a1f6edbafbf3663282bfc6ea65eb7b2f632bd0dd960e4eb)
Test-run hash: a9739974f61e823a6a1f6edbafbf3663282bfc6ea65eb7b2f632bd0dd960e4eb

SUMMARY: mode=run exit=0 signal=0 log_lines=16 log=/tmp/pipeline/014-booksy-booking-link-verifier-test-suite.log
1076 passed, 1 skipped, 28 deselected in 401.99s (0:06:41)
SKIPPED [1] tests/unit/test_s008_repo_hygiene.py:27: missing env var(s): E2E_RECIPIENT_PHONE
(The skip is W1 above: pre-existing spec 008 env guard; the Verifier's targeted re-run with
`E2E_RECIPIENT_PHONE=+34900000000123` passed. 28 deselected = the pyproject `-m 'not e2e'`
exclusion, with `--strict-markers` active.)

Reuse-decision evidence:

command: .standards/scripts/test-run-reuse.sh --check specs/014-booksy-booking-link/25-verification.md
exit: 0
at: 2026-11-28T14:41:33Z

REUSE a9739974f61e823a6a1f6edbafbf3663282bfc6ea65eb7b2f632bd0dd960e4eb

Command run in the same pass, `scripts/test-run-reuse.sh --print-hash` →
`a9739974f61e823a6a1f6edbafbf3663282bfc6ea65eb7b2f632bd0dd960e4eb`, identical to the
recorded hash. No `tree-changed-during-run` finding: the hash was taken against the same
tree the Verifier's suite ran on, and this stage changed nothing before the check (no
production file, no test file). This report was written *after* the check; `30-report.md` is
not a fingerprint-excluded path, so a subsequent re-check would legitimately return
`RERUN` — the fail-safe direction (a redundant run, never a skipped one). The reuse
decision above was made against the tree as it stood, which matched exactly.

## Remediation record

- **Phase 1 (pre-PR loop): none.** This stage raised no BLOCK. Carried forward from
  `25-verification.md`: `Attempt: attempt 1, phase 1 (SPEC_LOOP_COUNT=0,
  SPEC_PHASE1_RETRIES=0, SPEC_PHASE2_RETRIES=0)`; telemetry
  `"outcome":"pass","loopCount":0,"phase1Retries":0,"phase2Retries":0`. There is no attempt
  entry at attempt ≥2 to resolve, and no BLOCK was resolved at any attempt count.
- **Phase 2 (post-PR loop): none.** No post-PR CI loop has run at this stage.
- **Phase 3 (deploy verification): none.** Stage 5c owns it; this is not a deploy lane.

## Warnings and follow-ups recorded, not fixed

- **W1 / W2 / W3** as carried above. W2's follow-up: extract a module for
  `tenant_config.py` URL/price/WhatsApp config validation to shrink the 20-method god-file
  signal; note that extracting the URL rule alone does not remove the `booking_url` field.
- **Verifier observation (out of scope, recorded not fixed)**: a slot token minted *before*
  `booking_url` was added to a tenant's config can still reach
  `BookingConfirmationService.select`/`confirm` and then `calendar.book`. The spec's stated
  rule covers every caller of `SlotOfferService.offer` (the gate is there); this is
  pre-existing spec 007 behaviour with a config-change race, not a Task 3 violation.
  Propose a follow-up spec if stale tokens must be invalidated on config change.

## PR

PR: https://github.com/RexiAI/recepcionista-ai/pull/27 (draft, base `main`, head
`spec/014-booksy-booking-link`, 4 task commits)
At: 2026-11-28T14:43:42Z
