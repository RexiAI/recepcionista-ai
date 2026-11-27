# 009-vps-deployment

> Spec pipeline archive. Original source: `specs/009-vps-deployment/` (deleted by this script).
> Archived: 2026-11-27

## Original ask

# 009 — Deployment: Docker on a VPS

## Why
The repo has no Dockerfile and no deploy workflow. To serve real tenants we need a
reproducible production deployment.

## What
- Multi-stage `Dockerfile` for the FastAPI app (non-root user, HEALTHCHECK on `/health`).
- Deploy to a single VPS with Kamal (default per .standards/docs/DEPLOYMENT.md), TLS via Let's Encrypt.
- Tenant YAML directory mounted as a volume (real tenant files never baked into the image);
  secrets via env (KAMAL_ENV_* / CI secrets), never committed.
- SQLite file on a persistent volume, with a daily backup.
- CI: build and push image to GHCR on merge to main, then deploy; skip deploy gracefully when secrets are absent.
- Public HTTPS endpoints for Retell/Vapi, Twilio and Meta webhooks.
- Runbook: first deploy, adding a tenant (drop YAML + env, restart), rollback.

## Decisions (human, 2026-11-25 "todo ok")
- Backups: Hetzner server backups (7 copies) + daily off-site SQLite backup (Backblaze B2 or Hetzner Storage Box),
  retain 30 daily copies; restore procedure in runbook and tested.

## Decisions (human, 2026-11-27, after specs 003–007, 010, 011 merged)
- Principle (applies to everything in this spec): `.env`/secrets and tenant YAML must be configurable and never hardcoded
  to a provider. Deployment config (Kamal secrets, CI secrets, runbook, .env.example) uses the role-based, vendor-neutral
  `RECEPTIONIST_*` names already in app/core/config.py and config/tenants/example.yml (see docs/operations/puesta-en-marcha.md
  "Variables de entorno" and docs/adr/0003). The secret list deployed is derived from those, not a vendor-named list.
  Hosting/backup/registry targets are configuration (e.g. BACKUP_REMOTE, deploy host), not hardcoded vendors.
- Real-time voice (spec 011) runs in the same app: the public endpoint must support WebSocket upgrade for
  `/v1/voice/media-stream` through the Kamal proxy (wss), and long-lived connections must not be cut by proxy timeouts.
- Python runtime from .python-version (3.12); floor 3.11 (ADR 0002).

## Tasks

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

## Acceptance scenarios

## AC-001-01 — Image builds and is healthy
## AC-001-02 — Runs as non-root
## AC-001-03 — Multi-stage, no build toolchain in final image
## AC-001-04 — No real tenant files or secrets baked in
## AC-001-05 — Data path defaults
## AC-001-06 — Healthcheck fails when app unhealthy
## AC-002-01 — TLS and healthcheck configured
## AC-002-02 — Tenant and DB volumes mounted
## AC-002-03 — Host and domain from env
## AC-002-04 — No committed secret values
## AC-003-01 — Push to main builds, pushes and deploys
## AC-003-02 — Pull request does not push or deploy
## AC-003-03 — Missing secrets skip gracefully
## AC-003-04 — Actions pinned and permissions explicit
## AC-003-05 — Secrets passed via env
## AC-004-01 — Consistent snapshot uploaded with dated name
## AC-004-02 — Retention keeps 30 newest
## AC-004-03 — Fewer than 30 copies: nothing deleted
## AC-004-04 — Missing DB fails
## AC-004-05 — BACKUP_REMOTE unset fails
## AC-004-06 — Upload failure fails and cleans up
## AC-004-07 — Restore verifies before replacing
## AC-004-08 — Corrupt backup not restored
## AC-005-01 — Health over HTTPS
## AC-005-02 — HTTP redirects to HTTPS
## AC-005-03 — Unsigned webhook rejected in production
## AC-005-04 — Smoke fails on bad health
## AC-006-01 — Required sections present
## AC-006-02 — Adding a tenant needs no rebuild
## AC-006-03 — Rollback command
## AC-006-04 — Restore tested and recorded
## AC-006-05 — Provider backups
## AC-009-01 — Python version from .python-version
## AC-009-02 — No literal Python version in Dockerfile
## AC-009-03 — Below floor refused
## AC-009-04 — Secret list rendered from derivation script
## AC-009-05 — Public URLs derived from APP_DOMAIN
## AC-009-06 — Proxy does not cut long calls
## AC-009-07 — Missing registry secret skips gracefully
## AC-009-08 — CI Python from .python-version
## AC-009-09 — Retention configurable
## AC-009-10 — Invalid retention refused
## AC-009-11 — Backup scripts are provider-neutral
## AC-009-12 — WebSocket upgrade through the proxy
## AC-009-13 — Idle media stream survives
## AC-009-14 — Unauthenticated upgrade rejected by the app, not the proxy
## AC-009-15 — Smoke covers WebSocket
## AC-009-16 — Variables documented by role
## AC-009-17 — Platform secrets from Settings
## AC-009-18 — Tenant *_env refs included, de-duplicated
## AC-009-19 — example.yml ignored
## AC-009-20 — Non-secret settings excluded
## AC-009-21 — Unclassified Settings field fails
## AC-009-22 — Invalid *_env value fails
## AC-009-23 — Malformed tenant YAML fails
## AC-009-24 — .env.example covers platform secrets
## AC-009-25 — No vendor-named variables in deployment artifacts
## AC-009-26 — Vendor scan detects a violation
## AC-009-27 — Canonical Settings names are allowed

