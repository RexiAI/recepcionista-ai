# 005 — Tenant admin page: tasks

Source: `00-informal.md` incl. both §Decisions blocks (2026-11-25, 2026-11-26); builds on spec 003 (`TenantConfig`, loader, startup-only load, `*_env` secret rule, `plan` block).
Stack: Python / FastAPI, pydantic v2. The admin page **never** changes the running config: it validates and
writes the tenant YAML file; the change applies on next restart.

Decisions (approved by human 2026-11-25, see `00-informal.md` §Decisions):
- D1 Auth = per-tenant password (no email infra exists for magic links). Stored only as an Argon2id hash in an env var
  named by `admin.password_hash_env` in the tenant YAML (spec 003 `*_env` rule). Session = signed cookie.
- D2 "Staff shown" = which configured staff members are offered to customers (new `staff[].visible`, default `true`).
- D3 `slots.display_format` holds either `preset:<id>` or a custom template string.

## Task 1 — Schema extensions (admin block, staff visibility, display format)
Scenarios: `20-acceptance/AC-001-schema-extensions.md`
- `TenantConfig` gains OPTIONAL `admin: {password_hash_env}` (env var name, `^[A-Z][A-Z0-9_]*$`). When present, the 003 loader
  env-ref check covers it (unset/empty var ⇒ `TenantConfigError` naming file, `admin.password_hash_env`, var name). When absent, the
  tenant has no admin page (Task 3).
- `staff[]` gains `visible: bool`, default `true`. At least one staff member must be visible; else error on `staff`.
- `slots.max_options` integer 1..10 (10 = WhatsApp list row limit); 0 or 11 ⇒ error on `slots.max_options`.
- `slots.display_format` must be `preset:<id>` with `<id>` ∈ {`es`,`us`,`iso`,`mx_ar`}, or a custom template
  accepted by the Task 2 validator; otherwise error on `slots.display_format`. strftime values (e.g. `%d/%m %H:%M`,
  `%a %d %b %H:%M`) are no longer accepted (no `{time}` ⇒ `INVALID_TEMPLATE`).
- `example.yml` and `default.yml` updated so they still validate (Task 7).

## Task 2 — Slot display formatter (presets + custom template)
Scenarios: `20-acceptance/AC-002-slot-display-format.md`
- Pure function `format_slot(display_format, staff_name, start: aware datetime, locale) -> str`.
- Presets (slot 2026-11-10 10:30 local, staff Juan):
  `es` → `{staff} {time} {date}` = `Juan 10:30 10/11/2026` (24h, DD/MM/YYYY);
  `us` → `Juan 10:30 AM 11/10/2026` (12h `h:MM AM/PM`, MM/DD/YYYY);
  `iso` → `Juan 2026-11-10 10:30`; `mx_ar` → `Juan 10:30 hs 10/11/2026`.
- Custom template: allowed placeholders exactly `{staff} {time} {date} {weekday}`; any other `{...}` token, unbalanced brace,
  or empty/whitespace-only template ⇒ validation error `INVALID_TEMPLATE`; must contain `{time}`. Max length 100 chars.
  In a custom template `{time}` = `HH:MM` 24h, `{date}` = `DD/MM/YYYY`, `{weekday}` = full weekday name in `locale`
  (e.g. `es-ES` → `martes`).
- Time rendered in the tenant `timezone`.
- Row-title limit: WhatsApp list row title max 24 chars. `check_row_title(display_format, config)` renders, for every visible staff
  member, the sample slots 2026-11-09 … 2026-11-15 (7 weekdays) at 10:30 and 12:30 local; if any result exceeds 24 chars ⇒
  error `ROW_TITLE_TOO_LONG` naming the longest offending rendering. Enforced on save (Task 5), not at startup.
- `GET /v1/admin/{tenant_id}/preview?format=...` (authenticated) returns the rendering for the fixed sample slot 2026-11-10 10:30
  (tenant timezone) with the first visible staff member, as `text/plain` body exactly equal to the rendered string;
  invalid template ⇒ 422 `INVALID_TEMPLATE`; over limit ⇒ 422 `ROW_TITLE_TOO_LONG`.

