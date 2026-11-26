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