## Verification

# 25-verification — spec 009-vps-deployment

Verifier: stage 4, attempt 1, phase 1 (mode: full). Branch spec/009-vps-deployment, worktree /tmp/opencode/ra-009.
Env: SPEC_LOOP_COUNT=0 SPEC_PHASE1_RETRIES=0 SPEC_PHASE2_RETRIES=0.

## Verdict: FAIL

Failing gate IDs: `traceability-s009` (mandatory orchestrator check 1).

- AC-005-02 (HTTP redirects to HTTPS) has **no `test_s009_` test**. `check-scenario-traceability.sh` exited 0 only because the ID
  `AC-005-02` / `ac_005_02` collides with archived-spec tests (`test_s010_ac_005_02_*`, `test_s005_ac_005_02_*`, `test_ac_005_02_*` in s003/s004/s006/s007).
  This is the false-trace the orchestrator asked to rule out. 58/59 scenarios have an s009 test; 1 does not.
- Every other gate is clean (see evidence). Fix routes to the Coder: add `test_s009_ac_005_02_*` (or record AC-005-02 as an e2e/manual check with justification approved at the human gate).

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --spec 009-vps-deployment --json
exit: 0
at: 2026-11-27T13:18:20Z

{
  "checks": [1, 2],
  "passes": ["AC-001-01 — traced to a test", "AC-001-02 — traced to a test", "AC-001-03 — traced to a test", "AC-001-04 — traced to a test", "AC-001-05 — traced to a test", "AC-001-06 — traced to a test", "AC-002-01 — traced to a test", "AC-002-02 — traced to a test", "AC-002-03 — traced to a test", "AC-002-04 — traced to a test", "AC-003-01 — traced to a test", "AC-003-02 — traced to a test", "AC-003-03 — traced to a test", "AC-003-04 — traced to a test", "AC-003-05 — traced to a test", "AC-004-01 — traced to a test", "AC-004-02 — traced to a test", "AC-004-03 — traced to a test", "AC-004-04 — traced to a test", "AC-004-05 — traced to a test", "AC-004-06 — traced to a test", "AC-004-07 — traced to a test", "AC-004-08 — traced to a test", "AC-005-01 — traced to a test", "AC-005-02 — traced to a test", "AC-005-03 — traced to a test", "AC-005-04 — traced to a test", "AC-006-01 — traced to a test", "AC-006-02 — traced to a test", "AC-006-03 — traced to a test", "AC-006-04 — traced to a test", "AC-006-05 — traced to a test", "AC-009-01 — traced to a test", "AC-009-02 — traced to a test", "AC-009-03 — traced to a test", "AC-009-04 — traced to a test", "AC-009-05 — traced to a test", "AC-009-06 — traced to a test", "AC-009-07 — traced to a test", "AC-009-08 — traced to a test", "AC-009-09 — traced to a test", "AC-009-10 — traced to a test", "AC-009-11 — traced to a test", "AC-009-12 — traced to a test", "AC-009-13 — traced to a test", "AC-009-14 — traced to a test", "AC-009-15 — traced to a test", "AC-009-16 — traced to a test", "AC-009-17 — traced to a test", "AC-009-18 — traced to a test", "AC-009-19 — traced to a test", "AC-009-20 — traced to a test", "AC-009-21 — traced to a test", "AC-009-22 — traced to a test", "AC-009-23 — traced to a test", "AC-009-24 — traced to a test", "AC-009-25 — traced to a test", "AC-009-26 — traced to a test", "AC-009-27 — traced to a test"],
  "fails": []
}

Supplementary s009-scoped trace (orchestrator check 1):

command: for id in <59 scenario IDs from 20-acceptance>; do grep -rhoE "def test_s009_<id>_\w+" tests/ || echo MISSING $id; done
exit: 0
at: 2026-11-27T13:18:20Z

MISSING AC-005-02

## Evidence: full test suite

