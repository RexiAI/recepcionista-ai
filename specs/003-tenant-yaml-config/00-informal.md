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
