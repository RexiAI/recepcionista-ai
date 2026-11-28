# AC-008: Scheduled E2E workflow

## AC-008-33 — Triggers are schedule and manual only
Given `.github/workflows/ci-e2e.yml`
When its `on:` block is read
Then it contains `schedule` and `workflow_dispatch` only
And no `pull_request` or `pull_request_target`
And top-level `permissions` is `contents: read`

## AC-008-34 — Actions pinned to SHAs
Given every `uses:` line in the workflow
Then each ref is a 40-character hex SHA followed by a `# v` version comment

## AC-008-35 — Secrets reach the job only via env
Given the job `env:` block
Then every env var of the contract in `10-tasks.md` is mapped from `secrets.<SAME_NAME>`
And no `run:` body contains `${{ secrets.`
And `E2E_REQUIRED` is mapped from `vars.E2E_REQUIRED`

## AC-008-36 — No secrets ⇒ clean skip
Given none of the app secrets is set
When the workflow runs
Then a step writes a notice to `$GITHUB_STEP_SUMMARY`
And the pytest step is skipped and the job concludes success

## AC-008-37 — E2E command and artifacts
Given secrets are set
Then the pytest step runs `uv run pytest -m e2e tests/e2e --junitxml=reports/e2e-junit.xml`
And `reports/` is uploaded on failure
And `reports/e2e-provider-access.txt` is uploaded whenever it exists
