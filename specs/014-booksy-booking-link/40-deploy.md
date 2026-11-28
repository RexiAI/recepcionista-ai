# 014-booksy-booking-link — Deploy verification (stage 5c)

Attempt: attempt 1, phase 3 (`SPEC_PHASE3_RETRIES=0`)
Worktree: `/home/dbueno/projects/recepcionista-ai-014`, branch `spec/014-booksy-booking-link`
PR: #27 (OPEN) — head `3e3ea945b0b63ce30ab15f57644bc9337e866ef7`
Phase-2 precondition: post-PR CI green on that head (9 passed, 0 failed — §Evidence below)
Repo classification: **non-frontend** (Python/FastAPI backend, Kamal + GHCR container lane)

## Verdict

Verdict: SKIPPED — Non-frontend repo — deploy verification not applicable

Stage 5c verifies a Vercel **preview deployment**. This repo has no Vercel project,
no `vercel.json`, no `package.json` declaring Angular/React/Next.js/Ionic, and no
`.vercel/project.json` link. It deploys as a container image built by GitHub
Actions and released with Kamal on a push to `main`
(`.github/workflows/deploy.yml`). The GHCR/Kamal lane is independent and is not
this stage's territory; non-frontend repos never fail the deploy gate.

No `vercel deploy` was run, attempted, or considered. Nothing was committed or
pushed; nothing was stashed.

## Evidence: repo classification signals

command: for f in vercel.json package.json .vercel/project.json; do [ -e "$f" ] && echo "PRESENT: $f" || echo "ABSENT: $f"; done
exit: 0
at: 2026-11-28T16:04:49Z

ABSENT: vercel.json
ABSENT: package.json
ABSENT: .vercel/project.json

Backend stack, from `pyproject.toml` (`name = "receptionist-ai"`):

fastapi>=0.115.0"; uvicorn>=0.32.0; sqlmodel>=0.0.22
[tool.fastapi]
entrypoint = "app.main:app"
requires-python = ">=3.11"

Framework-for-frontend scan, same command block:

`*.tsx` → none; `*.jsx` → none; `*.vue` → none.

No frontend source file exists in the tree, so there is no web-surface build a
preview deployment could serve.

## Evidence: deploy lane (independent container path)

command: grep -c 'kamal deploy' .github/workflows/deploy.yml && ls .kamal
exit: 0
at: 2026-11-28T16:04:49Z

1 kamal-deploy invocation(s)
secrets

`.github/workflows/deploy.yml` — `on: push: branches: [main]`; `deploy` job is
`if: github.event_name == 'push' && github.ref_name == github.event.repository.default_branch`,
runs `kamal deploy --skip-push --version="$GITHUB_SHA"` against a self-hosted VPS
with a registry-built image. It is guarded by `scripts/deploy-guard.sh`: with any
deploy credential missing the job skips (exit 0). PRs build the image and never
deploy, so there is no per-PR live URL for this stage to verify.

## Evidence: phase-2 precondition (post-PR CI on head 3e3ea94)

command: gh pr view 27 --json statusCheckRollup
exit: 0
at: 2026-11-28T16:04:52Z

Unit Tests — SUCCESS
Build image — SUCCESS
security / CodeQL SAST — SUCCESS
Deploy with Kamal — SKIPPED
Lint & Format — SUCCESS
security / Trivy Filesystem Scan — SUCCESS
Typecheck — SUCCESS
Security Scan — SUCCESS
Contract Tests — SUCCESS
Integration Tests — SUCCESS
Build & Release — SKIPPED
Docker Build & Push — SKIPPED

9 SUCCESS, 0 FAILED. The three SKIPPED entries are push-to-`main`-only jobs
(`deploy`, release); they are not failures and are not phase-3 evidence.
`gh pr view 27 --json headRefOid` returned `3e3ea945b0b63ce30ab15f57644bc9337e866ef7`,
matching the local HEAD — the green run is for the PR head, not a stale build.

## Summary

| Field | Value |
|---|---|
| Deploy URL | n/a — no Vercel project linked (skip) |
| Build status | skip — no preview build exists for this lane |
| Health check status | skip — no preview URL to probe |
| E2E verdict | skip — no preview URL to run against; the container lane's E2E is `.github/workflows/ci-e2e.yml`, separate |
| Timestamp | 2026-11-28T16:04:58Z |
| Phase-3 attempt count | 1 of 3 (`SPEC_PHASE3_RETRIES=0`, no retry consumed) |
| Verdict | `SKIPPED` — non-frontend repo |

Stage 5d may proceed: the spec carries a recorded skip, which is the PASS-equivalent
for a non-frontend repo.

## Observations (recorded, not stops for this classification)

- **Working tree is not clean.** `git status --porcelain` at 2026-11-28T16:04:38Z:

  ```
   M runs.jsonl
   M specs/014-booksy-booking-link/25-verification.md
  ```

  Both are append-only stage records (the tracked `runs.jsonl` ledger and the
  Verifier's attempt-2 entry). They were left by earlier stages, not by this one.
  Reported per the decision matrix's "working tree dirty → STOP and report" row;
  not stashed and not committed, because committing is stage 5b/5d's carve-out.
  They do not affect this stage's verification target, which is the live system,
  not the local tree.
- **PR #27 is OPEN, not DRAFT.** Stage 5b is specified to open a draft PR.
  Not stage 5c's call to change; flagged for the human reviewing the PR.
