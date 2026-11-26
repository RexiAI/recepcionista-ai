# 003-tenant-yaml-config

> Spec pipeline archive. Original source: `specs/003-tenant-yaml-config/` (deleted by this script).
> Archived: 2026-11-26

## Original ask

# 003 — Multi-tenant YAML configuration + provider factories

## Why
Today everything lives in one flat `.env` (`app/core/config.py`, `RECEPTIONIST_*`).
We are moving to a multi-tenant product: each customer business (tenant) chooses
its own features and providers. Non-secret configuration moves to YAML; secrets
stay in environment variables / `.env`.

## What
- One YAML file per tenant under a configurable directory (e.g. `config/tenants/<tenant_id>.yml`),
  loaded and validated (pydantic) **at startup only** — no hot reload.
- Invalid YAML or unknown keys ⇒ app refuses to start with a clear error naming file + key.
- Secrets are never in YAML. YAML references them by env var name
  (e.g. `api_key_env: CALCOM_API_KEY_ACME`). Missing referenced env var ⇒ startup error.
- Per-tenant keys (initial set):
  - `tenant_id`, `display_name`, `timezone` (IANA), `locale`/`country`
  - `contact_mode`: `ai_voice` | `whatsapp_followup` (mutually exclusive; `ai_voice` is the premium plan)
  - `calendar.provider`: `in_memory` | `calcom` | `calendly` | `booksy` (+ provider settings)
  - `whatsapp.provider`: `in_memory` | `meta_cloud` (+ phone number id, template names)
  - `voice.provider`: `vapi` | `retell`
  - `staff`: list of bookable people (name, provider-side id)
  - `slots`: `max_options`, `slot_length_minutes`, `booking_horizon_days`, `display_format` (see 005)
  - `owner_phone`
- Global (non-tenant) settings (db url, webhook secret) stay env.
- Factory pattern: `CalendarProviderFactory`, `MessagingProviderFactory`, `VoiceProviderFactory`
  build the adapter for a tenant from its config, behind the existing ports in `app/domain/ports.py`.
  Unknown provider name ⇒ startup error. Adding a provider = one registration, no if/else chains.
- Inbound webhooks resolve tenant (by called number / WhatsApp phone_number_id) to its container.
- Migration: existing `.env` keys keep working for a single default tenant OR are documented as removed
  (choose conservative: keep `.env` secrets, move policy keys to `config/tenants/default.yml`).
- `config/tenants/example.yml` committed as documented template; real tenant files may be gitignored.

## Decisions (human, 2026-11-25)
- Tenant routing keys: `voice.phone_number` (E.164) and `whatsapp.phone_number_id`. Duplicates across tenants ⇒ startup error.
  Voice webhook must capture the called number (today it only carries `call_id`).
- No tenant match ⇒ 404 `UNKNOWN_TENANT`, logged. No fallback to a default tenant.
- New messaging port (WhatsApp: text, interactive buttons ≤3, list ≤10 rows, templates); `SmsGateway` stays separate.
- Config coherence enforced at startup: `whatsapp` section required for all tenants (inbound flow 007 applies to both modes);
  `contact_mode: ai_voice` additionally requires `voice`.
- WhatsApp provider: Meta WhatsApp Cloud API direct (`meta_cloud`), no Twilio. Calendar MVP: Cal.com cloud free plan + Calendly.
- (2026-11-25, round 2) Schema accepts ONLY providers that have a registered adapter in this spec
  (`in_memory`, `vapi`, `retell`). `calcom`/`calendly`/`booksy`/`meta_cloud` are added to the schema by the
  spec that implements them (004/006), never accepted earlier.
- Real tenant numbers/ids are supplied by each customer; committed `default.yml`/`example.yml` use placeholders;
  real tenant files are gitignored.
- `locale` = BCP-47, `country` = ISO-3166 alpha-2, validated against the official list via the `pycountry` library (human approved the new dependency).
- (2026-11-25, round 3) Retell and Vapi are dropped as products (too expensive). The YAML schema must NOT accept
  `vapi` or `retell`. `voice.provider` accepts only `in_memory` in this spec; a self-hosted voice provider
  (VPS + DeepSeek) will be added by its own later spec. Existing Retell/Vapi adapter code is not reachable via config.
- (2026-11-25, round 4) Remove the Retell/Vapi adapters (`app/adapters/voice/retell.py`, `vapi.py`), their webhook
  vendor-map entries and their tests in this spec (dead code; git history keeps them).
- (2026-11-25, round 5) Tenant `plan` block in YAML: `plan.id` (`es_whatsapp_30` | `es_whatsapp_voice_60` | `us_premium_600`),
  `plan.voice_minutes_per_month` (int ≥0; e.g. 0 / 90 / 3000), `plan.whatsapp_followups_per_month` (e.g. 90 for the 30 € plan).
  Validated at startup: `contact_mode: ai_voice` requires `voice_minutes_per_month > 0`. Enforcement of limits is done by
  the specs that consume them (006, 010); this spec only defines and validates the keys.
  `docs/operations/*.md` are updated later (spec 008), not here.

## Out of scope
Admin UI (spec 005), new providers' real behavior (004), WhatsApp flows (006/007).
- (round 6) `plan` block is required for every tenant. Add optional `telephony.phone_number` (E.164) as a routing key for
  `whatsapp_followup` tenants (missed-call lookup); uniqueness across tenants like other routing keys.
