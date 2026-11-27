# AC-003: CI build, push, deploy

## AC-003-01 — Push to main builds, pushes and deploys
Given the workflow and a push to main with all deploy secrets set
When it runs
Then an image tagged with the commit SHA is pushed to the registry in REGISTRY_HOST and the deploy job runs `kamal deploy`

## AC-003-02 — Pull request does not push or deploy
Given a pull_request event
When the workflow runs
Then the image is built, no push happens and the deploy job is skipped

## AC-003-03 — Missing secrets skip gracefully
Given a push to main with DEPLOY_HOST empty
When the deploy job runs
Then it logs "deploy skipped: secrets not configured" and exits 0

## AC-003-04 — Actions pinned and permissions explicit
Given the workflow file
When every `uses:` line is read
Then each ref is a 40-char commit SHA, and top-level permissions are contents: read, packages: write

## AC-003-05 — Secrets passed via env
Given the workflow file
When `run:` bodies are scanned
Then none contains `${{ secrets.`

## AC-009-07 — Missing registry secret skips gracefully
Given a push to main with REGISTRY_TOKEN empty
When the deploy job runs
Then it logs "deploy skipped: secrets not configured" and exits 0

## AC-009-08 — CI Python from .python-version
Given the deploy workflow
When setup-python steps and docker build args are read
Then each uses python-version-file: .python-version or $(cat .python-version), with no literal version
