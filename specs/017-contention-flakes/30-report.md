# 017 — Mutation Runner report (stage 5a)

Spec: `specs/017-contention-flakes/`
Branch: `spec/017-contention-flakes` (HEAD `8a284a7`)
Tier: **`mvp`** — declared at `README.md:8` (`- **Conformance tier: mvp**`), corroborated by
`.standards/scripts/check-code-principles.sh` auto-detection (`"tier": "mvp"` in
`25-verification.md` §Evidence: design-principles gate).
Pipeline mode: **full** (stage 5a not skipped by lite mode; the mutation *test* is skipped by tier, below).
Precondition: `25-verification.md` verdict **PASS**, attempt 1, phase 1 (1090 passed / 1 skipped /
28 deselected, exit 0). Read before any work began.
Environment: worktree `/tmp/opencode/ra-017`, no commit, no push, no PR.

## Evidence: mutation score — skipped by tier

Mutation testing is a `production`-tier gate
(`.standards/docs/CONFORMANCE_TIERS.md` §Tier assignments: "Mutation testing (PiTest / Gremlins /
Stryker) — `production`"). This project declares `mvp`, so the gate is inapplicable, not failed.
No mutation runner is configured in the project and no prior `reports/mutation/mutation.json`
exists, so there was nothing to consume or re-run.

command: grep -in 'conformance tier' README.md && (ls scripts | grep -iE 'mutation|stryker|mutmut' || echo 'no mutation runner script in project') && (grep -riE 'stryker|mutmut|pitest|gremlins' pyproject.toml package.json Makefile 2>/dev/null || echo 'no mutation runner configured') && (test -f reports/mutation/mutation.json && echo 'mutation.json present' || echo 'no reports/mutation/mutation.json')
exit: 0
at: 2026-11-28T18:10:34Z

8:- **Conformance tier: mvp**
no mutation runner script in project
no mutation runner configured
no reports/mutation/mutation.json

**Mutation score: skipped — `mvp` tier.** No scoped score, no whole-tree score, no survivor pass.
No `scripts/run-mutation.sh` invocation was made; none was warranted.

## Equivalent mutants

**None.** No mutation run happened, so no surviving mutant exists to classify. Recorded explicitly
rather than omitted, per the stage contract.

## Evidence: final test status (Verifier run reused, hash-identical tree)

The decision is mechanical (`docs/spec-pipeline/mutation-runner.md` §Full suite, one final time).
Mutation-kill work was out of scope at this tier, so the worktree is byte-identical to the tree the
Verifier tested; the reuse check therefore matched exactly and no test command was executed.

command: .standards/scripts/test-run-reuse.sh --check specs/017-contention-flakes/25-verification.md
exit: 0
at: 2026-11-28T18:10:34Z

REUSE a324da1f51283e6860764edc832d9c92160b82d1742b535bf990a2e790bded1d

Carried forward verbatim from `25-verification.md` §Evidence: full test suite:

command: .standards/scripts/agent-test-summary.sh --run /tmp/pipeline/017-contention-flakes-verifier-test-suite.log -- uv run pytest
exit: 0
at: 2026-11-28T17:43:09Z

1090 passed, 1 skipped, 28 deselected in 485.99s (0:08:05)

reused-from: 25-verification.md §Evidence: full test suite (test-run hash a324da1f51283e6860764edc832d9c92160b82d1742b535bf990a2e790bded1d)

Independent hash recomputation at `2026-11-28T18:10:24Z` returned the same
`a324da1f51283e6860764edc832d9c92160b82d1742b535bf990a2e790bded1d`, and the reuse check
at `2026-11-28T18:10:34Z` agreed. No `tree-changed-during-run` line applies: no run was made by
this stage and the hashes bracketing the Verifier's run were identical in its own record.
The fail-safe direction holds — reuse was granted only on an exact hash match, so a stale record
could only have cost a re-run, never skipped one.

**Final test status: GREEN** — 1090 passed, 1 skipped, 28 deselected, exit 0, timestamp
`2026-11-28T17:43:09Z`. The single skip is the environment-gated
`test_s008_ac_008_07_recipient_phone_absent_from_tracked_files` (`E2E_RECIPIENT_PHONE` unset) in an
unmodified spec-008 module; it matches the spec-008 precedent and is not a spec-017 finding.

## Complexity summary (carried from the Refactorer)

| Measure | Result |
|---|---|
| Design-principles gate | exit 0 — **0 FAIL, 3 WARN** (advisory `naming` only) |
| Complexity (ruff `C90`, `max-complexity = 6`) | clean — `uv run ruff check .` exit 0 |
| Formatting | `uv run ruff format --check .` exit 0 (370 files) |
| DRY / YAGNI / SOLID / component-per-file / comments / null-discipline | no findings |
| Property tests | gate skipped at `mvp` tier (production+); 4 `hypothesis` property tests nevertheless ship in `tests/property/test_s017_readiness_properties.py` and run green in the suite |
| Type check (supporting claim) | `uv run mypy --strict app tests` — 322 files, no issues |

The three WARNs, carried verbatim, are all advisory `naming` heuristics on the new script's
required CLI surface — never blocking, flagged to the Architect and recorded here:

WARN Naming: more than three parameters (add_argument) (./scripts/stress_tests.py:73)
WARN Naming: more than three parameters (add_argument) (./scripts/stress_tests.py:75)
WARN Naming: more than three parameters (run) (./scripts/stress_tests.py:90)

## Root causes fixed (carried from the Coder and `10-tasks.md`)