- (round 7, 2026-11-26) Placeholders: committed YAML use fictional but valid US numbers `+1 305 555 01xx`.
  Phone validation is per tenant country: every tenant phone (owner_phone, voice/telephony numbers) and every
  SMS/WhatsApp recipient must be a valid number for the tenant's `country` (e.g. ES ⇒ +34 Spanish numbers,
  US ⇒ NANP). Replace the US-only `is_us_e164` check in the SMS gateway. Use the `phonenumbers` library
  (libphonenumber port; human approved). Customer (caller) numbers are not restricted to tenant country.
- (round 7) `/v1/calls/{call_id}/outcome` uses tenant `default`, 404 `UNKNOWN_TENANT` if missing (approved, temporary until spec 010).

## Tasks

# 003 — Multi-tenant YAML configuration + provider factories: tasks

Source: `00-informal.md` incl. "## Decisions (human, 2026-11-25)".
Stack: Python / FastAPI, pydantic v2. Config is loaded **once at startup**; no hot reload.
All startup failures below raise a single typed `TenantConfigError` whose message names
the tenant file path and the offending key (dotted path, e.g. `calendar.provider`).

## Task 1 — Tenant config schema (pydantic model)
Scenarios: `20-acceptance/AC-001-tenant-config-schema.md`
- A pydantic model `TenantConfig` (frozen, `extra="forbid"` on every nested model) with keys:
  `tenant_id`, `display_name`, `timezone`, `locale`, `country`, `contact_mode`, `calendar`,
  `whatsapp`, `voice`, `staff`, `slots`, `owner_phone`, `plan`, optional `telephony`.
- `contact_mode` ∈ {`ai_voice`, `whatsapp_followup`}; any other value is a validation error.
- `timezone` must be a valid IANA zone (resolvable by `zoneinfo.ZoneInfo`); otherwise error on `timezone`.
- Provider enums list ONLY providers with an adapter registered in this spec:
  `calendar.provider` ∈ {`in_memory`}; `whatsapp.provider` ∈ {`in_memory`}; `voice.provider` ∈ {`in_memory`}.
  `calcom`/`calendly`/`booksy`/`meta_cloud` are rejected by the schema (added by specs 004/006).
  `vapi`/`retell` are rejected by the schema (dropped as products, round 3); a self-hosted voice provider
  is added by a later spec.
- `locale` is a BCP-47 tag matching `^[a-z]{2,3}(-[A-Z][a-z]{3})?(-([A-Z]{2}|[0-9]{3}))?$` (e.g. `es-ES`);
  `country` is ISO-3166-1 alpha-2 matching `^[A-Z]{2}$` (e.g. `ES`) AND present in the official list via
  `pycountry.countries.get(alpha_2=...)` (e.g. `ZZ` refused). When `locale` has a 2-letter region subtag,
  that subtag must also be in the official list (e.g. `es-ZZ` refused); numeric (UN M.49) regions are shape-checked only.
  Otherwise error on that key. `pycountry` is added as a pinned runtime dependency.
- Optional `telephony` block with optional `telephony.phone_number` (missed-call routing key for
  `whatsapp_followup` tenants; not restricted by `contact_mode`).
- `voice.phone_number`, `telephony.phone_number` and `owner_phone` are E.164 (`^\+[1-9]\d{1,14}$`); otherwise error on that key.
- `whatsapp.phone_number_id` is a non-empty string; `whatsapp` also carries template names (mapping name→string).
- `staff` is a list of `{name, provider_id}`, both non-empty strings.
- `slots`: `max_options`, `slot_length_minutes`, `booking_horizon_days` are integers ≥ 1;
  `display_format` is a string (semantics owned by spec 005).
- `plan` block (required): `plan.id` ∈ {`es_whatsapp_30`, `es_whatsapp_voice_60`, `us_premium_600`};
  `plan.voice_minutes_per_month` and `plan.whatsapp_followups_per_month` are integers ≥ 0. Otherwise error on that key.
  This spec only defines and validates the keys; limit enforcement belongs to specs 006/010.
- Coherence: `contact_mode: ai_voice` requires `plan.voice_minutes_per_month > 0`; otherwise error on
  `plan.voice_minutes_per_month`. No other `plan.id`↔value coupling is enforced.
- Coherence: `whatsapp` section is required for every tenant; `contact_mode: ai_voice` additionally
  requires `voice`. `whatsapp_followup` without `voice` is valid.
- Provider settings never contain a secret value: secrets appear only as fields whose name ends in
  `_env` (e.g. `api_key_env`), holding an env var **name** matching `^[A-Z][A-Z0-9_]*$`.
- Unknown keys at any level are a validation error naming the key.

## Task 2 — Tenant config loader (directory, secrets, uniqueness)
Scenarios: `20-acceptance/AC-002-tenant-config-loader.md`
- Directory is configurable via env `RECEPTIONIST_TENANTS_DIR`, default `config/tenants`.
- Loads every `*.yml` file in the directory except `example.yml`; returns a mapping `tenant_id → TenantConfig`.
- File stem must equal `tenant_id`; mismatch ⇒ `TenantConfigError` naming file and `tenant_id`.
- Malformed YAML ⇒ `TenantConfigError` naming the file. Schema failure ⇒ error naming file + key.
- Every `*_env` reference must name a set, non-empty env var; else `TenantConfigError` naming file,
  key, and env var name (never its value).