command: uv run pytest
exit: 0
at: 2026-11-27T13:10:58Z
Test-run hash: a0c6ecc58716d19d48a1a73678b9f98dea55417dd4ead1cfd149a6d6029c47e8

SUMMARY: mode=run exit=0 signal=0 log_lines=15 log=/tmp/pipeline/009-verifier-suite.log
946 passed, 5 deselected in 348.20s (0:05:48)
Pre-run hash identical to post-run hash (no tree-changed-during-run). 5 deselected = `-m 'not e2e'` addopts (pyproject.toml:49), not skips; 0 skipped.
full log: §Raw log: full test suite

## Evidence: complexity gate

command: uv run ruff check --select C901 --config 'lint.mccabe.max-complexity=6' scripts/deploy_secrets.py tests/support/ tests/acceptance/test_s009_* tests/property/test_s009_* tests/unit/test_s009_*
exit: 0
at: 2026-11-27T13:18:20Z

All checks passed!

command: uv run bandit -q -r app/
exit: 0
at: 2026-11-27T13:18:20Z

(no output — no issues)

command: shellcheck scripts/*.sh
exit: 0
at: 2026-11-27T13:18:20Z

(no output — clean)

Note: `.kamal/secrets` is a Kamal dotenv file, not a shell script; shellcheck on it reports SC2148/SC2269 (expected for dotenv syntax), not counted.

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh --json
exit: 0
at: 2026-11-27T13:17:20Z

{"fails":[],"warns_count":99,"gates":["complexity","dry","yagni","solid","component-per-file","property-tests","comments","naming","null-discipline"],"tier":"mvp"}
FAIL lines: none.
WARN lines (99, verbatim; the only one in spec-009 files is flagged — scripts/backup-sqlite.sh:6 commented-out code):
WARN Cyclomatic complexity >6 (python): ./app/services/whatsapp_booking.py:50:59:_price_line:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN Cyclomatic complexity >6 (python): ./app/services/booking_tools.py:107:121:_find_slots:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN Cyclomatic complexity >6 (python): ./app/core/tenant_config.py:255:263:_routing_problems:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN Cyclomatic complexity >6 (python): ./app/adapters/voice/selfhosted/llm.py:104:118:build:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:25:37:_reply:CC=12 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:37:44:_profile_name:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:69:82:inbound_events:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:50): to: str, /template_name: str, /params: Mapping[str, str], /self,
WARN Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:51): template_name: str, /params: Mapping[str, str], /buttons: Sequence[Button] = (), /to: str,
WARN Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:49): self, /to: str, /template_name: str, /def send_template(
WARN Possible duplication (3x identical 4-line block, first at ./app/adapters/calendar/calcom.py:59): if isinstance(sent, Err): /return sent /try: /)
WARN Possible duplication (2x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:12): validate_rows, /) /from app.domain.ports import MessagingResult /validate_buttons,
WARN Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:119): tenant = _tenant(container, token) /conv = _handed_off(store, tenant, digits) /form = await _form(request) /) -> Response:
WARN Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:116): store: ConversationStoreDep, /lang: LangQuery = None, /) -> Response: /container: ContainerDep,
WARN Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:114): request: Request, /container: ContainerDep, /store: ConversationStoreDep, /digits: str,
WARN Possible duplication (2x identical 4-line block, first at ./app/api/routers/meta_webhooks.py:54): raise ApiError(400, "INVALID_PAYLOAD", "body is not valid JSON") from None /if not isinstance(payload, dict): /raise ApiError(400, "INVALID_PAYLOAD", "body must be a JSON object") /except ValueError:
WARN Possible duplication (2x identical 4-line block, first at ./app/adapters/voice/in_memory.py:48): parsed = parse_payload(_Payload, payload) /if isinstance(parsed, Err): /return parsed /def normalize_end_of_call(self, payload: Mapping[str, Any]) -> EndOfCallResult:
WARN SRP: possible god file (python) — ./app/services/voice_session.py: 176 lines, 16 methods (split by responsibility)
WARN SRP: possible god file (python) — ./app/core/tenant_config.py: 304 lines, 18 methods (split by responsibility)
WARN SRP: possible god file (python) — ./app/core/tenant_factories.py: 145 lines, 18 methods (split by responsibility)
WARN SRP: possible god file (python) — ./app/domain/ports.py: 102 lines, 16 methods (split by responsibility)
WARN OCP: 4-branch if/elif chain (python) — ./app/adapters/voice/selfhosted/processors.py (consider polymorphism or a dispatch dict)
WARN LSP: 5 isinstance checks in one file (python) — ./app/services/booking_tools.py (suggests broken substitutability or type dispatch)
WARN LSP: 3 isinstance checks in one file (python) — ./app/services/booking_service.py (suggests broken substitutability or type dispatch)
WARN LSP: 7 isinstance checks in one file (python) — ./app/adapters/voice/selfhosted/processors.py (suggests broken substitutability or type dispatch)
WARN LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/staff_calendar.py (suggests broken substitutability or type dispatch)
WARN LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/http_client.py (suggests broken substitutability or type dispatch)
WARN LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/calendly.py (suggests broken substitutability or type dispatch)
WARN Comments: comment restates the following line (./session-start-check.sh:25)
WARN Comments: comment restates the following line (./session-start-check.sh:43)
WARN Comments: comment restates the following line (./session-end-check.sh:14)
WARN Comments: comment restates the following line (./session-end-check.sh:38)
WARN Comments: commented-out code (./scripts/backup-sqlite.sh:6)
WARN Naming: more than three parameters (_send) (./app/adapters/calendar/calcom.py:33)
WARN Naming: more than three parameters (_attempt) (./app/adapters/calendar/http_client.py:83)
WARN Naming: more than three parameters (__init__) (./app/adapters/calendar/staff_calendar.py:48)
WARN Naming: more than three parameters (_fetch_slots) (./app/adapters/calendar/staff_calendar.py:66)
WARN Naming: more than three parameters (request) (./app/adapters/calendar/staff_calendar.py:108)
WARN Naming: more than three parameters (send_buttons) (./app/adapters/messaging/in_memory.py:41)
WARN Naming: more than three parameters (send_list) (./app/adapters/messaging/in_memory.py:46)
WARN Naming: more than three parameters (send_buttons) (./app/adapters/messaging/meta_cloud.py:68)
WARN Naming: more than three parameters (send_list) (./app/adapters/messaging/meta_cloud.py:75)
WARN Naming: more than three parameters (_post) (./app/adapters/messaging/meta_cloud.py:108)
WARN Naming: more than three parameters (__init__) (./app/adapters/voice/selfhosted/llm.py:28)
WARN Naming: more than three parameters () (./app/adapters/voice/selfhosted/llm.py:68)
WARN Naming: more than three parameters (CallSession) (./app/adapters/voice/selfhosted/media_pipeline.py:96)
WARN Naming: more than three parameters (CallFlow) (./app/adapters/voice/selfhosted/media_pipeline.py:97)
WARN Naming: noise word in type name (CallProcessor) (./app/adapters/voice/selfhosted/processors.py:76)
WARN Naming: more than three parameters (__init__) (./app/adapters/voice/selfhosted/processors.py:79)
WARN Naming: more than three parameters (_speak) (./app/adapters/voice/selfhosted/processors.py:143)
WARN Naming: noise word in type name (VadProcessor) (./app/adapters/voice/selfhosted/vad_processor.py:19)
WARN Naming: more than three parameters (_ignore) (./app/adapters/voice/selfhosted/vad_processor.py:50)
WARN Naming: more than three parameters (__init__) (./app/api/errors.py:12)
WARN Naming: more than three parameters (_forms) (./app/api/inbox_pages.py:72)
WARN Naming: more than three parameters () (./app/api/routers/admin/preview.py:24)
WARN Naming: more than three parameters (datetime) (./app/api/routers/admin/preview.py:46)
WARN Naming: more than three parameters (render_settings) (./app/api/routers/admin/settings_routes.py:60)
WARN Naming: more than three parameters (_conversation_page) (./app/api/routers/inbox.py:132)
WARN Naming: more than three parameters (InboundConversationService) (./app/api/routers/meta_webhooks.py:74)
WARN Naming: more than three parameters (_check_signature) (./app/api/routers/twilio_webhooks.py:59)
WARN Naming: more than three parameters (_check_signature) (./app/api/routers/twilio_webhooks.py:105)
WARN Naming: more than three parameters (_serve) (./app/api/routers/voice_media.py:124)
WARN Naming: more than three parameters (CallEnd) (./app/api/routers/voice_media.py:150)
WARN Naming: more than three parameters (run_media_call) (./app/api/routers/voice_media.py:151)
WARN Naming: single-character identifier (s) (./app/api/routers/voice_media.py:158)
WARN Naming: more than three parameters (Factories) (./app/core/tenant_factories.py:136)
WARN Naming: more than three parameters () (./app/core/tenant_loader.py:19)
WARN Naming: more than three parameters (send_buttons) (./app/domain/ports.py:60)
WARN Naming: more than three parameters (send_list) (./app/domain/ports.py:62)
WARN Naming: more than three parameters (record_call) (./app/domain/ports.py:100)
WARN Naming: more than three parameters (record_activity) (./app/repositories/conversation_store.py:63)
WARN Naming: more than three parameters (LoggedMessage) (./app/repositories/conversation_store.py:113)
WARN Naming: more than three parameters (record_onboarding) (./app/repositories/conversation_store.py:126)
WARN Naming: more than three parameters (record_call) (./app/repositories/voice_usage.py:18)
WARN Naming: more than three parameters (_add_seconds) (./app/repositories/voice_usage.py:36)
WARN Naming: more than three parameters (record_followup) (./app/repositories/whatsapp_store.py:38)
WARN Naming: more than three parameters (create_token) (./app/repositories/whatsapp_store.py:71)
WARN Naming: more than three parameters (get_choice) (./app/repositories/whatsapp_store.py:84)
WARN Naming: more than three parameters (_set_booked) (./app/repositories/whatsapp_store.py:98)
WARN Naming: more than three parameters () (./app/services/admin_auth.py:68)
WARN Naming: more than three parameters (_book) (./app/services/booking_tools.py:141)
WARN Naming: more than three parameters (__init__) (./app/services/end_of_call.py:29)
WARN Naming: more than three parameters (record_first_response) (./app/services/first_response.py:43)
WARN Naming: more than three parameters (report_first_response) (./app/services/first_response.py:49)
WARN Naming: more than three parameters (_quota_exhausted) (./app/services/followup.py:55)
WARN Naming: more than three parameters (notify_owner_text) (./app/services/followup.py:62)
WARN Naming: more than three parameters (record_followup) (./app/services/followup.py:77)
WARN Naming: more than three parameters (reply) (./app/services/inbox.py:62)
WARN Naming: more than three parameters (_payload) (./app/services/media_call.py:79)
WARN Naming: more than three parameters (notify_owner_text) (./app/services/outbound.py:23)
WARN Naming: more than three parameters (should_connect) (./app/services/selfhosted_inbound.py:27)
WARN Naming: more than three parameters (handle) (./app/services/selfhosted_inbound.py:31)
WARN Naming: more than three parameters (_row) (./app/services/slot_offer.py:59)
WARN Naming: more than three parameters (create_token) (./app/services/slot_offer.py:61)
WARN Naming: more than three parameters (select) (./app/services/whatsapp_booking.py:79)
WARN Naming: more than three parameters (decline) (./app/services/whatsapp_booking.py:90)
WARN Naming: more than three parameters (notify_owner_text) (./app/services/whatsapp_booking.py:122)
WARN Naming: more than three parameters (_route) (./app/services/whatsapp_conversation.py:101)
WARN Naming: more than three parameters (notify_owner_text) (./app/services/whatsapp_conversation.py:135)

## Evidence: scenario-to-behavior spot check

command: manual read of AC-003-04 and AC-004-03 vs tests/acceptance/test_s009_ac_003_ci_deploy.py:104 and tests/acceptance/test_s009_ac_004_sqlite_backup.py:103
exit: 0
at: 2026-11-27T13:18:20Z

- AC-003-04 (every uses: is 40-char SHA; permissions contents: read, packages: write) — test regexes every `uses:` against `@[0-9a-f]{40}` and asserts permissions dict equality. Matches Given/When/Then. Real file confirmed: 5 uses: lines all SHA-pinned.
- AC-004-03 (3 remote files, backup runs, 4 remain) — test seeds 3 files, runs backup, asserts rc 0 and listing length 4. Matches.

## Mandatory orchestrator checks

1. traceability-s009 — FAIL: AC-005-02 lacks an s009 test (above).
2. Merged tests unchanged — PASS. `git diff origin/main --stat -- tests/` empty; all test changes are new untracked files (tests/acceptance/test_s009_*, tests/property/test_s009_deploy_properties.py, tests/unit/test_s009_deploy_secrets_unit.py, tests/support/{deploy,docker,serving}.py).
3. No vendor-named variables in deploy files — PASS. Uppercase identifiers in .github/workflows/deploy.yml, config/deploy.yml, .kamal/secrets, scripts/*, .env.example, docs/runbooks/* grepped for twilio/meta/telnyx/aws/s3/b2/hetzner/cloudflare/ghcr/docker/kamal/openai/google/whatsapp/rclone etc. excluding RECEPTIONIST_/GITHUB_/RUNNER_: none. RECEPTIONIST_META_* are allowlisted Settings fields (app/core/config.py meta_verify_token, meta_app_secret). Old RECEPTIONIST_TWILIO_* / GOOGLE_* lines removed from .env.example.
4. deploy.yml — PASS: actions SHA-pinned; top-level permissions contents: read, packages: write (as AC-003-04 requires); secrets only in env:/with: blocks, none in run: bodies; scripts/deploy-guard.sh writes configured=false and exits 0 when any of DEPLOY_HOST/DEPLOY_SSH_KEY/APP_DOMAIN/REGISTRY_HOST/REGISTRY_TOKEN unset and later steps gate on it; no git push or tag creation (image push to registry only; deploy job only on push to default branch).
5. .env.example — PASS: every Settings field (webhook_secret, telephony_auth_token, meta_verify_token, meta_app_secret, public_base_url, voice_media_stream_url, database_url, tenants_dir, admin_session_secret, message_log_retention_days) present as RECEPTIONIST_* (some commented with default).
6. Recorded limitations (from Coder, not verifiable here): no real VPS, Kamal, rclone or sqlite3 CLI exercised end to end; kamal-proxy WebSocket idle timeout only asserted from config/deploy.yml, not against a live proxy; registry push and deploy never run (no secrets).

## No unaccounted behavior

Finding: diff limited to Dockerfile, .dockerignore, config/deploy.yml, .kamal/secrets, deploy workflow, scripts (backup/restore/smoke/guard/deploy_secrets), runbook, .env.example, pyproject.toml, and s009 tests — all trace to tasks 001-006/009. No unaccounted logic found.

## Raw log: full test suite

command: uv run pytest
exit: 0
at: 2026-11-27T13:10:58Z

........................................................................ [  7%]
........................................................................ [ 15%]
........................................................................ [ 22%]
........................................................................ [ 30%]
........................................................................ [ 38%]
........................................................................ [ 45%]
........................................................................ [ 53%]
........................................................................ [ 60%]
........................................................................ [ 68%]
........................................................................ [ 76%]
........................................................................ [ 83%]
........................................................................ [ 91%]
........................................................................ [ 98%]
..........                                                               [100%]
946 passed, 5 deselected in 348.20s (0:05:48)

# Re-verification — attempt 2, phase 1 (scoped)

Env: SPEC_LOOP_COUNT=1 SPEC_PHASE1_RETRIES=1 SPEC_PHASE2_RETRIES=0. Re-ran only: traceability-s009, full test suite, shellcheck. Other gates from attempt 1 still stand.

## Verdict (attempt 2): PASS

Failing gate IDs: none. `traceability-s009` is resolved at phase 1, attempt 2.

## Evidence: scenario traceability (attempt 2)

command: .standards/scripts/check-scenario-traceability.sh --spec 009-vps-deployment --json
exit: 0
at: 2026-11-27T13:39:05Z

{"fails":[],"traced":59}

command: for id in <59 scenario IDs from 20-acceptance>; do grep -rhoE "def test_s009_<id>_\w+" tests/ || echo MISSING $id; done
exit: 0
at: 2026-11-27T13:39:05Z

(no MISSING lines — 59/59 have a test_s009_ test)
AC-005-02 is now covered by:
tests/acceptance/test_s009_ac_002_kamal_config.py:117:def test_s009_ac_005_02_proxy_redirects_http_to_https
tests/acceptance/test_s009_ac_005_public_endpoints.py:148:def test_s009_ac_005_02_smoke_passes_when_http_redirects_to_https
tests/acceptance/test_s009_ac_005_public_endpoints.py:156:def test_s009_ac_005_02_smoke_fails_when_http_does_not_redirect
`git diff origin/main --stat -- tests/` is still empty: no merged test was changed.

## Evidence: full test suite (attempt 2)

command: uv run pytest
exit: 0
at: 2026-11-27T13:33:00Z
Test-run hash: 74a8d8ade9c55f080a882e7f45ef5562db2faa2cc46a1c7cccf8dac115e95323

SUMMARY: mode=run exit=0 signal=0 log_lines=15 log=/tmp/pipeline/009-verifier-suite-a2.log
949 passed, 5 deselected in 348.05s (0:05:48)
Count matches: 946 (attempt 1) + 3 new AC-005-02 tests = 949. 0 skipped.
full log: §Raw log: full test suite (attempt 2)

## Evidence: shellcheck (attempt 2)

command: shellcheck scripts/*.sh
exit: 0
at: 2026-11-27T13:39:05Z

(no output — clean)

## Flags (not blocking)

- AC-005-02 is only checked against config and a stub. The proxy test checks `ssl`/`ssl_redirect` in config/deploy.yml; it never contacts a live kamal-proxy, which adds to the limitations recorded in attempt 1. The smoke test stub answers 308 and the test checks that status, but not that the redirect target (Location) is the https URL.

## Raw log: full test suite (attempt 2)

command: uv run pytest
exit: 0
at: 2026-11-27T13:33:00Z

........................................................................ [  7%]
........................................................................ [ 15%]
........................................................................ [ 22%]
........................................................................ [ 30%]
........................................................................ [ 37%]
........................................................................ [ 45%]
........................................................................ [ 53%]
........................................................................ [ 60%]
........................................................................ [ 68%]
........................................................................ [ 75%]
........................................................................ [ 83%]
........................................................................ [ 91%]
........................................................................ [ 98%]
.............                                                            [100%]
949 passed, 5 deselected in 348.05s (0:05:48)

# Post-PR CI check — round 1 (phase 2)

PR: https://github.com/RexiAI/recepcionista-ai/pull/21, head 87eff9fa1fd848b499e7907d1b8db0339e5fe7c3.
Env: SPEC_LOOP_COUNT=2 SPEC_PHASE1_RETRIES=1 SPEC_PHASE2_RETRIES=0. Waited until every check finished (`gh pr checks --watch`); none left pending.

## Verdict (round 1): FAIL

Failing check IDs: 140542745145 (Deploy / Build image, run 46009982456).

command: gh pr checks 21 --repo RexiAI/recepcionista-ai --json name,state,bucket,workflow,link
exit: 0
at: 2026-11-27T13:48:28Z

| Check | Workflow | bucket |
|---|---|---|
| Lint & Format | CI | pass |
| Typecheck | CI | pass |
| Unit Tests | CI | pass |
| Contract Tests | CI | pass |
| Integration Tests | CI | pass |
| Security Scan | CI | pass |
| Docker Build & Push | CI | skipping |
| Build & Release | CI | skipping |
| security / CodeQL SAST | Security scans | pass |
| security / Trivy Filesystem Scan | Security scans | pass |
| Build image | Deploy | **fail** |
| Deploy with Kamal | Deploy | skipping |

command: gh run list --repo RexiAI/recepcionista-ai --commit 87eff9fa1fd848b499e7907d1b8db0339e5fe7c3 --json databaseId,name,status,conclusion,event
exit: 0
at: 2026-11-27T13:48:28Z

Security scans 46009983768 completed/success; Deploy 46009982456 completed/failure; CI 46009982136 completed/success. All 3 runs came from pull_request, and none failed at startup or had zero jobs.

command: gh run view 46009982456 --repo RexiAI/recepcionista-ai --log-failed
exit: 0
at: 2026-11-27T13:48:28Z

Last log excerpt:
[command]/usr/bin/docker buildx build --build-arg PYTHON_VERSION=3.12 ... --tag /rexiai/recepcionista-ai:81cfc08951b38adec8b2bab4a7dced4dd37c0123 ...
ERROR: failed to build: invalid tag "/rexiai/recepcionista-ai:81cfc08951b38adec8b2bab4a7dced4dd37c0123": invalid reference format
##[error]buildx failed with: ERROR: failed to build: invalid tag ... invalid reference format

Failure reason: in .github/workflows/deploy.yml the build-push step sets `tags: ${{ secrets.REGISTRY_HOST }}/${{ steps.inputs.outputs.image }}:${{ github.sha }}`. On a PR (and in any repo without the secret) REGISTRY_HOST is empty, so the tag starts with "/" and buildx rejects it. The workflow promises to stay green when secrets are absent (AC-003 / deploy-guard), but the image build still uses the unset secret. Route to the Coder: the build tag must not depend on REGISTRY_HOST when the guard reports configured=false (e.g. use a local tag in that case), plus a test that fails today. Note: the tag SHA 81cfc08… is the PR merge ref, not the head commit.

Real deploy on PR: none attempted. "Deploy with Kamal" was SKIPPED because the job's condition requires event == push on the default branch. "Log in to the registry" was skipped, and push=false on pull_request.


# Post-PR CI check — round 2 (phase 2)

PR: https://github.com/RexiAI/recepcionista-ai/pull/21, head 01dd1992d47dcb1eacaa88276ac9319bfb569fb0.
Env: SPEC_LOOP_COUNT=3 SPEC_PHASE1_RETRIES=1 SPEC_PHASE2_RETRIES=1. Waited until every check finished; none left pending.

## Verdict (round 2): PASS

Failing check IDs: none. Round-1 failure 140542745145 (Deploy / Build image) is fixed: job 140550639020 succeeded.

command: gh pr checks 21 --repo RexiAI/recepcionista-ai --json name,state,bucket,workflow,link
exit: 0
at: 2026-11-27T14:04:47Z

| Check | Workflow | bucket |
|---|---|---|
| Lint & Format | CI | pass |
| Typecheck | CI | pass |
| Unit Tests | CI | pass |
| Contract Tests | CI | pass |
| Integration Tests | CI | pass |
| Security Scan | CI | pass |
| Docker Build & Push | CI | skipping |
| Build & Release | CI | skipping |
| security / CodeQL SAST | Security scans | pass |
| security / Trivy Filesystem Scan | Security scans | pass |
| Build image | Deploy | pass |
| Deploy with Kamal | Deploy | skipping |

command: gh run list --repo RexiAI/recepcionista-ai --commit 01dd1992d47dcb1eacaa88276ac9319bfb569fb0 --json databaseId,name,status,conclusion,event
exit: 0
at: 2026-11-27T14:04:47Z

46012312557 Security scans completed success pull_request
46012312012 CI completed success pull_request
46012311998 Deploy completed success pull_request
No run failed at startup or had zero jobs.

command: gh run view 46012311998 --repo RexiAI/recepcionista-ai --log --job 140550639020
exit: 0
at: 2026-11-27T14:04:47Z

Build image	Guard	deploy skipped: secrets not configured
Build image	Build and push	  push: false
Build image	Build and push	  tags: rexiai/recepcionista-ai:744f9075b6cce7118d8d5f20ea3ce196739093f9
Steps: Guard=success, Resolve build inputs=success, Log in to the registry=skipped, Build and push=success.

The image was built under a local tag with no registry host, and push was false. Registry login was skipped, and the "Deploy with Kamal" job was skipped (it runs only on push to the default branch). No real push or deploy happened. The tag SHA 744f907… is the PR merge ref, not the head commit.

## Quality gates

# 30-report — spec 009-vps-deployment

Pipeline mode: full. Tier: mvp. Autopilot: false. Autopilot decisions: 0

## Verifier verdict (carried forward)
PASS — phase 1, attempt 2 (25-verification.md "Re-verification — attempt 2"). Attempt 1 verdict was FAIL (`traceability-s009`: AC-005-02 had no s009 test).

## Mutation score
skipped — mvp tier (mutation testing is a production-tier gate; docs/spec-pipeline/coder.md §Conformance tiers). No mutation run was performed.

## Complexity summary (carried from Refactorer / Verifier)
Complexity gate (ruff C901, max 6) over scripts/deploy_secrets.py and s009 tests: exit 0 (25-verification.md §Evidence: complexity gate). check-code-principles.sh: 0 fails, 99 warns (advisory).

## Equivalent mutants
none (no mutation run at mvp tier).

## Final test status
command: uv run pytest
exit: 0
at: 2026-11-27T13:45:27Z
Test-run hash: 74a8d8ade9c55f080a882e7f45ef5562db2faa2cc46a1c7cccf8dac115e95323
Ran fresh via scripts/agent-test-summary.sh (log /tmp/pipeline/009-mutation-suite.log); hash equals the Verifier attempt-2 hash, tree unchanged. 949 tests passed, 0 skipped (per attempt 2).

## Remediation record
- Phase 1: BLOCK `traceability-s009` resolved at attempt 2 (fix: 3 AC-005-02 tests; scoped re-verification passed).
- Phase 2: none (not yet started; SPEC_PHASE2_RETRIES=0).

## Limitations
- No real VPS, Kamal, rclone or sqlite3 available: deploy, backup and restore paths are verified by stubs/config assertions only.
- Proxy WebSocket idle timeout and HTTP→HTTPS redirect are only config/stub-asserted (AC-005-02 tests check config), not exercised live.
- First real deploy and restore rehearsal are pending.
- CI cost: slow/docker tests add ~3 min to CI.
- Per-tenant secrets must be added manually to `.kamal/secrets` and CI secrets (see runbook in docs/runbooks/).

## Follow-ups
- Spec 012: rename remaining vendor-named config (`RECEPTIONIST_META_*`, `example.yml`).

PR: https://github.com/RexiAI/recepcionista-ai/pull/21 (7 task commits + 1 record commit)

## 40-deploy.md

# 40-deploy — Deploy verification (stage 5c)

PR: https://github.com/RexiAI/recepcionista-ai/pull/21
Classification: non-frontend (Python/FastAPI backend)

## Evidence: frontend detection
command: ls vercel.json package.json .vercel
exit: 2
at: 2026-11-27T14:05:02Z
raw: all three absent (no vercel.json, no package.json declaring a frontend framework, no Vercel project link)

Deploy URL: n/a
Build status: skip
Health check status: skip
E2E verdict: skip
Phase-3 attempt count: 0
Timestamp: 2026-11-27T14:05:02Z

Verdict: SKIPPED — Non-frontend repo — deploy verification not applicable

Note: the Kamal/VPS lane added by this spec has no configured VPS secrets and is outside stage 5c (Vercel lane). No vercel deploy was run.

## 45-decisions.md

Condition: Pipeline mode for /tmp/opencode/ra-009/specs/009-vps-deployment
Options: lite, full
Chosen: full
Why: classifier: 22 named path(s) include '*.yml', outside docs/, specs/, *.md and scripts/
Reversibility: append a new entry with an explicit lite or full token
At: 2026-11-27T12:37:09Z