## Task 3 — Admin authentication
Scenarios: `20-acceptance/AC-003-admin-auth.md`
- `GET /v1/admin/{tenant_id}/login` form; `POST` same path with `password`. Verify with Argon2id constant-time verify against the hash
  from the env var named by `admin.password_hash_env`.
- Success ⇒ 303 to `/v1/admin/{tenant_id}` and cookie signed with env `RECEPTIONIST_ADMIN_SESSION_SECRET`, flags `HttpOnly; Secure; SameSite=Strict`,
  bound to `tenant_id`, expires after 8 h.
- Wrong password, unknown `tenant_id`, and a tenant without an `admin` block all ⇒ 401 with the same generic body (no tenant enumeration).
- Unknown `tenant_id` on login renders in `en` (keeps 401 bodies identical to an `en` tenant's; no enumeration).
- Missing `RECEPTIONIST_ADMIN_SESSION_SECRET` ⇒ startup error (fail closed).
- Every `/v1/admin/{tenant_id}/*` route except login requires a valid session for that same `tenant_id`; missing/invalid/expired ⇒ 303 to login;
  session of tenant A on tenant B's path ⇒ 403.
- 5 failed logins for a tenant within 15 minutes ⇒ further attempts 429 until the window passes.
- `POST /v1/admin/{tenant_id}/logout` clears the cookie.

## Task 4 — Admin settings page (read + form)
Scenarios: `20-acceptance/AC-004-admin-page.md`
- `GET /v1/admin/{tenant_id}` renders current file values: `max_options`, `display_format` (preset select + custom field), staff list with visible
  checkboxes, `contact_mode`.
- `contact_mode` select is disabled (read-only) with `ai_voice` absent when `plan.voice_minutes_per_month == 0` or the tenant has no `voice` section.
- No form field exposes or edits: any `*_env` value or name, `admin`, `plan`, phone numbers / ids, providers, `tenant_id`.
- Form fields have `<label>`s; every dynamic value HTML-escaped via `html.escape` (007 pattern `app/api/inbox_pages.py`).
- All routes are under `/v1` (`/v1/admin/{tenant_id}…`), like 007's `/v1/inbox`.
- Mobile-first: viewport meta `width=device-width, initial-scale=1`; every interactive element (input, select, checkbox label,
  button, link) has CSS `min-height: 44px` and `min-width: 44px` (one shared `STYLE` constant, 007 pattern `app/api/inbox_pages.py`; no inline `style`).
- Bilingual: all labels, notices and error messages (login page, settings page, save errors) come from one message catalog (new `app/domain/admin_catalog.py`, mirroring 007's `app/domain/inbox_catalog.py`)
  with `es` and `en` entries for every key; language = `es` when tenant `locale` starts with `es`, else `en`.
  A test asserts both catalogs have identical key sets.

## Task 5 — Save: validate and write tenant YAML
Scenarios: `20-acceptance/AC-005-admin-save.md`
- `POST /v1/admin/{tenant_id}` (session + CSRF token bound to session, HMAC pattern of 007 `app/services/inbox.py` `csrf_token`/`valid_csrf`, + `Origin` exact-match check; failures ⇒ 403 before handling)
  accepts only `max_options`, `display_format`, `visible_staff[]` (by `provider_id`), `contact_mode`. Any other field ⇒ 400 `UNKNOWN_FIELD`.
- Merge onto the current file content, validate the whole result with `TenantConfig` (+ 003 coherence/plan rules). Invalid ⇒ 422 with field errors,
  file unchanged.
- `contact_mode: ai_voice` submitted when not allowed by plan/voice ⇒ 422 on `contact_mode`, file unchanged.
- Rendered slot text over 24 chars (Task 2 `check_row_title`, using the submitted format and staff visibility) ⇒ 422
  `ROW_TITLE_TOO_LONG`, file unchanged.
- Valid ⇒ file written with `ruamel.yaml` round-trip (comments and key order preserved) atomically (temp file in same dir + `os.replace`); keys not edited and all comments preserved.
- Running in-memory config is NOT changed; response shows the restart notice (`es`: "Reinicio necesario para aplicar los cambios", `en`: "Restart required for changes to take effect").
- After a save, the page shows the file values plus the restart notice while file ≠ loaded config.

## Task 6 — Spec 006/007 slot rendering via `format_slot`
Scenarios: `20-acceptance/AC-006-slot-rendering.md`
- `app/services/slot_offer.py` row title = `format_slot(config.slots.display_format, staff.name, slot.start, config.locale)`
  (replaces `strftime`); defensive `[:ROW_TITLE_LIMIT]` truncation stays. Row `description` stays `staff.name` (unchanged).
- `app/services/whatsapp_booking.py` `_when` renders via `format_slot` with the chosen staff member's name (replaces `strftime`).
- `slot_offer` keeps `min(max_options, MAX_LIST_ROWS)` (redundant with the schema bound; harmless).
- `grep -n strftime app/services/slot_offer.py app/services/whatsapp_booking.py` returns no match.
- Only visible staff (`staff[].visible: true`) are queried for free slots in `slot_offer`.

## Task 7 — Authorized changes to merged tests, fixtures and committed YAML
Scenarios: `20-acceptance/AC-007-authorized-changes.md`
Authorized by human decision 2026-11-26 (docs/TESTING.md §Tests That Encode a Defect). Test names/scenario IDs kept;
every changed assertion listed in the PR body. No other merged test may be modified.
- `config/tenants/default.yml` — `display_format: "%a %d %b %H:%M"` ⇒ `preset:es`.
- `config/tenants/example.yml` — `display_format` ⇒ `preset:es` (comment lists presets/placeholders); `max_options` comment
  `# integer 1..10`; optional `admin.password_hash_env` documented in a comment.
- `tests/support/whatsapp.py` — `DISPLAY_FORMAT = "%d/%m %H:%M"` ⇒ `"preset:es"`.
- `tests/support/builders.py` — tenant payload `display_format: "%H:%M"` ⇒ `"preset:es"`.
- `tests/acceptance/test_s006_ac_006_slot_offer.py::test_ac_006_01_list_of_earliest_slots` — titles
  `["02/12 09:00", "02/12 10:00", "03/12 09:00"]` ⇒ `preset:es` renderings with staff (`"Luis 09:00 02/12/<yyyy>"`, …);
  description assertion `["Luis", "Ana", "Luis"]` unchanged.
- `tests/acceptance/test_s006_ac_006_slot_offer.py::test_ac_006_02_capped_at_ten_rows` — rewritten: payload with
  `max_options: 15` is rejected by `TenantConfig` naming `slots.max_options`; inline `display_format` ⇒ `preset:es`.
- `tests/acceptance/test_s006_ac_006_slot_offer.py::test_ac_006_03_fewer_slots_than_max` — inline `display_format` ⇒ `preset:es`
  only (row-count assertions unchanged).
- `tests/acceptance/test_s006_ac_007_confirm_and_book.py::test_ac_007_01_confirmation_prompt` — expected part `"02/12 10:00"` ⇒
  `preset:es` rendering with staff Ana; other parts unchanged.
- `tests/property/test_whatsapp_properties.py::test_slot_offer_is_bounded_and_ascending` — `max_options` strategy `st.integers(1, 12)` ⇒
  `st.integers(1, 10)`; title assertion `t.strftime(DISPLAY_FORMAT)` ⇒ `format_slot(DISPLAY_FORMAT, <staff name>, t, <locale>)`.
- `tests/property/test_tenant_properties.py::test_schema_round_trips_through_dump_and_yaml` — `max_options` max 20 ⇒ 10;
  `display_format: "%H:%M"` ⇒ `"preset:es"`.

## Open questions
None. Resolved 2026-11-26: Option A display_format, max_options 1–10, optional admin, `/v1` routes, 007 patterns.
Earlier: Resolved 2026-11-25 (human "todo ok"): D1/D2/D3 approved; 24-char row-title rule enforced on save;
`ruamel.yaml` round-trip; lockout 5/15 min and 8 h session; mobile ≥44px + ES/EN UI.
New pinned runtime deps approved by D1/round-trip decision: `argon2-cffi`, `itsdangerous`, `ruamel.yaml`.
Note: 24-char limit is per Meta WhatsApp Cloud API list-row title; Coder keeps it a single named constant.