- A phone number appearing as `voice.phone_number` or `telephony.phone_number` in two different tenants (same key or
  across the two keys) ⇒ `TenantConfigError` naming both files and the keys. The same number in both keys of ONE tenant is allowed.
- Duplicate `whatsapp.phone_number_id` across tenants ⇒
  `TenantConfigError` naming both files and the key.
- Directory missing or containing zero tenant files ⇒ `TenantConfigError`.
- Loading happens in app startup (`create_app`/lifespan); a `TenantConfigError` prevents the app from starting.

## Task 3 — Messaging port (WhatsApp) + in-memory adapter
Scenarios: `20-acceptance/AC-003-messaging-port.md`
- New `MessagingGateway` protocol in `app/domain/ports.py`, separate from `SmsGateway` (unchanged), with:
  `send_text(to, body)`, `send_buttons(to, body, buttons)`, `send_list(to, body, rows)`,
  `send_template(to, template_name, params)`; each returns `Ok[None] | Err[MessagingError]`.
- `MessagingError` is a typed domain error with a `code`.
- `send_buttons` with 0 or more than 3 buttons ⇒ `Err` code `TOO_MANY_BUTTONS` / `NO_BUTTONS`;
  `send_list` with 0 or more than 10 rows ⇒ `Err` `TOO_MANY_ROWS` / `NO_ROWS`. Limits are enforced
  in one shared validation used by every adapter, before any send.
- `InMemoryMessagingGateway` records sent messages in order for inspection.
- No vendor SDK type appears in the port signature.

## Task 4 — Provider factories (registration, no if/else)
Scenarios: `20-acceptance/AC-004-provider-factories.md`
- `CalendarProviderFactory`, `MessagingProviderFactory`, `VoiceProviderFactory` each hold a registry
  `provider name → builder(TenantConfig) → port`. Adding a provider is one `register(name, builder)` call.
- Initial registrations: calendar `in_memory`; messaging `in_memory`; voice `in_memory` (new
  `InMemoryVoicePlatform`, vendor name `in_memory`, implementing `VoicePlatform`). Retell/Vapi are not registered. Calendar `in_memory` uses the tenant's `slots.slot_length_minutes` and `timezone`.
- Building for a provider name with no registration in that factory instance ⇒ `TenantConfigError`
  naming tenant and provider (defensive; the schema already restricts names to registered providers).
- Every provider name accepted by the schema enums has a registration in the default factories.
- Registering the same name twice ⇒ error.
- Factory dispatch contains no `if`/`elif`/`match` chain over provider names.

## Task 5 — Per-tenant containers + tenant resolution
Scenarios: `20-acceptance/AC-005-tenant-registry.md`
- At startup, one `TenantContainer` per tenant is built via the factories (calendar, messaging,
  voice if configured, plus config). All factory errors surface at startup.
- `TenantRegistry` resolves `by_called_number(e164)` (matches `voice.phone_number`), `by_telephony_number(e164)`
  (matches `telephony.phone_number`; consumed by spec 006) and `by_whatsapp_phone_number_id(id)` to a
  `TenantContainer`, or returns `None`. No fallback to any default tenant.
- Global settings (`database_url`, `webhook_secret`) remain in env `Settings`; tenant policy keys
  (`owner_phone`, `slot_length_minutes`, `booking_horizon_days`, `calendar_timezone`) are removed from `Settings`.

## Task 6 — Voice webhook resolves tenant by called number
Scenarios: `20-acceptance/AC-006-voice-webhook-tenant.md`
- `EndOfCallEvent` gains `called_number` (E.164 string). `InMemoryVoicePlatform` normalizes a vendor-neutral
  JSON payload with top-level `call_id`, `called_number`, `duration_seconds`, `detected_languages`, `outcome`,
  `ended_at` (optional `cost_minor_units`); missing/invalid `called_number` ⇒ `VoiceParseError` with field
  `called_number` ⇒ 400 `INVALID_PAYLOAD`.
- The route serves vendor `in_memory` only; Retell/Vapi are removed by Task 8.
- `POST /webhooks/voice/{vendor}/end-of-call` resolves the tenant by `called_number` after
  normalization; no match ⇒ 404 `UNKNOWN_TENANT`, with a log record containing the called number and vendor.
- The matched tenant's adapters (e.g. its `owner_phone`, calendar) are the ones used to handle the call.
- Signature check still runs before body parsing (unchanged ordering).

## Task 7 — Migration, default/example tenant files, gitignore
Scenarios: `20-acceptance/AC-007-migration-files.md`
- `config/tenants/example.yml` committed: a valid tenant file covering every key, with a comment per key,
  using only `in_memory` providers so it validates; it is never loaded as a tenant (Task 2).
  All phone numbers / ids are placeholders: fictional but valid US numbers `+1305555 01xx` (`+13055550100`–`+13055550199`),
  `phone_number_id` like `"000000000000000"`; committed files use `country: US` so placeholders pass Task 9 validation.
- `config/tenants/default.yml` committed, holding the former `.env` policy values
  (`slot_length_minutes: 60`, `booking_horizon_days: 7`, `timezone: America/New_York`), valid against the schema,
  with placeholder `owner_phone`, `voice.phone_number`, `whatsapp.phone_number_id` distinct from example.yml's.
  Real numbers/ids are supplied per customer in gitignored tenant files only.
- Both `example.yml` and `default.yml` include a valid `plan` block (example.yml documents every `plan` key and the
  three allowed `plan.id` values in comments).
