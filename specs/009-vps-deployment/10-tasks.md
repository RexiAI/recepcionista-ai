# 009 — Deployment: Docker on a VPS: tasks

Source: `00-informal.md` incl. "## Decisions (human, 2026-11-25)" and "## Decisions (human, 2026-11-27, ...)".
Revised 2026-11-27 after specs 003–007, 010, 011 merged. Existing scenario IDs are kept; scenarios added in this
revision are numbered `AC-009-NN` (spec-scoped) and live in the file of the task they belong to. Tests: `test_s009_` prefix.

**Vendor-neutral rule (applies to every task).** Every env var name in deployment artifacts (`Dockerfile`,
`config/deploy.yml`, `.kamal/secrets`, `.github/workflows/*deploy*`, `scripts/*` added here, `.env.example`,
`docs/runbooks/deploy.md`) is either a `RECEPTIONIST_*` field of `app/core/config.py::Settings`, a name read from a
tenant `*_env` key at deploy time, or one of the role-named deploy variables `DEPLOY_HOST`, `DEPLOY_SSH_KEY`,
`APP_DOMAIN`, `REGISTRY_HOST`, `REGISTRY_USER`, `REGISTRY_TOKEN`, `BACKUP_REMOTE`. "Vendor token" below means any of
(case-insensitive) `twilio, meta, whatsapp, deepgram, deepseek, groq, google, calcom, calendly, booksy, hetzner,
backblaze, b2, ghcr`; `B2` matched as a whole word only.
Allowlisted (not violations): names that are `RECEPTIONIST_` + a `Settings` field (the app's canonical names per the
2026-11-27 decision, e.g. `RECEPTIONIST_META_APP_SECRET`) and CI-runner built-ins prefixed `GITHUB_`/`RUNNER_`. Hosting, registry and backup target are config values, never literals.
Stack: Python / FastAPI (uvicorn), Kamal on one VPS (`.standards/docs/DEPLOYMENT.md §Backend: Kamal + VPS`).
Context: tenant YAML dir from spec 003 (`RECEPTIONIST_TENANTS_DIR`); SQLite via `RECEPTIONIST_DATABASE_URL`;
spec 010 (self-hosted Pipecat voice) will later share this VPS — nothing here may assume the app is the only
service on the host (no fixed host port 80/443 bound by the app container; ingress via Kamal proxy only).
Routes in scope (from `app/api/routers/`): `/health`, `/v1/webhooks/twilio/voice`, `/v1/webhooks/meta` (GET verify + POST),
`/v1/webhooks/voice/*`, `/v1/inbox/*`, `/v1/admin/*`, and the WebSocket `/v1/voice/media-stream` (spec 011, same app process).

## Task 1 — Multi-stage Dockerfile
Scenarios: `20-acceptance/AC-001-dockerfile.md`
- Python version comes from `.python-version` (currently `3.12`): the base image tag is a build `ARG PYTHON_VERSION`
  with no literal Python version anywhere else in the `Dockerfile`; CI passes `--build-arg PYTHON_VERSION=$(cat .python-version)`.
  Build fails if the resolved version is below 3.11 (ADR 0002).
- `Dockerfile` at repo root with ≥2 `FROM` stages; dependencies installed from `uv.lock` (frozen) in a build stage;
  final stage contains no build toolchain (`uv` cache / compilers not copied).
- Final stage runs as a non-root user (`USER` with UID ≠ 0), `EXPOSE 8000`, starts uvicorn on `0.0.0.0:8000`.
- `HEALTHCHECK` hits `http://localhost:8000/health` and fails on non-2xx.
- `.dockerignore` excludes `.git`, `.env*`, `config/*.local.env`, `specs/`, `tests/`, `*.db`, and every tenant YAML
  except `example.yml`; the built image contains no `*.yml` tenant file other than `example.yml` and no `.env` file.
- Defaults baked in: `RECEPTIONIST_TENANTS_DIR=/data/tenants`, `RECEPTIONIST_DATABASE_URL=sqlite:////data/db/app.db`.
  No other `ENV` line carries a secret or a provider-specific name.