1. **`server.servers` read before startup** — `tests/support/serving.py:44` read
   `server.servers[0].sockets[0]` while uvicorn creates `self.servers` only inside
   `Server.startup()`, producing `AttributeError: 'Server' object has no attribute 'servers'`
   under load. Fixed by binding an owned `listening_socket()` and taking the port from it
   (`readiness.url_for`), never touching `server.servers`.
2. **Fixed 30 s readiness budget** — `tests/e2e/harness.py` hard-coded 30 s, which `uv run uvicorn`
   startup under CPU load exceeded. Fixed with a configurable deadline (`readiness.deadline_seconds`,
   positive-float validated) resolved per call.
3. **Dead child never detected** — `launch` polled a dead child for the whole deadline. Fixed by
   checking liveness before the HTTP probe (and before any pause), failing fast with the process
   log tail and exit code.
4. **`free_port` check-then-bind TOCTOU** — bind port 0, read it, close it, hand the number to a
   server that may lose the race. Fixed by deleting `free_port`, owning the socket for the whole
   server lifetime, and passing it via `--fd` with `pass_fds`.
5. **`uv run` cost inside the nested pytest** — every launch paid `uv` resolution cost while
   competing for the same 30 s budget. Fixed by launching with the same interpreter
   (`[sys.executable, "-m", "uvicorn", ...]`).

## Stress evidence (before / after)

Recorded as the Coder reported it; the Verifier re-ran every profile and reproduced only the
"after" side.

| Profile | Pre-fix tree | Fixed tree | Source |
|---|---|---|---|
| `--runs 30 --workers 8 --load 48` | **54/60**, 6 failures — `AttributeError: 'Server' object has no attribute 'servers'` at `tests/support/serving.py:44` (plus the two known contention flakes) | **60/60** | `/tmp/opencode/ra-017-logs/stress-before-2.log`; fixed tree re-run exit 0 at `2026-11-28T18:03:48Z` |
| `--runs 10 --workers 4 --load 12` | 60/60 in the Coder's own light run (`stress-before.log`) | **20/20** | Verifier §Evidence: stress proof, re-run (mandated), exit 0 at `2026-11-28T17:52:45Z` |

**Calibration caveat, carried forward from the Verifier:** the Verifier could **not** reproduce the
pre-fix failure — the detached pre-fix worktree passed **20/20** at `workers=4, load=12` and
**60/60** at `workers=8, load=48`. The mechanism is confirmed statically (line 44 of the pre-fix
tree is exactly the `server.servers` dereference, and the log's signature matches it), but the
**before/after statistic is Coder-observed only**, not verifier-reproduced. It is load- and
machine-dependent; the fixed tree passed at every profile tried (no counter-observation). Do not
read the 54/60 as an independently reproduced number.

## Risk notes

- **`--fd` is POSIX-only.** The owned-socket launch (`--fd 0`, `pass_fds=...`) works on Linux/macOS,
  not Windows. This repo's CI and deploy are Linux/bash, so it matches today's targets; a Windows
  developer would need the fallback path. Recorded, not blocking.
- **3 advisory `naming` WARNs** at `scripts/stress_tests.py:73,75,90` — no FAIL, no action.
- **Branch is behind `origin/main` by 2 commits** at report time (`f860a94` spec 014, `102493a`
  spec 016), one more than the Verifier recorded. The Verifier's trial
  `git merge --no-commit origin/main` at `2026-11-28T17:54:40Z` was **clean** (no conflicts), and
  the later `102493a` delta touches no path this branch modifies —
  `comm -12` of the two changed-path sets is empty, mechanically checked in this run. The branch
  is therefore still textually disjoint from `main`; a merge trial was not re-run by this stage.
- The known contention flakes `test_s011_ac_011_35` and `test_s009_ac_009_14` appear in the Coder's
  pre-fix stress failures; they are fixed-tree green in every re-run recorded above.

## Remediation record

**None — no BLOCK occurred.** No gate was re-run to green; no phase-1 or phase-2 budget was
consumed beyond the initial attempt.

Carried forward, not invented:

- `25-verification.md`: **attempt 1 of 3, phase 1, nothing retried** (no BLOCK, no FAIL to relay).
- Orchestrator loop summary (`runs.jsonl`, spec 017 entry, run
  `15a98ec1-7b20-4bea-afef-ed49c70ea484`): `"outcome":"pass"`, `loopCount: 0`,
  `phase1Retries: 0`, `phase2Retries: 0`.

Phase 1: resolved at attempt 1 of 3. Phase 2: not entered. Phase 3: not applicable (stage 5c).

## Verdict

**SKIPPED (mvp tier) — pipeline green.** The mutation gate is inapplicable at this tier, not
failed; the final-test-status requirement is satisfied by the hash-identical reuse of the
Verifier's green run; there are no equivalent mutants to name. No commit, push, or PR was made —
that is stage 5b's job.

| Gate | Value |
|---|---|
| Verifier verdict (carried) | PASS — attempt 1, phase 1, 1090 passed / 1 skipped |
| Mutation score | skipped — `mvp` tier (no tool configured, no prior report) |
| Equivalent mutants | none (no run) |
| Complexity (carried) | 0 FAIL / 3 advisory WARN; ruff `C90` ≤ 6 clean |
| Final test status | GREEN — 1090 passed, 1 skipped, 28 deselected, exit 0 (reused, hash `a324da1f…`) |
| Remediation | none; phase 1 attempt 1 of 3, no BLOCK |
PR: https://github.com/RexiAI/recepcionista-ai/pull/29 (6 commits + merge of origin/main)