- `.gitignore` ignores `config/tenants/*.yml` except `example.yml` and `default.yml`.
- README (or docs) states: removed env keys (`RECEPTIONIST_OWNER_PHONE`, `RECEPTIONIST_SLOT_LENGTH_MINUTES`,
  `RECEPTIONIST_BOOKING_HORIZON_DAYS`, `RECEPTIONIST_CALENDAR_TIMEZONE`) and the new `RECEPTIONIST_TENANTS_DIR`.

## Task 8 — Remove Retell/Vapi voice adapters (dead code)
Scenarios: `20-acceptance/AC-008-remove-retell-vapi.md`
- Delete `app/adapters/voice/retell.py` and `app/adapters/voice/vapi.py`; `app.adapters.voice.retell` and
  `app.adapters.voice.vapi` are not importable. `app/adapters/voice/normalize.py` stays only if
  `InMemoryVoicePlatform` uses it.
- The webhook vendor map contains only `in_memory`. A correctly signed POST to
  `/webhooks/voice/retell/end-of-call` or `/webhooks/voice/vapi/end-of-call` returns 404 `UNKNOWN_VOICE_VENDOR`
  (existing unknown-vendor path; signature check still runs first).
- Tests and test support that exist only for Retell/Vapi (`tests/unit/adapters/test_voice_adapters.py` vendor cases,
  Retell/Vapi payload builders in `tests/support/payloads.py`) are deleted. Tests covering vendor-neutral behavior
  (webhook auth, end-of-call handling, health) are migrated to the `in_memory` payload, keeping their scenario IDs.
- `grep -rniE "retell|vapi" app tests` returns no match, except the AC-008 tests asserting removal.
- README no longer lists Retell/Vapi as supported voice vendors. Archived `docs/changes/*` and `docs/research/*`
  are historical and are not edited.

## Task 9 — Per-tenant-country phone validation (`phonenumbers`)
Scenarios: `20-acceptance/AC-009-tenant-country-phones.md`
- `phonenumbers` (libphonenumber port) added as a pinned runtime dependency.
- One shared domain function `is_valid_for_country(number, country) -> bool`: true iff the E.164 string parses and
  `phonenumbers.is_valid_number_for_region(parsed, country)` is true (ES ⇒ Spanish +34 numbers, US ⇒ US NANP numbers).
- Schema (Task 1): `owner_phone`, `voice.phone_number`, `telephony.phone_number` must satisfy
  `is_valid_for_country(..., tenant.country)`; otherwise validation fails naming that key.
- SMS gateway: `InMemorySmsGateway` is built per tenant with the tenant's `country` (via the factory); `send(to, ...)`
  returns `Err(SmsError(INVALID_RECIPIENT, ...))` when `to` is not valid for that country. The `is_us_e164` check
  is removed from the SMS gateway.
- Customer (caller) numbers are not restricted to the tenant country: `CallerDetails` callback validation
  (`app/domain/caller.py`) is unchanged by this task, and WhatsApp messages to customers are not country-checked
  (see open question 1).

## Task 10 — `/v1/calls/{call_id}/outcome` uses tenant `default`
Scenarios: `20-acceptance/AC-010-outcome-default-tenant.md`
- The outcome endpoint runs the call flow with the `TenantContainer` of tenant_id `default` (its calendar, SMS
  gateway, `owner_phone`, slots). Temporary until spec 010.
- If no tenant `default` is loaded, the endpoint returns 404 `UNKNOWN_TENANT`; the app still starts.

## Open questions (non-blocking)
1. Round 7 says "every SMS/WhatsApp recipient must be valid for the tenant's country" and also "customer (caller)
   numbers are not restricted". WhatsApp follow-ups go to customers, so the two conflict for WhatsApp. Default
   applied: country check covers tenant phones + SMS (owner) recipients only; WhatsApp customer recipients are not
   country-checked. Confirm, or name the WhatsApp recipients that must be country-checked (e.g. owner only).

Resolved 2026-11-25 round 2: provider enums limited to implemented providers; locale/country formats;
placeholders in committed files + gitignored real tenant files.
Resolved 2026-11-25 round 4: Retell/Vapi adapters, vendor-map entries and tests removed in this spec (Task 8);
the Retell/Vapi called-number field question is moot.
Resolved 2026-11-25 round 5: `plan` block added (Task 1); `docs/operations/*.md` updated later in spec 008, not here.
Resolved round 6: `plan` required (confirmed); optional `telephony.phone_number` routing key added (Tasks 1, 2, 5).
Resolved round 7 (2026-11-26): placeholders `+1305555 01xx`; per-country validation (Task 9); outcome endpoint default tenant (Task 10).

## Acceptance scenarios