## Task 2 — Kamal deploy config with TLS
Scenarios: `20-acceptance/AC-002-kamal-config.md`
- `config/deploy.yml` (Kamal 2): image `<%= ENV["REGISTRY_HOST"] %>/<%= ENV["IMAGE_NAME"] %>`, one web host
  `<%= ENV["DEPLOY_HOST"] %>`, registry server/user/password from `REGISTRY_HOST`/`REGISTRY_USER`/`REGISTRY_TOKEN`.
  No registry or hosting vendor literal in the file.
- Proxy: `ssl: true` (Let's Encrypt), `host` from env `APP_DOMAIN`, `app_port: 8000`, healthcheck path `/health`.
- Volumes: host `/srv/recepcionista/tenants:/data/tenants:ro` and `/srv/recepcionista/db:/data/db`.
- `env.secret` is the list produced by Task 7 (ERB call to `scripts/deploy_secrets.py`), not a hand-written list;
  `.kamal/secrets` maps each name from env (`NAME=$NAME`), contains no literal value. `RECEPTIONIST_PUBLIC_BASE_URL`
  and `RECEPTIONIST_VOICE_MEDIA_STREAM_URL` are set in `env.clear` from `APP_DOMAIN` (`https://<domain>` and
  `wss://<domain>/v1/voice/media-stream`).
- WebSocket: the proxy forwards `Upgrade: websocket` on `/v1/voice/media-stream`; `proxy.response_timeout` ≥ 3600 s and
  no other proxy idle/read timeout below 3600 s, so a live call is never cut by the proxy. Deploys use Kamal's drain
  (`drain_timeout` ≥ 30 s) so in-flight calls get at least 30 s before the old container stops.
- No literal IP, domain, token or password in any committed file under `config/deploy.yml` or `.kamal/`.

## Task 3 — CI: build, push, deploy with graceful skip
Scenarios: `20-acceptance/AC-003-ci-deploy.md`
- `.github/workflows/deploy.yml` builds and pushes the image to the registry in repo variable/secret `REGISTRY_HOST` tagged with the commit SHA on push to `main` only; PRs build without push.
- Deploy job `needs` the build job, runs `kamal deploy` only on push to the default branch.
- Python for any script step comes from `actions/setup-python` with `python-version-file: .python-version` (no literal version).
- Guard step: if any of `DEPLOY_HOST`, `DEPLOY_SSH_KEY`, `APP_DOMAIN`, `REGISTRY_HOST`, `REGISTRY_TOKEN` is empty, it logs "deploy skipped: secrets not configured" and exits 0.
- Third-party actions / reusable workflows pinned to full commit SHA; workflow has explicit `permissions:` (`contents: read`, `packages: write`).
- Secrets reach steps via `env:`, never interpolated directly into `run:` bodies.

## Task 4 — Daily off-site SQLite backup (30 copies)
Scenarios: `20-acceptance/AC-004-sqlite-backup.md`
- Script `scripts/backup-sqlite.sh` takes a consistent snapshot with `sqlite3 <db> ".backup <tmp>"` (never `cp` of the live file),
  compresses it, names it `app-YYYY-MM-DD.db.gz` (UTC date), uploads via `rclone` to remote `$BACKUP_REMOTE`
  (an rclone remote name configured on the host, e.g. B2 or a Storage Box — chosen by config only; no provider
  name appears in the script). Remote path prefix from `BACKUP_PATH` (default `recepcionista/db`). DB path is read
  from `RECEPTIONIST_DATABASE_URL` (the `sqlite:///` path), not hardcoded.
- Retention count from `BACKUP_RETAIN` (default 30; integer ≥ 1, else exit non-zero before any upload).
- After upload, deletes remote copies so that at most the `BACKUP_RETAIN` (default 30) newest `app-*.db.gz` remain.
- Exits non-zero (and uploads nothing) when the DB file is missing, `BACKUP_REMOTE` unset, or upload fails; the local temp snapshot is removed in all cases.
- Scheduled once per day (Kamal accessory or host cron documented in runbook; exact mechanism stated in the runbook).
- Script `scripts/restore-sqlite.sh <date>` downloads `app-<date>.db.gz`, verifies `PRAGMA integrity_check` = `ok`, and only then replaces the DB file.

## Task 5 — Public HTTPS webhook endpoints
Scenarios: `20-acceptance/AC-005-public-endpoints.md`
- Behind the Kamal proxy, `https://$APP_DOMAIN/health`, `/v1/webhooks/twilio/voice`, `/v1/webhooks/meta` and
  `/v1/webhooks/voice/*` are reachable; plain HTTP redirects to HTTPS.
- `wss://$APP_DOMAIN/v1/voice/media-stream` completes the WebSocket upgrade through the proxy (the app's own handshake
  auth then decides accept/reject); an open connection idle for 120 s is not closed by the proxy.
- Webhook signature checks remain in force (no route bypasses its signature/token check because of deployment).
- A smoke script `scripts/smoke-deploy.sh <base_url>` exits 0 only if `/health` returns 200 over HTTPS, an unsigned
  POST `/v1/webhooks/twilio/voice` returns 401/403/503 (never 2xx), and a WebSocket upgrade to `/v1/voice/media-stream`
  reaches the app (HTTP 101, or an app-level close/403 — not a proxy 4xx/5xx/timeout).

## Task 6 — Runbook
Scenarios: `20-acceptance/AC-006-runbook.md`
- `docs/runbooks/deploy.md` with sections: First deploy, Adding a tenant, Rollback, Backups and restore, Server backups, WebSocket / voice.
- Adding a tenant: copy YAML to `/srv/recepcionista/tenants/`, run `scripts/deploy_secrets.py` to list the env names it
  now requires, add their values as secrets, then `kamal deploy` (or `kamal app boot`) — no image rebuild.
- Lists every deployed variable by role with a pointer to `docs/operations/puesta-en-marcha.md §Variables de entorno`;
  no vendor-named variable.
- Rollback: `kamal rollback <version>`.
- Server backups: enable the hosting provider's server backups with 7 retained copies — a manual console step;
  the section heading is "Server backups" (the provider in use, e.g. Hetzner, may be named in prose as the current
  choice, not as a variable). Backup remote setup: `rclone config` creating the remote named in `BACKUP_REMOTE`.
- Restore section documents `restore-sqlite.sh` and records a dated test-restore run (date + result).

## Task 7 — Deploy secret list derived from settings and tenant `*_env` refs
Scenarios: `20-acceptance/AC-009-deploy-secrets.md`
- `scripts/deploy_secrets.py [--tenants-dir DIR]` prints, one per line, sorted, de-duplicated, the union of:
  (a) every `Settings` field in `app/core/config.py` that is a secret (`webhook_secret`, `telephony_auth_token`,
  `meta_verify_token`, `meta_app_secret`, `admin_session_secret`) as `RECEPTIONIST_<FIELD>`; and
  (b) every value of a key ending in `_env` in every tenant YAML in DIR (default `$RECEPTIONIST_TENANTS_DIR`), skipping `example.yml`.
  Field set (a) is computed from `Settings.model_fields` minus an explicit non-secret set (`public_base_url`,
  `voice_media_stream_url`, `database_url`, `tenants_dir`, `message_log_retention_days`); a new `Settings` field not in
  either set makes the script exit non-zero naming the field (forces a classification decision).
- An `*_env` value that is not `^[A-Z][A-Z0-9_]*$` → exit non-zero naming file and key. Malformed tenant YAML → exit non-zero naming the file.
- `config/deploy.yml` `env.secret` is rendered from this script's output.
- `.env.example` lists every name from (a) plus the role-based per-tenant names used by `example.yml`'s active
  (uncommented) `*_env` keys, with empty values.
- A test `test_s009_no_vendor_named_variables` scans the deployment artifacts listed in the vendor-neutral rule and
  `.env.example`, extracts env-var-shaped identifiers (`[A-Z][A-Z0-9_]{2,}`), and fails if any contains a vendor token.

## Open questions
- None blocking.
- Decision recorded (not a guess of requirement): "never cut by proxy timeouts" is made checkable as proxy timeouts
  ≥ 3600 s plus a 120 s idle-survival test; longer calls than 1 h are out of scope until a max call length is specified.
- `example.yml` still shows vendor-named per-tenant examples in comments (`CALCOM_API_KEY_EXAMPLE`, …); it is outside
  this spec's artifacts and not scanned — follow-up spec proposed to rename them by role.
- Spec 010 will add Pipecat as a Kamal accessory/second service; resource sizing deferred to it.
