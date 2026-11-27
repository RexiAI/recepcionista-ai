# 012 — Remaining vendor-named configuration → role-based names

## Why
Human principle (2026-11-27): `.env` and tenant YAML must be configurable and never hardcoded to a provider.
Spec 011 renamed the voice/telephony names; spec 009's specifier found remaining vendor-named configuration:
- `RECEPTIONIST_META_APP_SECRET`, `RECEPTIONIST_META_VERIFY_TOKEN` (app/core/config.py) and error code `META_NOT_CONFIGURED`.
- Example env-var names in `config/tenants/example.yml` comments/values (e.g. `CALCOM_API_KEY_EXAMPLE`, any `*_EXAMPLE` with a vendor word).

## What
- Rename to role-based names, e.g. `RECEPTIONIST_MESSAGING_APP_SECRET`, `RECEPTIONIST_MESSAGING_VERIFY_TOKEN`,
  `MESSAGING_NOT_CONFIGURED`; calendar/messaging example env names like `RECEPTIONIST_CALENDAR_API_KEY`,
  `RECEPTIONIST_MESSAGING_ACCESS_TOKEN`. Old names are not read (breaking, like spec 011).
- Provider identifiers stay where they ARE the choice (YAML `provider: calcom`, registry keys) and webhook route paths that
  receive a specific vendor's format may keep the vendor path segment.
- A repo-wide test scans app/core/config.py, config/, .env.example, deploy config and docs/operations for env-var
  names containing vendor words and fails (allowlist only provider identifiers and vendor-format route paths).
- Update docs/operations "Variables de entorno" + "Cambios incompatibles", docs/adr/0003, README.
- Merged tests asserting old names: authorized change of the name string only (IDs kept), listed in PR body.
