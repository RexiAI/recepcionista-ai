# 012 — Vendor-neutral configuration names: tasks

Source: `00-informal.md`. Breaking rename, same model as spec 011: old names are not read, no alias, no fallback.
Behavior (status codes, validation, signature checks, defaults) is unchanged — only names change.

## Rename table (exact)

| # | Kind | Old | New | Where |
|---|---|---|---|---|
| R1 | Settings field | `meta_verify_token` | `messaging_verify_token` | `app/core/config.py`, `app/api/routers/meta_webhooks.py`, `scripts/deploy_secrets.py`, `tests/support/whatsapp.py` |
| R2 | Settings field | `meta_app_secret` | `messaging_app_secret` | same as R1 |
| R3 | Platform env var | `RECEPTIONIST_META_VERIFY_TOKEN` | `RECEPTIONIST_MESSAGING_VERIFY_TOKEN` | derived from R1 via `env_prefix`; `.env.example`, `.kamal/secrets`, `config/tenants/example.yml`, docs |
| R4 | Platform env var | `RECEPTIONIST_META_APP_SECRET` | `RECEPTIONIST_MESSAGING_APP_SECRET` | derived from R2; same files as R3 |
| R5 | API error code | `META_NOT_CONFIGURED` | `MESSAGING_NOT_CONFIGURED` | `app/api/routers/meta_webhooks.py` (both raises), docs |
| R6 | Error message | `meta verify token is not configured` / `meta app secret is not configured` | `messaging verify token is not configured` / `messaging app secret is not configured` | `app/api/routers/meta_webhooks.py` |
| R7 | Example per-tenant env name | `CALCOM_API_KEY_EXAMPLE`, `CALENDLY_PAT_EXAMPLE` | `CALENDAR_API_KEY_EXAMPLE` | `config/tenants/example.yml` comments |
| R8 | Example per-tenant env name | `WHATSAPP_TOKEN_EXAMPLE` | `MESSAGING_ACCESS_TOKEN_EXAMPLE` | `config/tenants/example.yml` comment |
| R9 | Example per-tenant env name | `CALCOM_API_KEY_ACME` | `CALENDAR_API_KEY_ACME` | `docs/operations/puesta-en-marcha.md`, `docs/operations/datos-del-cliente.md` |
| R10 | Example per-tenant env name | `CALCOM_API_KEY_PELUQUERIA_LOLA` | `CALENDAR_API_KEY_PELUQUERIA_LOLA` | `docs/operations/datos-del-cliente.md` |
| R11 | Example per-tenant env name | `META_TOKEN_PELUQUERIA_LOLA` | `MESSAGING_ACCESS_TOKEN_PELUQUERIA_LOLA` | `docs/operations/datos-del-cliente.md` |

**Unchanged (explicitly kept):** YAML provider identifiers (`provider: calcom | calendly | meta_cloud | in_memory`),
adapter registry keys, class names (`CalcomCalendarGateway`, …), the route path `/v1/webhooks/meta` and module
`meta_webhooks.py`, header names (`x-hub-signature-256`, `X-Twilio-Signature`), the `whatsapp:` YAML block key and
`*_env` key names (`api_key_env`, `access_token_env`), the other error codes (`INVALID_VERIFY_TOKEN`, `INVALID_SIGNATURE`).

## Authorized merged-test changes (name strings only; test IDs/function names kept)

| File | Test / line | Change |
|---|---|---|
| `tests/acceptance/test_s009_ac_009_deploy_secrets.py` | `PLATFORM` list (lines 23–24) | R4, R3 strings |
| `tests/acceptance/test_s009_ac_009_deploy_secrets.py` | `test_s009_ac_009_27_canonical_settings_names_are_allowed` | fixture string R4 |
| `tests/acceptance/test_s007_ac_009_remove_tenant_secret.py` | `test_ac_009_04_example_documents_the_global_secret` | asserted string R4 |
| `tests/acceptance/test_s007_ac_001_webhook_signature.py` | `test_ac_001_05_unconfigured_secret_fails_closed` | `delenv` name R4 |
| `tests/acceptance/test_s007_ac_001_webhook_signature.py` | `test_ac_001_05b_secret_is_read_from_the_environment` | `setenv` name R4, attribute R2 |
| `tests/acceptance/test_s006_ac_001_schema.py` | key tuple (line 90) | string R4 |
| `tests/acceptance/test_s004_ac_002_calendar_schema.py` | `provider_data` `api_key_env` value | R9 string |
| `tests/support/whatsapp.py` | `Settings(...)` kwargs (lines 205–206) | R1, R2 kwargs |
| `tests/support/deploy.py` | `VENDOR_TOKENS` | add `calcom`, `calendly` (extends scan; no removals) |