## AC-001-01 — Valid ai_voice tenant is accepted
## AC-001-02 — Valid whatsapp_followup tenant without voice is accepted
## AC-001-03 — Unknown contact_mode rejected
## AC-001-04 — ai_voice without voice rejected
## AC-001-05 — Missing whatsapp section rejected
## AC-001-06 — Invalid IANA timezone rejected
## AC-001-07 — Unknown nested key rejected
## AC-001-08 — Unknown calendar provider rejected
## AC-001-09 — Non-E.164 phone rejected
## AC-001-10 — Slot integers must be at least 1
## AC-001-11 — Env reference must be an env var name
## AC-001-12 — Not-yet-implemented provider rejected
## AC-001-13 — meta_cloud rejected until implemented
## AC-001-14 — Valid locale and country accepted
## AC-001-15 — Malformed locale rejected
## AC-001-16 — Malformed country rejected
## AC-001-17 — Country not in ISO-3166 list rejected
## AC-001-18 — Locale region not in ISO-3166 list rejected
## AC-001-19 — retell voice provider rejected
## AC-001-20 — vapi voice provider rejected
## AC-001-21 — Valid plan accepted
## AC-001-22 — Unknown plan id rejected
## AC-001-23 — Negative voice minutes rejected
## AC-001-24 — Negative WhatsApp followups rejected
## AC-001-25 — ai_voice with zero voice minutes rejected
## AC-001-26 — whatsapp_followup with zero voice minutes accepted
## AC-001-27 — Missing plan rejected
## AC-001-28 — telephony.phone_number accepted
## AC-001-29 — Non-E.164 telephony number rejected
## AC-001-30 — Unknown key under telephony rejected
## AC-002-01 — Loads all tenant files, skips example.yml
## AC-002-02 — Directory taken from RECEPTIONIST_TENANTS_DIR
## AC-002-03 — Malformed YAML names the file
## AC-002-04 — Schema error names file and key
## AC-002-05 — File stem must match tenant_id
## AC-002-06 — Missing referenced env var
## AC-002-07 — Empty referenced env var treated as missing
## AC-002-08 — Duplicate voice number across tenants
## AC-002-09 — Duplicate whatsapp phone_number_id across tenants
## AC-002-10 — Empty directory refused
## AC-002-11 — App refuses to start on invalid config
## AC-002-12 — Duplicate telephony number across tenants
## AC-002-13 — Telephony number colliding with another tenant's voice number
## AC-002-14 — Same number in voice and telephony of one tenant allowed
## AC-003-01 — Send text is recorded
## AC-003-02 — Three buttons accepted
## AC-003-03 — Four buttons rejected
## AC-003-04 — Zero buttons rejected
## AC-003-05 — Ten list rows accepted
## AC-003-06 — Eleven list rows rejected
## AC-003-07 — Zero list rows rejected
## AC-003-08 — Template send recorded
## AC-004-01 — Builds in_memory calendar with tenant slot length and timezone
## AC-004-02 — Builds in_memory messaging
## AC-004-03 — Builds voice adapter by name
## AC-004-04 — Unregistered provider is a startup error
## AC-004-05 — New provider via one registration
## AC-004-06 — Duplicate registration rejected
## AC-004-07 — Every schema-accepted provider is registered by default
## AC-005-01 — Resolve by called number
## AC-005-02 — Resolve by WhatsApp phone_number_id
## AC-005-03 — No match returns None, no default fallback
## AC-005-04 — whatsapp_followup tenant has no voice adapter
## AC-005-05 — Policy keys no longer in Settings
## AC-005-06 — Resolve by telephony number
## AC-005-07 — Telephony lookup with no match returns None
## AC-006-01 — Called number captured from in_memory payload
## AC-006-02 — Non-E.164 called number is a parse error
## AC-006-03 — Missing called number returns 400
## AC-006-04 — Unknown tenant returns 404 and is logged
## AC-006-05 — Matched tenant's adapters handle the call
## AC-006-06 — Signature still checked first
## AC-007-01 — example.yml validates
## AC-007-02 — default.yml carries former .env policy values
## AC-007-03 — Real tenant files are gitignored
## AC-007-04 — Removed env keys documented
## AC-007-05 — Committed files use placeholder numbers
## AC-007-06 — Committed files include a valid plan
## AC-007-07 — Placeholder files load and owner SMS succeeds
## AC-008-01 — Retell adapter module removed
## AC-008-02 — Vapi adapter module removed
## AC-008-03 — Old Retell webhook path returns 404
## AC-008-04 — Old Vapi webhook path returns 404
## AC-008-05 — Vendor map holds only in_memory
## AC-009-01 — ES tenant with Spanish owner accepted
## AC-009-02 — ES tenant with US owner refused
## AC-009-03 — US tenant with +1 305 owner accepted
## AC-009-04 — US tenant with Spanish voice number refused
## AC-009-05 — Telephony number checked against tenant country
## AC-009-06 — Well-formed but invalid number refused
## AC-009-07 — SMS to owner in ES tenant delivered
## AC-009-08 — SMS to foreign number from ES tenant refused
## AC-009-09 — SMS gateway no longer US-only
## AC-010-01 — Default tenant's owner is notified
## AC-010-02 — Missing default tenant returns 404

## Verification

# Verification — spec 003-tenant-yaml-config

Attempt 1, phase 1 (SPEC_LOOP_COUNT=0, SPEC_PHASE1_RETRIES=0). Mode: full.

## Verdict: FAIL

Failing gate IDs: `traceability`

Reasons:
1. `traceability` exit 1, 20 findings. Two belong to spec 003: **AC-008-02** and **AC-008-04** have no test whose name carries the ID. Behavior is exercised by `test_ac_008_01_02_vendor_adapter_modules_are_gone` and `test_ac_008_03_04_old_vendor_paths_are_404` (combined-ID names), but the script matches per-ID and the gate is authoritative. Fix: name each test (or parametrize ids) so `AC-008-02`/`ac_008_02` and `AC-008-04`/`ac_008_04` appear.
2. The other 18 findings (AC-004-08..11, AC-005-08..13, AC-007-08..10, AC-008-06..10) are headings in untracked in-flight folders specs/004..010, whose IDs collide with spec 003's per-task ID namespace (`AC-<task>-<n>` not `AC-<spec>-<n>`). Not code defects of spec 003, but they make the gate exit 1 on this tree; resolve by keeping those folders out of the scan (e.g. run on a tree without them) or renumbering IDs. Recorded, routed to orchestrator.

