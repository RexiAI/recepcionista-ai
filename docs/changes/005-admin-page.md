# 005-admin-page

> Spec pipeline archive. Original source: `specs/005-admin-page/` (deleted by this script).
> Archived: 2026-11-26

## Original ask

# 005 — Tenant admin page

## Why
The tenant (business owner) must configure how slots are presented without editing YAML by hand.

## What
- Authenticated admin web page per tenant.
- Configure: number of slot options shown (`max_options`, WhatsApp list limit is 10 rows),
  slot display format, staff shown, contact_mode (read-only if plan doesn't allow `ai_voice`).
- Slot display format: pick from a preset list per country, plus custom template.
  Presets e.g. ES `Juan 10:30 10/11/2026`, US `Juan 10:30 AM 11/10/2026`,
  ISO `Juan 2026-11-10 10:30`, MX/AR `Juan 10:30 hs 10/11/2026`. Placeholders: `{staff} {time} {date} {weekday}`.
- Persistence: writes the tenant YAML (validated) — changes apply on next restart (startup-only load, per 003).
  Show "restart required" notice.
- No secrets editable from UI.

## Open
Auth mechanism for admin (magic link vs password) — choose simplest secure option.

## Decisions (human, 2026-11-25 "todo ok")
- D1 password per tenant (Argon2id hash via env ref) + signed session cookie; D2 `staff[].visible`; D3 `preset:<id>` or custom template — approved.
- Rendered slot text longer than WhatsApp list row title limit (24 chars, verify) ⇒ format cannot be saved, with error.
- Use `ruamel.yaml` round-trip to keep YAML comments.
- Lockout 5 failures/15 min, session 8 h — approved.
- UI mobile-first: touch targets ≥44px; all labels and errors in Spanish and English (tenant locale).

## Decisions (human, 2026-11-26, after specs 003/004/006/007 merged)
- Option A: `slots.display_format` uses 005 semantics only (`preset:<id>` or `{staff} {time} {date} {weekday}` template);
  strftime values are no longer accepted. Spec 006's slot offer and booking confirmation render via `format_slot`
  (staff name in the row title, ≤24 chars). Human authorizes rewriting the merged spec-006/003 tests, property tests,
  fixtures and committed YAML (default.yml, example.yml) that use strftime formats or assert the old titles/descriptions;
  scenario IDs kept; every changed assertion listed in the PR body (docs/TESTING.md §Tests That Encode a Defect).
- `slots.max_options` bounded 1–10 in the YAML schema. The merged s006 test `test_ac_006_02_capped_at_ten_rows`
  (max_options 15) is rewritten to assert 15 is rejected by the schema (ID kept); property tests draw within 1–10.
- `admin` block is OPTIONAL: a tenant without it has no admin page (login for it ⇒ same 401 as unknown tenant).
  When present, `admin.password_hash_env` participates in the loader's env-ref check.
- All new routes under `/v1`. Reuse 007 inbox CSRF/escaping/ES-EN catalog patterns.

## Tasks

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

## Acceptance scenarios

## AC-001-01 — Valid admin block and display format accepted
## AC-001-02 — admin block optional
## AC-001-03 — Staff visible defaults to true
## AC-001-04 — All staff hidden rejected
## AC-001-05 — max_options boundaries
## AC-001-06 — Unknown preset rejected
## AC-001-07 — Committed files still valid
## AC-001-08 — admin env ref checked by loader
## AC-001-09 — strftime display_format rejected
## AC-002-01 — ES preset
## AC-002-02 — US preset
## AC-002-03 — US preset afternoon
## AC-002-04 — ISO preset
## AC-002-05 — MX/AR preset
## AC-002-06 — Custom template with weekday
## AC-002-07 — Unknown placeholder rejected
## AC-002-08 — Template without {time} rejected
## AC-002-09 — Empty or unbalanced template rejected
## AC-002-10 — Length boundary
## AC-002-11 — Rendered in tenant timezone
## AC-002-12 — Preview endpoint
## AC-002-13 — Row title within limit
## AC-002-14 — Row title over limit
## AC-002-15 — Hidden staff ignored by limit check
## AC-002-16 — Preview over limit
## AC-003-01 — Correct password logs in
## AC-003-02 — Wrong password and unknown tenant indistinguishable
## AC-003-03 — No session redirects to login
## AC-003-04 — Cross-tenant session forbidden
## AC-003-05 — Session secret missing fails closed
## AC-003-06 — Login lockout
## AC-003-07 — Logout
## AC-003-08 — Login page bilingual
## AC-003-09 — Tenant without admin block has no admin page
## AC-004-01 — Current values rendered
## AC-004-02 — contact_mode read-only without voice minutes
## AC-004-03 — contact_mode editable with voice plan
## AC-004-04 — No secrets or routing keys exposed
## AC-004-05 — Staff names escaped
## AC-004-06 — Touch targets ≥44px
## AC-004-07 — Spanish UI
## AC-004-08 — English fallback
## AC-004-09 — Catalog parity
## AC-005-01 — Valid save writes file, not running config
## AC-005-02 — Unedited keys and comments preserved
## AC-005-03 — Invalid value leaves file untouched
## AC-005-04 — Invalid custom template rejected
## AC-005-05 — ai_voice not allowed by plan
## AC-005-06 — Non-editable field refused
## AC-005-07 — Hiding all staff refused
## AC-005-08 — CSRF and Origin enforced
## AC-005-09 — Atomic write
## AC-005-10 — Restart notice persists until restart
## AC-005-11 — Row title over limit refused
## AC-005-12 — Making long-named staff visible refused
## AC-005-13 — Errors in tenant language
## AC-006-01 — Slot list row titles use format_slot
## AC-006-02 — Custom template used in rows
## AC-006-03 — Booking confirmation uses format_slot
## AC-006-04 — Hidden staff not offered
## AC-007-01 — Committed tenant files use 005 semantics
## AC-007-02 — max_options 15 rejected (rewrite of s006 test_ac_006_02_capped_at_ten_rows, ID kept)
## AC-007-03 — No strftime display formats remain in tests or config
## AC-007-04 — Property strategies within bounds

## Verification

# 25-verification — spec 005-admin-page

Verifier attempt 1, phase 1 (full run). Branch spec/005-admin-page, worktree /tmp/opencode/ra-005, mode full.
SPEC_LOOP_COUNT=0 SPEC_PHASE1_RETRIES=0 SPEC_PHASE2_RETRIES=0.

## Verdict: PASS

Failing gate IDs: none.

- traceability: `check-scenario-traceability.sh --json` (default args) exit 0, 64 scenarios traced, 0 fails; manual
  s005-ownership check: 64/64 covered by a `test_s005_ac_NNN_NN` test.
- test-suite 671 passed / 0 skipped / 0 failed; complexity (ruff C90, max 6) clean; design-principles 0 FAIL / 67 WARN
  (exit 0, WARNs flagged); bandit clean; Task 7 merged-file diff exact; valid_csrf change accounted (Task 5).

Correction note: a first traceability invocation passed `specs/005-admin-page` as SPECS_DIR (a usage error by this
Verifier — the script expects the parent `specs` dir), which made check 1 see no headings and check 2 report AC-003-09
as dangling against archive 003 (exit 1). That run and the `fail` telemetry record it produced
(runId c4b64ebe-cdb8-4805-b855-df25e889933a) are superseded by the correct default invocation below; a corrective
`pass` record was appended (ledger is append-only).

Flagged (not stops): spec 005 scenario IDs use task numbers (AC-001..AC-007) rather than the spec number, so they share
namespace with specs 001–007; check 2 resolves `test_s005_ac_003_09` against the in-flight 005 heading. After 005 is
archived, references like AC-003-09 / AC-006-0x / AC-007-0x may resolve ambiguously against other archives —
recommend a follow-up spec (ID namespacing or renumber to AC-005-NN).

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --json
exit: 0
at: 2026-11-26T22:56:01Z

{"checks": [1, 2], "passes": [64 entries: AC-001-01..09, AC-002-01..16, AC-003-01..09, AC-004-01..09, AC-005-01..13, AC-006-01..04, AC-007-01..04 — traced to a test], "fails": []}

Superseded mis-invocation (kept for audit):

command: .standards/scripts/check-scenario-traceability.sh --json specs/005-admin-page
exit: 1
at: 2026-11-26T22:51:12Z

{"checks": [1, 2], "passes": [], "fails": ["AC-003-09 — referenced in a test but no matching scenario heading exists in  docs/changes/003-*.md for archived spec 003. Stale ID after a rename, or a typo."]}

Mandatory manual check (1) — s005 ownership (guards against 006's test_ac_006_*/test_ac_007_* counting for 005's
AC-006-01..04 / AC-007-01..04):

command: for id in $(grep -h '^## AC-' specs/005-admin-page/20-acceptance/*.md | awk '{print $2}'); do grep -rhoE "def test_s005_<id_underscored>(_|\b)" tests --include=*.py; done
exit: 0
at: 2026-11-26T22:51:30Z

scenarios: 64 — covered by a test_s005_ac_NNN_NN test: 64 — missing: 0
Result: no 005 scenario is covered only by a non-s005 test.

## Evidence: full test suite

command: uv run pytest -q -rs
exit: 0
at: 2026-11-26T22:51:34Z
Test-run hash: 66df1133b42a0cbdea89b0bec61bdb046d1a50355552f6db750dd6f25a23cf19

SUMMARY: mode=run exit=0 signal=0 log_lines=16 log=/tmp/opencode/pipeline/005-admin-page-verifier-suite.log
Progress lines: 671 '.' results, 0 of s/F/E/x (addopts "-q" + "-q" suppresses the totals line). Pre-run hash equals post-run hash.
full log: §Raw log: full test suite

## Evidence: complexity gate

command: uv run ruff check --select C90 app tests
exit: 0
at: 2026-11-26T22:51:35Z

All checks passed!

command: uv run ruff check .
exit: 0
at: 2026-11-26T22:51:35Z

All checks passed!

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh --json
exit: 0
at: 2026-11-26T22:51:37Z

tier: mvp; gates: complexity, dry, yagni, solid, component-per-file, property-tests, comments, naming, null-discipline; fails: 0; warns: 67
WARN: Cyclomatic complexity >6 (python): ./app/services/whatsapp_booking.py:50:59:_price_line:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/core/tenant_config.py:255:263:_routing_problems:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:25:37:_reply:CC=12 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:37:44:_profile_name:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Cyclomatic complexity >6 (python): ./app/adapters/messaging/meta_inbound.py:69:82:inbound_events:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN: Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:50): to: str, /template_name: str, /params: Mapping[str, str], /self,
WARN: Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:51): template_name: str, /params: Mapping[str, str], /buttons: Sequence[Button] = (), /to: str,
WARN: Possible duplication (3x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:49): self, /to: str, /template_name: str, /def send_template(
WARN: Possible duplication (3x identical 4-line block, first at ./app/adapters/calendar/calcom.py:59): if isinstance(sent, Err): /return sent /try: /)
WARN: Possible duplication (2x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:12): validate_rows, /) /from app.domain.ports import MessagingResult /validate_buttons,
WARN: Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:119): tenant = _tenant(container, token) /conv = _handed_off(store, tenant, digits) /form = await _form(request) /) -> Response:
WARN: Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:116): store: ConversationStoreDep, /lang: LangQuery = None, /) -> Response: /container: ContainerDep,
WARN: Possible duplication (2x identical 4-line block, first at ./app/api/routers/inbox.py:114): request: Request, /container: ContainerDep, /store: ConversationStoreDep, /digits: str,
WARN: Possible duplication (2x identical 4-line block, first at ./app/api/routers/meta_webhooks.py:54): raise ApiError(400, "INVALID_PAYLOAD", "body is not valid JSON") from None /if not isinstance(payload, dict): /raise ApiError(400, "INVALID_PAYLOAD", "body must be a JSON object") /except ValueError:
WARN: Possible duplication (2x identical 4-line block, first at ./app/adapters/messaging/in_memory.py:52): params: Mapping[str, str], /buttons: Sequence[Button] = (), /) -> MessagingResult: /template_name: str,
WARN: SRP: possible god file (python) — ./app/core/tenant_config.py: 291 lines, 17 methods (split by responsibility)
WARN: SRP: possible god file (python) — ./app/core/tenant_factories.py: 139 lines, 17 methods (split by responsibility)
WARN: LSP: 3 isinstance checks in one file (python) — ./app/services/booking_service.py (suggests broken substitutability or type dispatch)
WARN: LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/staff_calendar.py (suggests broken substitutability or type dispatch)
WARN: LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/http_client.py (suggests broken substitutability or type dispatch)
WARN: LSP: 3 isinstance checks in one file (python) — ./app/adapters/calendar/calendly.py (suggests broken substitutability or type dispatch)
WARN: Comments: comment restates the following line (./session-start-check.sh:25)
WARN: Comments: comment restates the following line (./session-start-check.sh:43)
WARN: Comments: comment restates the following line (./session-end-check.sh:14)
WARN: Comments: comment restates the following line (./session-end-check.sh:38)
WARN: Naming: more than three parameters (_send) (./app/adapters/calendar/calcom.py:33)
WARN: Naming: more than three parameters (_attempt) (./app/adapters/calendar/http_client.py:83)
WARN: Naming: more than three parameters (__init__) (./app/adapters/calendar/staff_calendar.py:48)
WARN: Naming: more than three parameters (_fetch_slots) (./app/adapters/calendar/staff_calendar.py:66)
WARN: Naming: more than three parameters (request) (./app/adapters/calendar/staff_calendar.py:108)
WARN: Naming: more than three parameters (send_buttons) (./app/adapters/messaging/in_memory.py:41)
WARN: Naming: more than three parameters (send_list) (./app/adapters/messaging/in_memory.py:46)
WARN: Naming: more than three parameters (send_buttons) (./app/adapters/messaging/meta_cloud.py:68)
WARN: Naming: more than three parameters (send_list) (./app/adapters/messaging/meta_cloud.py:75)
WARN: Naming: more than three parameters (_post) (./app/adapters/messaging/meta_cloud.py:108)
WARN: Naming: more than three parameters (__init__) (./app/api/errors.py:12)
WARN: Naming: more than three parameters (_forms) (./app/api/inbox_pages.py:72)
WARN: Naming: more than three parameters () (./app/api/routers/admin/preview.py:24)
WARN: Naming: more than three parameters (datetime) (./app/api/routers/admin/preview.py:46)
WARN: Naming: more than three parameters (render_settings) (./app/api/routers/admin/settings_routes.py:60)
WARN: Naming: more than three parameters (_conversation_page) (./app/api/routers/inbox.py:132)
WARN: Naming: more than three parameters (InboundConversationService) (./app/api/routers/meta_webhooks.py:74)
WARN: Naming: more than three parameters (Factories) (./app/core/tenant_factories.py:131)
WARN: Naming: more than three parameters () (./app/core/tenant_loader.py:19)
WARN: Naming: more than three parameters (send_buttons) (./app/domain/ports.py:58)
WARN: Naming: more than three parameters (send_list) (./app/domain/ports.py:60)
WARN: Naming: more than three parameters (record_activity) (./app/repositories/conversation_store.py:63)
WARN: Naming: more than three parameters (LoggedMessage) (./app/repositories/conversation_store.py:113)
WARN: Naming: more than three parameters (record_onboarding) (./app/repositories/conversation_store.py:126)
WARN: Naming: more than three parameters (record_followup) (./app/repositories/whatsapp_store.py:38)
WARN: Naming: more than three parameters (create_token) (./app/repositories/whatsapp_store.py:71)
WARN: Naming: more than three parameters (get_choice) (./app/repositories/whatsapp_store.py:84)
WARN: Naming: more than three parameters (_set_booked) (./app/repositories/whatsapp_store.py:98)
WARN: Naming: more than three parameters () (./app/services/admin_auth.py:68)
WARN: Naming: more than three parameters (__init__) (./app/services/end_of_call.py:29)
WARN: Naming: more than three parameters (_quota_exhausted) (./app/services/followup.py:55)
WARN: Naming: more than three parameters (notify_owner_text) (./app/services/followup.py:62)
WARN: Naming: more than three parameters (record_followup) (./app/services/followup.py:77)
WARN: Naming: more than three parameters (reply) (./app/services/inbox.py:62)
WARN: Naming: more than three parameters (notify_owner_text) (./app/services/outbound.py:23)
WARN: Naming: more than three parameters (_row) (./app/services/slot_offer.py:59)
WARN: Naming: more than three parameters (create_token) (./app/services/slot_offer.py:61)
WARN: Naming: more than three parameters (select) (./app/services/whatsapp_booking.py:79)
WARN: Naming: more than three parameters (decline) (./app/services/whatsapp_booking.py:90)
WARN: Naming: more than three parameters (notify_owner_text) (./app/services/whatsapp_booking.py:122)
WARN: Naming: more than three parameters (_route) (./app/services/whatsapp_conversation.py:101)
WARN: Naming: more than three parameters (notify_owner_text) (./app/services/whatsapp_conversation.py:135)

WARNs recorded and flagged to the Architect (not a stop).

## Evidence: bandit

command: uv run bandit -q -r app/
exit: 0
at: 2026-11-26T22:51:36Z

(no output — no issues)

## Evidence: scenario-to-behavior spot check

command: manual read of 20-acceptance Given/When/Then vs test assertions (AC-003-07, AC-005-04)
exit: 0
at: 2026-11-26T22:55:56Z

- AC-003-07 Logout (Given valid session / When POST logout / Then cookie cleared and GET redirects to login) →
  test_s005_ac_003_07_logout asserts logout 303 and subsequent GET /v1/admin/acme is 303 to LOGIN. Matches; cookie
  clearing is asserted indirectly via the same client jar (no direct Set-Cookie expiry assertion — minor).
- AC-005-04 Invalid custom template (POST display_format="{staff} {hour}" ⇒ 422 INVALID_TEMPLATE, file unchanged) →
  test_s005_ac_005_04 asserts 422, data-code="INVALID_TEMPLATE", and file bytes before == after. Matches.

## Evidence: Task 7 merged-file diff (mandatory check 2)

command: git diff --stat origin/main -- tests config
exit: 0
at: 2026-11-26T22:55:56Z

 config/tenants/default.yml                         |  2 +-
 config/tenants/example.yml                         | 11 +++++--
 tests/acceptance/test_s006_ac_006_slot_offer.py    | 35 +++++++++++++---------
 .../test_s006_ac_007_confirm_and_book.py           |  2 +-
 tests/property/test_tenant_properties.py           |  4 +--
 tests/property/test_whatsapp_properties.py         | 18 +++++++++--
 tests/support/builders.py                          |  2 +-
 tests/support/whatsapp.py                          |  2 +-
 8 files changed, 51 insertions(+), 25 deletions(-)

Result: modified merged files == Task 7 list exactly (8 files). All other tests/ entries are new untracked s005 files
(tests/acceptance/test_s005_*, tests/property/test_s005_admin_properties.py, tests/support/admin.py, tests/unit/admin/*).
test_whatsapp_properties.py adds a helper `_start` alongside the authorized format_slot title change — within the
authorized test function's change.

## Finding: no unaccounted behavior

- valid_csrf (app/services/admin_auth.py:77-79) now encodes both sides and compares bytes with hmac.compare_digest,
  so a non-ASCII token returns False (route raises 403 INVALID_CSRF, settings_routes.py:91-94) instead of TypeError.
  Traces to Task 5 ("CSRF … failures ⇒ 403 before handling"; AC-005-08). Verified directly: valid_csrf(session,'é'*64)
  → False, valid_csrf(session,'ñ') → False. Covered by property tests
  test_s005_csrf_rejects_any_value_other_than_the_issued_token (st.text) and
  test_s005_csrf_rejects_a_single_character_change (Ll/Nd chars, includes non-ASCII) — coverage is Hypothesis-generated,
  not a pinned example. Accounted; flagged: recommend a deterministic non-ASCII example (@example) — not a stop.
- app/main.py _admin_auth: missing RECEPTIONIST_ADMIN_SESSION_SECRET raises at startup only when some tenant has an
  admin block; otherwise a random throwaway secret is used. Task 3 says "Missing secret ⇒ startup error"; admin block is
  optional per Task 1/open questions, so this is a scoped reading of Task 3 — flagged to the Architect for confirmation.
- No other logic found tracing to no task (diff: config.py, tenant_config.py, tenant_loader.py, main.py, slot_offer.py,
  whatsapp_booking.py, pyproject deps argon2-cffi/itsdangerous/ruamel.yaml approved).

## Raw log: full test suite

command: uv run pytest -q -rs
exit: 0
at: 2026-11-26T22:51:34Z

........................................................................ [ 10%]
........................................................................ [ 21%]
........................................................................ [ 32%]
........................................................................ [ 42%]
........................................................................ [ 53%]
........................................................................ [ 64%]
........................................................................ [ 75%]
........................................................................ [ 85%]
........................................................................ [ 96%]
.......................                                                  [100%]
=============================== warnings summary ===============================
.venv/lib/python3.12/site-packages/fastapi/testclient.py:1
  /tmp/opencode/ra-005/.venv/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

## Post-PR CI check

Round 1 of max 3, phase 2. PR https://github.com/RexiAI/recepcionista-ai/pull/17, head 012c33cf844f9a1b9c33e194dfa0b7a3bd640aac.
SPEC_LOOP_COUNT=1 SPEC_PHASE1_RETRIES=0 SPEC_PHASE2_RETRIES=0.

command: gh pr checks 17 --repo RexiAI/recepcionista-ai --watch --interval 30 ; gh pr checks 17 --repo RexiAI/recepcionista-ai --json name,state,bucket,workflow,link
exit: 0
at: 2026-11-26T22:59:09Z

| Check | Workflow | bucket | Result |
|---|---|---|---|
| Lint & Format | CI | pass | PASS |
| Typecheck | CI | pass | PASS |
| Unit Tests | CI | pass | PASS |
| Integration Tests | CI | pass | PASS |
| Contract Tests | CI | pass | PASS |
| Security Scan | CI | pass | PASS |
| security / CodeQL SAST | Security scans | pass | PASS |
| security / Trivy Filesystem Scan | Security scans | pass | PASS |
| Build & Release | CI | skipping | SKIPPED — `if: github.event_name == 'push' && ref == default branch` (ci-python.yml:176); not run on PRs, so not counted as green |
| Docker Build & Push | CI | skipping | SKIPPED — same push-to-main condition (ci-python.yml:202); not counted as green |

command: gh run list --repo RexiAI/recepcionista-ai --commit 012c33cf844f9a1b9c33e194dfa0b7a3bd640aac --json databaseId,workflowName,status,conclusion,event
exit: 0
at: 2026-11-26T22:59:30Z

[{"conclusion":"success","databaseId":45907987478,"event":"pull_request","status":"completed","workflowName":"Security scans"},{"conclusion":"success","databaseId":45907987031,"event":"pull_request","status":"completed","workflowName":"CI"}]

command: gh api repos/RexiAI/recepcionista-ai/commits/012c33cf844f9a1b9c33e194dfa0b7a3bd640aac/check-runs -q '[.check_runs[]|select(.conclusion=="failure")|.name]'
exit: 0
at: 2026-11-26T22:59:30Z

[]

Pending: 0. Failing check IDs: none. Last log excerpt: n/a (no failure).
Round 1 verdict: PASS (8 pass, 2 skipped by push-only condition, 0 fail, 0 pending).

## Quality gates

# 30-report — spec 005-admin-page

Stage 5a (Mutation Runner). Branch spec/005-admin-page, mode full, tier mvp.

| Row | Value |
|---|---|
| Verifier verdict | PASS (attempt 1, phase 1; `25-verification.md`) |
| Mutation score | skipped — mvp tier (mutation testing is a production-tier gate) |
| Complexity summary | ruff C90 (max 6) clean; design-principles 0 FAIL / 67 WARN (carried from `25-verification.md`, WARNs flagged for Architect) |
| Equivalent mutants | none (no mutation run) |
| Final test status | 671 passed, 0 failed (reused Verifier run, see below) |
| Remediation record | none — no BLOCK occurred; Verifier PASS at attempt 1 (SPEC_LOOP_COUNT=0, SPEC_PHASE1_RETRIES=0, SPEC_PHASE2_RETRIES=0) |

## Evidence: mutation score

command: (not run) mvp tier skip
exit: 0
at: 2026-11-26T23:00:00Z

## Evidence: final test status

command: uv run pytest -q -rs
exit: 0
at: 2026-11-26T22:51:34Z
Test-run hash: 66df1133b42a0cbdea89b0bec61bdb046d1a50355552f6db750dd6f25a23cf19
reused-from: 25-verification.md §Evidence: full test suite (test-run hash 66df1133b42a0cbdea89b0bec61bdb046d1a50355552f6db750dd6f25a23cf19)

(`scripts/test-run-reuse.sh --check` returned REUSE with the same hash; no mutation-kill tests added.)

## Decisions / notes

- Admin session secret is required only when a tenant has an admin block (human-approved reading of Task 3).

## Follow-ups (not fixed here)

- Add a fixed non-ASCII `@example` to the CSRF property test.
- Add a direct cookie-cleared assertion for AC-003-07.
- Scenario-ID numbering per spec: IDs use task numbers (AC-001..AC-007) rather than the spec number, causing namespace collisions with other specs (see standards PR #130).

PR: https://github.com/RexiAI/recepcionista-ai/pull/17 (7 task commits + 1 record commit)

## 40-deploy.md

# Deploy verification — 005-admin-page

Repo classification: non-frontend (Python/FastAPI backend; server-rendered admin page; no vercel.json, no package.json with Angular/React/Next.js/Ionic, no Vercel Git integration)
Deploy URL: n/a
Build status: n/a
Health check status: n/a
E2E status: n/a
Timestamp: 2026-11-26T22:59:40Z
Phase-3 attempts: 0 of 3
PR: https://github.com/RexiAI/recepcionista-ai/pull/17 (phase-2 CI PASS)

Verdict: SKIPPED — Non-frontend repo — deploy verification not applicable

## 45-decisions.md

Condition: Pipeline mode for /tmp/opencode/ra-005/specs/005-admin-page
Options: lite, full
Chosen: full
Why: classifier: 11 named path(s) include 'DD/MM/YYYY', outside docs/, specs/, *.md and scripts/
Reversibility: append a new entry with an explicit lite or full token
At: 2026-11-26T21:05:06Z