Any other merged test needing a change is NOT authorized — stop and report. The PR body lists this table.

## Tasks

### Task 1 — Rename platform settings, env vars, and error code (R1–R6)
- `Settings` declares `messaging_verify_token: str | None = None` and `messaging_app_secret: str | None = None`; it declares no field whose name contains `meta`.
- `RECEPTIONIST_MESSAGING_VERIFY_TOKEN` / `RECEPTIONIST_MESSAGING_APP_SECRET` populate those fields; `RECEPTIONIST_META_*` populate nothing.
- `app/api/routers/meta_webhooks.py` raises `ApiError(503, "MESSAGING_NOT_CONFIGURED", ...)` at both former sites with the R6 messages; the string `META_NOT_CONFIGURED` appears nowhere under `app/`.
- Status codes and the 403/401 paths are unchanged.
- `scripts/deploy_secrets.py` platform list contains `messaging_app_secret`, `messaging_verify_token` and no `meta_*` entry.

### Task 2 — Rename in deploy/env artifacts and tenant example (R3, R4, R7, R8)
- `.env.example` and `.kamal/secrets` contain `RECEPTIONIST_MESSAGING_VERIFY_TOKEN` and `RECEPTIONIST_MESSAGING_APP_SECRET`, and no `RECEPTIONIST_META_` substring.
- `config/tenants/example.yml` contains `CALENDAR_API_KEY_EXAMPLE`, `MESSAGING_ACCESS_TOKEN_EXAMPLE`, `RECEPTIONIST_MESSAGING_VERIFY_TOKEN`, `RECEPTIONIST_MESSAGING_APP_SECRET`, and none of the R3/R4/R7/R8 old names.
- `config/tenants/example.yml` still loads and validates as before.

### Task 3 — Repo-wide vendor-name scan test
- New test scans `app/core/config.py`, every file under `config/` (incl. `deploy.yml`, `tenants/*.yml`), `.env.example`, `.kamal/secrets`, `docs/operations/*.md` with `vendor_violations` from `tests/support/deploy.py`.
- `VENDOR_TOKENS` additionally contains `calcom` and `calendly`.
- The scan returns `[]` on the repo. Lowercase provider identifiers and route paths are not env-var-shaped (`IDENTIFIER` regex is uppercase), so they are not flagged; no extra allowlist entries are added beyond the existing canonical-settings / `GITHUB_` / `RUNNER_` rule.
- A fixture containing `CALCOM_API_KEY_X` is reported as a violation.

### Task 4 — Documentation (R3–R5, R9–R11)
- `docs/operations/puesta-en-marcha.md` "Variables de entorno" lists `RECEPTIONIST_MESSAGING_VERIFY_TOKEN` and `RECEPTIONIST_MESSAGING_APP_SECRET` with "Si falta" `503 MESSAGING_NOT_CONFIGURED`.
- "Cambios incompatibles" gains spec-012 rows: messaging verify token var renamed, messaging app secret var renamed, error code now `MESSAGING_NOT_CONFIGURED`, example per-tenant names now role-based — each with operator action. Rows name the old vendor variable only descriptively (as spec 011 did), so the scan stays green; the existing 007 row names the new variable.
- `docs/operations/datos-del-cliente.md` uses R9–R11 new names.
- `docs/adr/0003*` and `README.md` contain no R3/R4/R5 old names; if they document platform env vars, they use the new names.
- No file outside `docs/changes/` and `docs/research/` contains `RECEPTIONIST_META_` or `META_NOT_CONFIGURED`.

## Out of scope (follow-up candidates)
- Python constants `TWILIO_SAMPLE_RATE` (`app/adapters/voice/selfhosted/`), `META_PREFIX` (`app/core/webhook_signatures.py`) — code constants describing a vendor wire format, not configuration.
- Test fixture constants `CALCOM_*`, `TWILIO_TOKEN`, `TENANT_TWILIO_TOKEN` in `tests/support/` — test data, not config.
- `whatsapp:` YAML block key and `meta_webhooks.py` module name — schema/route rename would exceed "names of env vars / error codes".

## Decisions (recorded, human pre-approved "ok to all")
- Per-tenant example names use no `RECEPTIONIST_` prefix (`CALENDAR_API_KEY_<TENANT>`), because `RECEPTIONIST_*` is the platform `Settings` namespace and the scan allowlists exactly those; the informal `RECEPTIONIST_CALENDAR_API_KEY` was an "e.g.".
- Calcom and Calendly examples share `CALENDAR_API_KEY_EXAMPLE` (blocks are alternatives).

## Open questions
None.