All other gates clean: test-suite 313 passed exit 0; complexity (ruff C901, max 6) exit 0; design-principles 0 FAIL / 15 WARN exit 0; spot-check 2/2 correct.

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --json
exit: 1
at: 2026-11-26T09:14:24Z

{
  "checks": [1, 2],
  "passes": ["AC-001-01 — traced to a test", "AC-001-02 — traced to a test", "AC-001-03 — traced to a test", "AC-001-04 — traced to a test", "AC-001-05 — traced to a test", "AC-001-06 — traced to a test", "AC-001-07 — traced to a test", "AC-001-08 — traced to a test", "AC-001-09 — traced to a test", "AC-001-10 — traced to a test", "AC-001-11 — traced to a test", "AC-001-12 — traced to a test", "AC-001-13 — traced to a test", "AC-001-14 — traced to a test", "AC-001-15 — traced to a test", "AC-001-16 — traced to a test", "AC-001-17 — traced to a test", "AC-001-18 — traced to a test", "AC-001-19 — traced to a test", "AC-001-20 — traced to a test", "AC-001-21 — traced to a test", "AC-001-22 — traced to a test", "AC-001-23 — traced to a test", "AC-001-24 — traced to a test", "AC-001-25 — traced to a test", "AC-001-26 — traced to a test", "AC-001-27 — traced to a test", "AC-001-28 — traced to a test", "AC-001-29 — traced to a test", "AC-001-30 — traced to a test", "AC-002-01 — traced to a test", "AC-002-02 — traced to a test", "AC-002-03 — traced to a test", "AC-002-04 — traced to a test", "AC-002-05 — traced to a test", "AC-002-06 — traced to a test", "AC-002-07 — traced to a test", "AC-002-08 — traced to a test", "AC-002-09 — traced to a test", "AC-002-10 — traced to a test", "AC-002-11 — traced to a test", "AC-002-12 — traced to a test", "AC-002-13 — traced to a test", "AC-002-14 — traced to a test", "AC-002-15 — traced to a test", "AC-002-16 — traced to a test", "AC-003-01 — traced to a test", "AC-003-02 — traced to a test", "AC-003-03 — traced to a test", "AC-003-04 — traced to a test", "AC-003-05 — traced to a test", "AC-003-06 — traced to a test", "AC-003-07 — traced to a test", "AC-003-08 — traced to a test", "AC-004-01 — traced to a test", "AC-004-02 — traced to a test", "AC-004-03 — traced to a test", "AC-004-04 — traced to a test", "AC-004-05 — traced to a test", "AC-004-06 — traced to a test", "AC-004-07 — traced to a test", "AC-005-01 — traced to a test", "AC-005-02 — traced to a test", "AC-005-03 — traced to a test", "AC-005-04 — traced to a test", "AC-005-05 — traced to a test", "AC-005-06 — traced to a test", "AC-005-07 — traced to a test", "AC-006-01 — traced to a test", "AC-006-02 — traced to a test", "AC-006-03 — traced to a test", "AC-006-04 — traced to a test", "AC-006-05 — traced to a test", "AC-006-06 — traced to a test", "AC-007-01 — traced to a test", "AC-007-02 — traced to a test", "AC-007-03 — traced to a test", "AC-007-04 — traced to a test", "AC-007-05 — traced to a test", "AC-007-06 — traced to a test", "AC-007-07 — traced to a test", "AC-008-01 — traced to a test", "AC-008-03 — traced to a test", "AC-008-05 — traced to a test", "AC-009-01 — traced to a test", "AC-009-02 — traced to a test", "AC-009-03 — traced to a test", "AC-009-04 — traced to a test", "AC-009-05 — traced to a test", "AC-009-06 — traced to a test", "AC-009-07 — traced to a test", "AC-009-08 — traced to a test", "AC-009-09 — traced to a test", "AC-010-01 — traced to a test", "AC-010-02 — traced to a test"],
  "fails": ["AC-004-08 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-004-09 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-004-10 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-004-11 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-005-08 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-005-09 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-005-10 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-005-11 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-005-12 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-005-13 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-007-08 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-007-09 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-007-10 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-008-02 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-008-04 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-008-06 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-008-07 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-008-08 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-008-09 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-008-10 — scenario defined in specs/*/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced."]
}

Spec-003 scenario headings: 95; spec-003 untraced: AC-008-02, AC-008-04 (93/95 traced).

## Evidence: full test suite

command: uv run pytest -q -rs
exit: 0
at: 2026-11-26T09:14:10Z
Test-run hash: cf59a1159c71ae82b8fe6cb470beba4ba63b95705791b8291066ede6ef8ffa88

SUMMARY: mode=run exit=0 signal=0 log_lines=11 log=/tmp/opencode/v3/suite.log
Progress lines: 5 rows of dots, 313 tests, 100%; no failures, no skips (-rs reported none). Pre-run hash == post-run hash.
full log: §Raw log: full test suite

## Evidence: complexity gate

command: uv run ruff check --select C901 app tests
exit: 0
at: 2026-11-26T09:14:44Z

All checks passed!
(pyproject [tool.ruff.lint.mccabe] max-complexity = 6; full `uv run ruff check app tests` also exit 0: All checks passed!)

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh --json
exit: 0
at: 2026-11-26T09:14:44Z

{
  "tier": "mvp",
  "gates": ["complexity", "dry", "yagni", "solid", "component-per-file", "property-tests", "comments", "naming", "null-discipline"],
  "fails": [],
  "warns": [{ "message": "Possible duplication (2x identical 4-line block, first at ./app/domain/call_log.py:5): from dataclasses import dataclass /from datetime import datetime /from app.domain.enums import CallOutcome, Language /from __future__ import annotations", "file": "./app/domain/call_log.py", "line": "5" }, { "message": "Possible duplication (2x identical 4-line block, first at ./app/domain/call_log.py:16): duration_seconds: int /detected_languages: tuple[Language, ...] /outcome: CallOutcome /call_id: str", "file": "./app/domain/call_log.py", "line": "16" }, { "message": "LSP: 3 isinstance checks in one file (python) — ./app/services/booking_service.py (suggests broken substitutability or type dispatch)", "file": "./app/services/booking_service.py", "line": "" }, { "message": "Comments: comment restates the following line (./session-start-check.sh:25)", "file": "./session-start-check.sh", "line": "25" }, { "message": "Comments: comment restates the following line (./session-start-check.sh:43)", "file": "./session-start-check.sh", "line": "43" }, { "message": "Comments: comment restates the following line (./session-end-check.sh:14)", "file": "./session-end-check.sh", "line": "14" }, { "message": "Comments: comment restates the following line (./session-end-check.sh:38)", "file": "./session-end-check.sh", "line": "38" }, { "message": "Naming: more than three parameters (send_buttons) (./app/adapters/messaging/in_memory.py:41)", "file": "./app/adapters/messaging/in_memory.py", "line": "41" }, { "message": "Naming: more than three parameters (send_list) (./app/adapters/messaging/in_memory.py:46)", "file": "./app/adapters/messaging/in_memory.py", "line": "46" }, { "message": "Naming: more than three parameters (SentMessage) (./app/adapters/messaging/in_memory.py:53)", "file": "./app/adapters/messaging/in_memory.py", "line": "53" }, { "message": "Naming: more than three parameters (__init__) (./app/api/errors.py:12)", "file": "./app/api/errors.py", "line": "12" }, { "message": "Naming: more than three parameters (Factories) (./app/core/tenant_factories.py:97)", "file": "./app/core/tenant_factories.py", "line": "97" }, { "message": "Naming: more than three parameters (send_buttons) (./app/domain/ports.py:56)", "file": "./app/domain/ports.py", "line": "56" }, { "message": "Naming: more than three parameters (send_list) (./app/domain/ports.py:58)", "file": "./app/domain/ports.py", "line": "58" }, { "message": "Naming: more than three parameters (__init__) (./app/services/end_of_call.py:29)", "file": "./app/services/end_of_call.py", "line": "29" }]
}

0 FAIL, 15 WARN (flagged to Architect, not a stop).

## Evidence: scenario-to-behavior spot check

command: manual read of tests/acceptance/test_s003_ac_002_tenant_loader.py and tests/acceptance/test_s003_ac_008_remove_retell_vapi.py against 20-acceptance
exit: 0
at: 2026-11-26T09:15:08Z

- AC-002-03 (malformed YAML names file): test writes "tenant_id: [unclosed" to acme.yml, asserts TenantConfigError match "acme.yml" — matches Given/When/Then.
- AC-008-04 (old Vapi path 404): parametrized vendor="vapi" posts signed JSON to /v1/webhooks/voice/vapi/end-of-call, asserts 404 and code UNKNOWN_VOICE_VENDOR — matches (path carries the app's /v1 prefix).
Result: 2/2 correct assertions.

## Finding: no unaccounted behavior

Skim of diff (voice adapters retell/vapi deleted, config/deps/webhooks/sms changes) maps to tasks 1–10; no unaccounted logic identified. Not a command-backed check.

## Raw log: full test suite

command: uv run pytest -q -rs
exit: 0
at: 2026-11-26T09:14:10Z

........................................................................ [ 23%]
........................................................................ [ 46%]
........................................................................ [ 69%]
........................................................................ [ 92%]
.........................                                                [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/fastapi/testclient.py:1
  /home/dbueno/projects/recepcionista-ai/.venv/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

---

# Re-verification — attempt 2, phase 1

Scoped: re-ran `traceability` (checks 1 and 2, default) and `test-suite`. Unchanged gates stand from attempt 1: complexity exit 0, design-principles exit 0 (0 FAIL / 15 WARN), spot-check 2/2.
Changes since attempt 1: AC-008-01..04 split into individually named tests; specs/004..010 moved out of the repo (specs/ = 003-tenant-yaml-config, assets).

## Verdict (attempt 2): PASS

## Evidence: scenario traceability (attempt 2)

command: .standards/scripts/check-scenario-traceability.sh --json
exit: 0
at: 2026-11-26T10:24:46Z

{"checks": [1, 2], "passes_count": 95, "fails": []}
Delta: 95/95 spec-003 scenarios traced (was 93/95 + 18 cross-spec findings); fails [].

## Evidence: full test suite (attempt 2)

command: uv run pytest -q -rs
exit: 0
at: 2026-11-26T10:24:47Z
Test-run hash: 7ae4fd381c6b04557f13fe8d5c1c045ed4fb2238aa84e3a28eba6811098a5fe6

SUMMARY: mode=run exit=0 signal=0 log_lines=11 log=/tmp/opencode/v3/suite2.log
313 tests, 100%, no failures, no skips. Pre-run hash == post-run hash.
full log: §Raw log: full test suite (attempt 2)

## Raw log: full test suite (attempt 2)

command: uv run pytest -q -rs
exit: 0
at: 2026-11-26T10:24:47Z

........................................................................ [ 23%]
........................................................................ [ 46%]
........................................................................ [ 69%]
........................................................................ [ 92%]
.........................                                                [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/fastapi/testclient.py:1
  /home/dbueno/projects/recepcionista-ai/.venv/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

---

# Post-PR CI check — round 1, phase 2

PR: https://github.com/RexiAI/recepcionista-ai/pull/11 · head e2d521618de45fd92a083703558a67a983b09b91 · SPEC_PHASE2_RETRIES=0

## Evidence: post-PR CI check (round 1)

command: gh pr checks 11 --repo RexiAI/recepcionista-ai --watch --interval 20; gh pr checks 11 --repo RexiAI/recepcionista-ai --json name,state,bucket,workflow,link
exit: 0
at: 2026-11-26T10:27:42Z

| Check | Workflow | bucket |
|---|---|---|
| Lint & Format | CI | pass |
| Unit Tests | CI | pass |
| Typecheck | CI | pass |
| Security Scan | CI | pass |
| Contract Tests | CI | pass |
| Integration Tests | CI | pass |
| security / CodeQL SAST | Security scans | pass |
| security / Trivy Filesystem Scan | Security scans | pass |
| Build & Release | CI | skipping |
| Docker Build & Push | CI | skipping |

Cross-check: `gh api repos/RexiAI/recepcionista-ai/commits/e2d5216.../check-runs` → all 10 completed, 0 with conclusion "failure", 0 pending; run 45801349070 headSha e2d5216..., event pull_request, conclusion success.
Failing check IDs: none. Last log excerpt: n/a (no failure).
Skipped: Build & Release, Docker Build & Push — skipped by the workflow on pull_request (conclusion "skipped", not failure).

## Verdict (phase 2, round 1): PASS

## Quality gates

# Report — spec 003-tenant-yaml-config

Pipeline mode: full. Conformance tier: mvp (per `check-code-principles.sh` JSON `"tier": "mvp"`; no production tier declared).

## Verdict summary

- Verifier verdict (carried forward): PASS (attempt 2, phase 1) — `25-verification.md`.
- Mutation score: skipped — mvp tier (mutation testing is a `production`-tier gate, docs/CONFORMANCE_TIERS.md; mutmut is the Python tool, not run).
- Complexity summary (carried from Refactorer/Verifier): ruff C901 max-complexity 6, exit 0, no violations. Design-principles: 0 FAIL / 15 WARN (flagged, not blocking).
- Equivalent mutants: none (no mutation run).
- Survivor-killing tests written: none.

## Evidence: mutation score

command: (not run — mvp tier)
exit: 0
at: 2026-11-26T10:25:23Z

skipped — mvp tier

## Evidence: final test status

command: uv run pytest -q -rs
exit: 0
at: 2026-11-26T10:25:23Z
Test-run hash: 7ae4fd381c6b04557f13fe8d5c1c045ed4fb2238aa84e3a28eba6811098a5fe6

`scripts/test-run-reuse.sh --check` returned `RERUN hash-mismatch`, so the suite was re-run via `scripts/agent-test-summary.sh --run`.
SUMMARY: mode=run exit=0 signal=0 log_lines=11 log=/tmp/opencode/final.log
Pre-run hash == post-run hash (7ae4fd38…); 313 tests passed.

## Remediation record

- Phase 1 BLOCK: `traceability` (AC-008-02, AC-008-04 untraced + cross-spec ID collisions from specs/004..010) — resolved at phase-1 attempt 2 (carried from `25-verification.md`; fix: AC-008-01..04 tests individually named, specs/004..010 moved out of repo).
- Phase 2: none. Phase 3: none.

PR: https://github.com/RexiAI/recepcionista-ai/pull/11 (draft) — 11 commits (10 task + 1 docs), plus this record commit

## 40-deploy.md

# 40-deploy.md — Deploy verification (stage 5c)

PR: https://github.com/RexiAI/recepcionista-ai/pull/11
Classification: non-frontend (Python/FastAPI backend)
Deploy URL: n/a
Build status: skip
Health check status: skip
E2E verdict: skip
Phase-3 attempts: 0
Timestamp: 2026-11-26T10:28:12Z

## Evidence: frontend detection
command: ls vercel.json .vercel; test -f package.json
exit: 2
at: 2026-11-26T10:28:12Z
vercel.json: absent; .vercel: absent; package.json: absent (no Angular/React/Next.js/Ionic dependency, no Vercel project linked)

Verdict: SKIPPED — Non-frontend repo — deploy verification not applicable

## 45-decisions.md

Condition: Pipeline mode for /home/dbueno/projects/recepcionista-ai/specs/003-tenant-yaml-config
Options: lite, full
Chosen: full
Why: classifier: 27 named path(s) include '*.yml', outside docs/, specs/, *.md and scripts/
Reversibility: append a new entry with an explicit lite or full token
At: 2026-11-25T21:33:10Z

