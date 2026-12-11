# 018-admin-created-users

> Spec pipeline archive. Original source: `specs/018-admin-created-users/` (deleted by this script).
> Archived: 2026-12-11

## Original ask

# 018 — Admin-created users with a configurable WhatsApp menu

## Why

The tenant admin page (`/v1/admin/<tenant_id>`) can change a few settings but cannot
create anyone. The business owner needs to create **users** (staff/owner records) from
the admin page. A user adds their phone; the automated WhatsApp message with options
must then work for that phone. The message body and its options must be configurable on
that user's own web page. Calendly must be wired so the booking flow can be exercised
end to end, and a recorded demo must show the whole thing working.

## What (scope)

- A `users` record per tenant: name, phone, message body, options, Calendly event type.
- Admin page: list users and create one (name + phone).
- User page: add/confirm the phone, edit the message body and its options, connect
  Calendly, and trigger a test send.
- Runtime: the automated WhatsApp message with options is built from the user's record,
  not from the hardcoded `message_catalog`, for that user's phone.
- Calendly: read-only sync of the user's event type + scheduling URL; booking continues
  through the existing `CalendlyCalendarGateway`.
- E2E test (pytest `e2e` marker, skipped without credentials) covering create user →
  message with options → option chosen → booking lands in Calendly.
- A recorded demo (Playwright WebM) showing the flow working.

## Decisions

- **D1 (human, 2026-12-10)** — A "user" is a staff/owner record **inside one tenant**,
  not a separate tenant. It extends the existing `staff[]` concept; it does not create a
  second top-level business.
- **D2 (human, 2026-12-10)** — The demo and CI channel is the **in-memory messaging
  adapter** plus Playwright for the video. The `meta_cloud` adapter stays unchanged and
  is not required to demo the flow.
- **D3 (proposed)** — Storage is a SQLModel table, not tenant YAML. The YAML is loaded
  once at startup and `save_settings` re-validates the whole file
  (`app/core/tenant_loader.py`, `app/services/admin_settings.py`); users must be
  createable at runtime without a restart.
- **D4 (proposed)** — The user page is reached by an opaque token whose SHA-256 is
  stored, following `handoff.inbox_token_sha256` and `app/api/inbox_pages.py`. No second
  password store is introduced.
- **D5 (proposed)** — Options are 1–3 reply buttons (WhatsApp interactive reply-button
  limit is 3), each carrying a stable id that maps to an existing action. List mode
  stays out of scope.
- **D6 (proposed)** — Calendly "sync" is read-only: `GET /users/me` and
  `GET /event_types`, storing the chosen event-type URI and its scheduling URL. The API
  has no event-type creation endpoint; nothing is created in Calendly.

## Primary flow (the reading this spec builds)

1. Admin opens the tenant admin page and creates a user: name + phone.
2. The phone receives the automated WhatsApp message with the configured options
   (in-memory adapter in the demo).
3. The user opens their tokenized page, edits the message body and the option labels,
   connects a Calendly event type, and saves.
4. A test send shows the new message and options.
5. Choosing an option walks the existing booking path and the booking is visible in
   Calendly (sandbox in the e2e test).

**Open for the human gate:** whether the configurable menu is the one sent **to the
user's own phone** (this reading — a per-user notification/confirmation menu) or the
customer-facing menu sent to **customers of that user's number** (which would make the
config per-user but the recipient a customer). This reading is chosen because multiple
users inside one tenant cannot each own the tenant's customer menu.

## Constraints (facts, with sources)

- A business-initiated WhatsApp message — the menu fired right after a phone is added —
  must be a Meta-approved **template**. Free-form text and interactive buttons only work
  inside the 24-hour customer-service window the customer opens. Source:
  `docs/research/whatsapp-coexistence.md` §6 (l. 316-322) and §8-C (l. 449-451).
  The demo uses the in-memory adapter (D2), so the template gate does not block it.
- Interactive reply buttons: maximum 3. List rows: maximum 10 (`MAX_LIST_OPTIONS = 10`,
  `app/core/tenant_config.py`).
- A WhatsApp Business number cannot be onboarded from a web form (WABA, Embedded
  Signup, `phone_number_id`); adding a phone here is a notification/demo number, not a
  new Meta line. Source: `docs/research/whatsapp-coexistence.md` §7.
- Calendly Free allows one event type, so multi-user tenants need a paid plan. Source:
  `docs/research/calendar-provider-access.md`.

## Out of scope

- Provisioning a Meta WhatsApp Business account or Embedded Signup.
- Real template creation/approval in the Meta console.
- Changing the tenant YAML schema or the startup-only load model.
- Sending to real customers in the demo.

## Demo deliverable

**MP4** recordings of every use case in this spec, saved in `demo/` at the repo root.

- `demo/` is **gitignored** — nothing is committed, and the PR carries no binary.
- One MP4 per use case, named `<spec>-<flow>.mp4` (e.g.
  `demo/018-admin-created-users.mp4`), so later specs add files beside it and never
  overwrite one.
- Playwright records the flow; the result is converted to MP4 with `ffmpeg`.
- Recorded after the implementation is green. The folder and the list of files are
  reported in the PR body; the recording itself never enters the repository.

## Tasks

# 018 — Admin-created users with a configurable WhatsApp menu — Tasks

Tier: `mvp`. Stack: Python 3.11, FastAPI, pydantic v2, SQLModel, pytest.
Reading adopted (informal spec §Primary flow): the configurable menu is sent **to the
user's own phone**. Decisions D1–D6 from `00-informal.md` are taken as given.

## Task 1 — `TenantUser` record and store
- New SQLModel table in `app/models/` with fields: `id`, `tenant_id`, `name`, `phone`,
  `menu_body`, `menu_options` (serialized), `calendly_event_type_uri` (nullable),
  `calendly_scheduling_url` (nullable), `page_token_sha256`.
- New sqlite store in `app/repositories/` following the existing store pattern; methods to
  create, list by tenant, get by id, get by (tenant, phone), update menu, update Calendly.
- `create` validates: `name` non-empty after trimming; `phone` valid E.164 via
  `app/domain/e164.py`; returns a typed error (not an exception) for each failure.
- `create` rejects a phone already used by another user in the same tenant
  (`duplicate_phone`); the same phone in a different tenant is accepted.
- `list` returns only users of the requested tenant.
- Created users survive store re-instantiation against the same db (no restart / YAML write;
  tenant YAML files are not modified).

## Task 2 — Menu value object
- Domain type (in `app/domain/`) holding `body` and 1–3 options; each option = `(id, label)`.
- `body` non-empty after trimming, else error `empty_body`.
- Option count 0 → `no_options`; count > 3 → `too_many_options` (D5).
- Option `id` must be one of `menu:cita`, `menu:reserva`, `menu:otro`
  (`app/domain/conversation.py`), else `unknown_action`; duplicate ids → `duplicate_action`.
- Option `label` non-empty after trimming, else `empty_label`.
- A default menu factory returns the current catalog body and options from
  `app/domain/message_catalog.py`; new users are created with this default.

## Task 3 — User page token
- Creating a user generates an opaque random token; only its SHA-256 hex is persisted
  (`page_token_sha256`), mirroring `handoff.inbox_token_sha256`.
- The raw token is returned exactly once (creation response / admin page) and never stored.
- Resolving `/v1/admin/<tenant_id>/users/<user_id>?token=...` (or equivalent path) with a
  token whose hash matches returns 200; a missing or non-matching token returns 404; a
  matching token for another tenant's user returns 404.
- Comparison of hashes uses constant-time compare (`hmac.compare_digest`).

## Task 4 — Admin page: list and create users
- Admin page (`app/api/admin_pages.py` + admin router) renders a users section listing every
  user of the tenant (name and phone).
- A POST create form takes `name` + `phone`; it is protected by the existing CSRF token and
  exact-origin checks — missing/bad CSRF or foreign Origin → 403 and no user created.
- Validation errors from Task 1 re-render the page with a 4xx status and no user created.
- On success the user is created with the default menu (Task 2) and the menu is sent to the
  user's phone through the messaging gateway as reply buttons (`send_buttons`), with the
  menu body and option ids/labels.
- User-supplied name/phone are HTML-escaped wherever rendered.
- Requires the existing admin authentication; unauthenticated request → same rejection as
  existing admin routes.

## Task 5 — User page: edit menu and test send
- GET user page (Task 3 token) renders a form with the current `menu_body` and option labels.
- POST save validates via Task 2; on success persists; on error returns 4xx, re-renders, and
  leaves the stored menu unchanged.
- POST test-send sends the stored menu to the user's phone via `send_buttons`.
- Save and test-send POSTs enforce CSRF + exact-origin (403 otherwise).
- Body and labels are HTML-escaped when rendered.

## Task 6 — Calendly read-only sync
- A Calendly client call `GET /users/me` then `GET /event_types?user=<uri>` lists event types
  (name, URI, scheduling URL) on the user page.
- Choosing one stores `calendly_event_type_uri` and `calendly_scheduling_url` on the user.
- Only GET requests are issued to Calendly; no create/update endpoint is called (D6).
- A choice of a URI not in the fetched list is rejected (4xx, nothing stored).
- Calendly HTTP failure renders a generic error message; the upstream error body is not
  shown to the client.
- Unconfigured Calendly credential → page shows "not connected", no request is made.

## Task 7 — Runtime: menu built from the user record
- When a menu is sent to, or an inbound message arrives from, a phone that matches a
  `TenantUser` of the tenant routed by `phone_number_id` (`meta_webhooks.py`), the menu body
  and options come from that user's record, not from `message_catalog`.
- A phone that matches no user keeps the existing catalog menu unchanged (regression).
- An inbound reply with option id `menu:cita` from a user's phone enters the existing booking
  path; when the user has a `calendly_event_type_uri`, booking goes through
  `CalendlyCalendarGateway` with that event type.

## Task 8 — E2E test
- A pytest test marked `e2e` (excluded by default) covers: create user via admin page →
  in-memory adapter records buttons sent to the phone → inbound `menu:cita` reply →
  booking created in Calendly sandbox.
- Skips with an explicit reason when Calendly sandbox credentials are absent.
- Cleans up the created Calendly booking (cancel) in teardown.

## Deliverable outside task checks
- Demo recordings: MP4, one per use case, written to `demo/` at the repo root, which is
  gitignored. Nothing is committed; the PR body lists the files only. Not a
  code-checkable criterion; no scenario file.

## Open questions (for the human gate)
1. Recipient reading: this spec builds "menu sent to the user's own phone" as the informal
   spec chose. Confirm, or the runtime task (7) changes recipient semantics.
2. Real (non in-memory) send right after phone creation needs an approved Meta template;
   this spec sends interactive buttons only (D2). Confirm template path stays out of scope.
3. Label length cap: WhatsApp reply-button titles have a provider length limit not cited in
   the informal spec; no cap is enforced here. Add one?
4. D3–D6 are marked "proposed" in the informal spec; this spec treats them as accepted.

## Acceptance scenarios

## AC-018-01 — Create a valid user
## AC-018-02 — Blank name rejected
## AC-018-03 — Invalid phone rejected
## AC-018-04 — Duplicate phone in same tenant rejected
## AC-018-05 — Same phone allowed in another tenant
## AC-018-06 — Users persist without restart or YAML change
## AC-018-07 — Valid menu with three options
## AC-018-08 — Empty body rejected
## AC-018-09 — Zero options rejected
## AC-018-10 — Four options rejected
## AC-018-11 — Unknown action id rejected
## AC-018-12 — Duplicate action id rejected
## AC-018-13 — Empty label rejected
## AC-018-14 — New user gets catalog default menu
## AC-018-15 — Only the hash is stored
## AC-018-16 — Valid token opens the page
## AC-018-17 — Wrong or missing token is 404
## AC-018-18 — Token cannot cross tenants
## AC-018-19 — Admin page lists tenant users
## AC-018-20 — Create user sends default menu to phone
## AC-018-21 — Missing CSRF rejected
## AC-018-22 — Foreign Origin rejected
## AC-018-23 — Invalid input re-renders without creating
## AC-018-24 — Name is HTML-escaped
## AC-018-25 — Unauthenticated create rejected
## AC-018-26 — Page shows current menu
## AC-018-27 — Save valid menu persists
## AC-018-28 — Invalid save leaves menu unchanged
## AC-018-29 — Test send uses stored menu
## AC-018-30 — Save/test-send without CSRF rejected
## AC-018-31 — Menu text is HTML-escaped
## AC-018-32 — Event types listed
## AC-018-33 — Choosing an event type stores it
## AC-018-34 — URI not in list rejected
## AC-018-35 — Upstream error not leaked
## AC-018-36 — Unconfigured credential
## AC-018-37 — User phone gets user menu
## AC-018-38 — Non-user phone keeps catalog menu
## AC-018-39 — Option menu:cita enters booking with user's event type
## AC-018-40 — End to end with Calendly sandbox
## AC-018-41 — Skips without credentials

## Verification

# 018-admin-created-users — Verification (stage 4)

Attempt 1, phase 1 (first full run).

**Verdict: FAIL** — gate `traceability` exited 1 with 6 findings.

## Evidence: scenario traceability

command: .standards/scripts/check-scenario-traceability.sh --spec 018-admin-created-users --json
exit: 1
at: 2026-12-10T14:19:44Z

{
  "checks": [1, 2],
  "passes": ["AC-018-01 — traced to a test", "AC-018-02 — traced to a test", "AC-018-03 — traced to a test", "AC-018-04 — traced to a test", "AC-018-05 — traced to a test", "AC-018-06 — traced to a test", "AC-018-07 — traced to a test", "AC-018-08 — traced to a test", "AC-018-14 — traced to a test", "AC-018-15 — traced to a test", "AC-018-16 — traced to a test", "AC-018-17 — traced to a test", "AC-018-18 — traced to a test", "AC-018-19 — traced to a test", "AC-018-20 — traced to a test", "AC-018-21 — traced to a test", "AC-018-23 — traced to a test", "AC-018-24 — traced to a test", "AC-018-25 — traced to a test", "AC-018-26 — traced to a test", "AC-018-27 — traced to a test", "AC-018-28 — traced to a test", "AC-018-29 — traced to a test", "AC-018-30 — traced to a test", "AC-018-31 — traced to a test", "AC-018-32 — traced to a test", "AC-018-33 — traced to a test", "AC-018-34 — traced to a test", "AC-018-35 — traced to a test", "AC-018-36 — traced to a test", "AC-018-37 — traced to a test", "AC-018-38 — traced to a test", "AC-018-39 — traced to a test", "AC-018-40 — traced to a test", "AC-018-41 — traced to a test"],
  "fails": ["AC-018-09 — scenario defined in specs/018-admin-created-users/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-018-10 — scenario defined in specs/018-admin-created-users/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-018-11 — scenario defined in specs/018-admin-created-users/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-018-12 — scenario defined in specs/018-admin-created-users/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-018-13 — scenario defined in specs/018-admin-created-users/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced.", "AC-018-22 — scenario defined in specs/018-admin-created-users/20-acceptance/ but no test references it.  Add a test named after this ID, or confirm with 10-tasks.md that it's obsolete  and remove the scenario instead of leaving it untraced."]
}

## Evidence: full test suite

command: uv run pytest
exit: 0
at: 2026-12-10T14:19:55Z
Test-run hash: 27e6a2e345c138822a313757461baf3798378a2dd2561c7b28ab2f58762bd1eb

SUMMARY: mode=run exit=0 signal=0 log_lines=19 log=/tmp/pipeline/018-verifier-full-suite.log
1269 passed, 32 deselected in 466.26s (0:07:46)
(pre-run hash identical: 27e6a2e3…bd1eb — tree unchanged during run; 0 skipped; 32 deselected by the project's pytest marker config)
full log: §Raw log: full test suite

Finding (baseline repair, not a gate failure): 5 tests (s011_13, s016_35/36/37, s012_11) were red at `main` before this spec; the human approved a test-data-only repair in this branch (no `app/` change).

## Evidence: complexity gate

command: uv run ruff check .
exit: 0
at: 2026-12-10T14:27:49Z

All checks passed!

command: uv run ruff format --check .
exit: 0
at: 2026-12-10T14:27:49Z

423 files already formatted

command: uv run mypy --strict app
exit: 0
at: 2026-12-10T14:27:49Z

Success: no issues found in 140 source files

## Evidence: design-principles gate

command: .standards/scripts/check-code-principles.sh app
exit: 0
at: 2026-12-10T14:27:56Z

Checking design principles in: app (tier: mvp)

WARN Cyclomatic complexity >6 (python): app/services/whatsapp_booking.py:50:59:_price_line:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN Cyclomatic complexity >6 (python): app/services/booking_tools.py:176:190:_find_slots:CC=8 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN Cyclomatic complexity >6 (python): app/adapters/voice/selfhosted/llm.py:104:118:build:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN Cyclomatic complexity >6 (python): app/adapters/messaging/meta_inbound.py:25:37:_reply:CC=12 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN Cyclomatic complexity >6 (python): app/adapters/messaging/meta_inbound.py:37:44:_profile_name:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN Cyclomatic complexity >6 (python): app/adapters/messaging/meta_inbound.py:69:82:inbound_events:CC=7 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]

--- DRY ---
WARN Possible duplication (4x identical 4-line block, first at app/api/routers/admin/preview.py:29): request: Request, /container: ContainerDep, /settings: SettingsDep, /tenant_id: str,
WARN Possible duplication (4x identical 4-line block, first at app/api/routers/admin/preview.py:30): container: ContainerDep, /settings: SettingsDep, /auth: AuthDep, /request: Request,
WARN Possible duplication (3x identical 4-line block, first at app/api/routers/admin/user_page_routes.py:125): user_id: int, /request: Request, /container: ContainerDep, /tenant_id: str,
WARN Possible duplication (3x identical 4-line block, first at app/adapters/messaging/in_memory.py:50): to: str, /template_name: str, /params: Mapping[str, str], /self,
WARN Possible duplication (3x identical 4-line block, first at app/adapters/messaging/in_memory.py:51): template_name: str, /params: Mapping[str, str], /buttons: Sequence[Button] = (), /to: str,
WARN Possible duplication (3x identical 4-line block, first at app/adapters/messaging/in_memory.py:49): self, /to: str, /template_name: str, /def send_template(
WARN Possible duplication (3x identical 4-line block, first at app/api/routers/admin/user_page_routes.py:126): request: Request, /container: ContainerDep, /settings: SettingsDep, /user_id: int,
WARN Possible duplication (3x identical 4-line block, first at app/adapters/calendar/calcom.py:72): if isinstance(sent, Err): /return sent /try: /)
WARN Possible duplication (3x identical 4-line block, first at app/api/routers/admin/user_page_routes.py:127): container: ContainerDep, /settings: SettingsDep, /service: TenantUserServiceDep, /request: Request,
WARN Possible duplication (2x identical 4-line block, first at app/adapters/messaging/in_memory.py:12): validate_rows, /) /from app.domain.ports import MessagingResult /validate_buttons,

--- YAGNI ---
PASS YAGNI (python): no premature abstractions detected

--- SOLID ---
WARN SRP: possible god file (python) — app/services/booking_tools.py: 230 lines, 19 methods (split by responsibility)
WARN SRP: possible god file (python) — app/core/tenant_config.py: 322 lines, 20 methods (split by responsibility)
WARN SRP: possible god file (python) — app/core/tenant_factories.py: 145 lines, 18 methods (split by responsibility)
WARN SRP: possible god file (python) — app/domain/ports.py: 113 lines, 18 methods (split by responsibility)
PASS SOLID-OCP (python): no large type-dispatch chains
WARN LSP: 10 isinstance checks in one file (python) — app/services/booking_tools.py (suggests broken substitutability or type dispatch)
WARN LSP: 3 isinstance checks in one file (python) — app/services/booking_service.py (suggests broken substitutability or type dispatch)
WARN LSP: 7 isinstance checks in one file (python) — app/adapters/voice/selfhosted/processors.py (suggests broken substitutability or type dispatch)
WARN LSP: 4 isinstance checks in one file (python) — app/adapters/calendar/calendly_event_types.py (suggests broken substitutability or type dispatch)
WARN LSP: 4 isinstance checks in one file (python) — app/adapters/calendar/staff_calendar.py (suggests broken substitutability or type dispatch)
WARN LSP: 3 isinstance checks in one file (python) — app/adapters/calendar/http_client.py (suggests broken substitutability or type dispatch)
WARN LSP: 6 isinstance checks in one file (python) — app/adapters/calendar/calendly.py (suggests broken substitutability or type dispatch)
PASS SOLID-ISP (python): no fat interfaces
PASS SOLID-DIP (java): no domain→infrastructure imports
PASS SOLID-DIP (go): no domain→infrastructure imports
PASS SOLID-DIP (node): no domain→infrastructure imports
PASS SOLID-DIP (python): no domain→infrastructure imports
PASS SOLID-DIP (rust): no domain→infrastructure imports

--- Component-per-file ---

--- Property tests ---
Property tests: skipped (project tier is mvp — production+ required)

--- Comments ---
PASS Comments gate: no violations found

--- Naming ---
WARN Naming: more than three parameters (_send) (app/adapters/calendar/calcom.py:46)
WARN Naming: more than three parameters (request) (app/adapters/calendar/calendly_event_types.py:40)
WARN Naming: more than three parameters (_attempt) (app/adapters/calendar/http_client.py:83)
WARN Naming: more than three parameters (__init__) (app/adapters/calendar/staff_calendar.py:52)
WARN Naming: more than three parameters (_fetch_slots) (app/adapters/calendar/staff_calendar.py:70)
WARN Naming: more than three parameters (request) (app/adapters/calendar/staff_calendar.py:118)
WARN Naming: more than three parameters (request) (app/adapters/calendar/staff_calendar.py:151)
WARN Naming: more than three parameters (send_buttons) (app/adapters/messaging/in_memory.py:41)
WARN Naming: more than three parameters (send_list) (app/adapters/messaging/in_memory.py:46)
WARN Naming: more than three parameters (send_buttons) (app/adapters/messaging/meta_cloud.py:68)
WARN Naming: more than three parameters (send_list) (app/adapters/messaging/meta_cloud.py:75)
WARN Naming: more than three parameters (_post) (app/adapters/messaging/meta_cloud.py:108)
WARN Naming: more than three parameters (__init__) (app/adapters/voice/selfhosted/llm.py:28)
WARN Naming: more than three parameters () (app/adapters/voice/selfhosted/llm.py:68)
WARN Naming: more than three parameters (CallSession) (app/adapters/voice/selfhosted/media_pipeline.py:96)
WARN Naming: noise word in type name (CallProcessor) (app/adapters/voice/selfhosted/processors.py:52)
WARN Naming: more than three parameters (_speak) (app/adapters/voice/selfhosted/processors.py:204)
WARN Naming: noise word in type name (VadProcessor) (app/adapters/voice/selfhosted/vad_processor.py:19)
WARN Naming: more than three parameters (_ignore) (app/adapters/voice/selfhosted/vad_processor.py:50)
WARN Naming: more than three parameters (__init__) (app/api/errors.py:12)
WARN Naming: more than three parameters (_forms) (app/api/inbox_pages.py:72)
WARN Naming: more than three parameters () (app/api/routers/admin/preview.py:24)
WARN Naming: more than three parameters (datetime) (app/api/routers/admin/preview.py:46)
WARN Naming: more than three parameters (render_settings) (app/api/routers/admin/settings_routes.py:62)
WARN Naming: more than three parameters (UserPageView) (app/api/routers/admin/user_page_routes.py:68)
WARN Naming: more than three parameters (_open) (app/api/routers/admin/user_page_routes.py:90)
WARN Naming: more than three parameters (_open) (app/api/routers/admin/user_page_routes.py:106)
WARN Naming: more than three parameters (_guard_post) (app/api/routers/admin/user_page_routes.py:108)
WARN Naming: more than three parameters (_view) (app/api/routers/admin/user_page_routes.py:117)
WARN Naming: more than three parameters (_open) (app/api/routers/admin/user_page_routes.py:133)
WARN Naming: more than three parameters (_guard_post) (app/api/routers/admin/user_page_routes.py:134)
WARN Naming: more than three parameters (_view) (app/api/routers/admin/user_page_routes.py:136)
WARN Naming: more than three parameters (_open) (app/api/routers/admin/user_page_routes.py:153)
WARN Naming: more than three parameters (_guard_post) (app/api/routers/admin/user_page_routes.py:155)
WARN Naming: more than three parameters (_view) (app/api/routers/admin/user_page_routes.py:157)
WARN Naming: more than three parameters (update_calendly) (app/api/routers/admin/user_page_routes.py:163)
WARN Naming: more than three parameters (_view) (app/api/routers/admin/user_page_routes.py:164)
WARN Naming: more than three parameters (users_html) (app/api/routers/admin/users_routes.py:48)
WARN Naming: more than three parameters (_conversation_page) (app/api/routers/inbox.py:132)
WARN Naming: more than three parameters (_check_signature) (app/api/routers/twilio_webhooks.py:59)
WARN Naming: more than three parameters (_check_signature) (app/api/routers/twilio_webhooks.py:105)
WARN Naming: more than three parameters (_serve) (app/api/routers/voice_media.py:124)
WARN Naming: more than three parameters (CallEnd) (app/api/routers/voice_media.py:150)
WARN Naming: more than three parameters (run_media_call) (app/api/routers/voice_media.py:151)
WARN Naming: single-character identifier (s) (app/api/routers/voice_media.py:158)
WARN Naming: more than three parameters (_choose_form) (app/api/user_pages.py:114)
WARN Naming: more than three parameters (Factories) (app/core/tenant_factories.py:136)
WARN Naming: more than three parameters () (app/core/tenant_loader.py:19)
WARN Naming: more than three parameters (send_buttons) (app/domain/ports.py:65)
WARN Naming: more than three parameters (send_list) (app/domain/ports.py:67)
WARN Naming: more than three parameters (record_call) (app/domain/ports.py:105)
WARN Naming: more than three parameters (record_activity) (app/repositories/conversation_store.py:63)
WARN Naming: more than three parameters (LoggedMessage) (app/repositories/conversation_store.py:113)
WARN Naming: more than three parameters (record_onboarding) (app/repositories/conversation_store.py:126)
WARN Naming: more than three parameters (update_menu) (app/repositories/tenant_users.py:82)
WARN Naming: more than three parameters (update_calendly) (app/repositories/tenant_users.py:89)
WARN Naming: more than three parameters (record_call) (app/repositories/voice_usage.py:18)
WARN Naming: more than three parameters (_add_seconds) (app/repositories/voice_usage.py:36)
WARN Naming: more than three parameters (record_followup) (app/repositories/whatsapp_store.py:38)
WARN Naming: more than three parameters (create_token) (app/repositories/whatsapp_store.py:71)
WARN Naming: more than three parameters (get_choice) (app/repositories/whatsapp_store.py:84)
WARN Naming: more than three parameters (_set_booked) (app/repositories/whatsapp_store.py:98)
WARN Naming: more than three parameters () (app/services/admin_auth.py:68)
WARN Naming: more than three parameters (_book) (app/services/booking_tools.py:210)
WARN Naming: more than three parameters (__init__) (app/services/end_of_call.py:29)
WARN Naming: more than three parameters (record_first_response) (app/services/first_response.py:43)
WARN Naming: more than three parameters (report_first_response) (app/services/first_response.py:49)
WARN Naming: more than three parameters (_quota_exhausted) (app/services/followup.py:63)
WARN Naming: more than three parameters (notify_owner_text) (app/services/followup.py:70)
WARN Naming: more than three parameters (send_template) (app/services/followup.py:81)
WARN Naming: more than three parameters (record_followup) (app/services/followup.py:83)
WARN Naming: more than three parameters (reply) (app/services/inbox.py:62)
WARN Naming: more than three parameters (_payload) (app/services/media_call.py:79)
WARN Naming: more than three parameters (notify_owner_text) (app/services/outbound.py:23)
WARN Naming: more than three parameters (should_connect) (app/services/selfhosted_inbound.py:27)
WARN Naming: more than three parameters (handle) (app/services/selfhosted_inbound.py:31)
WARN Naming: more than three parameters (_row) (app/services/slot_offer.py:65)
WARN Naming: more than three parameters (create_token) (app/services/slot_offer.py:67)
WARN Naming: more than three parameters (open_page) (app/services/tenant_users.py:57)
WARN Naming: more than three parameters (save_menu) (app/services/tenant_users.py:66)
WARN Naming: more than three parameters (select) (app/services/whatsapp_booking.py:79)
WARN Naming: more than three parameters (decline) (app/services/whatsapp_booking.py:90)
WARN Naming: more than three parameters (notify_owner_text) (app/services/whatsapp_booking.py:122)
WARN Naming: more than three parameters (_route) (app/services/whatsapp_conversation.py:115)
WARN Naming: more than three parameters (notify_owner_text) (app/services/whatsapp_conversation.py:145)

--- Null discipline ---

---------------------------------------------
✔ Design-principles check: 0 FAIL(s), 112 WARN(s).
  WARNs are review hints — verify each before merging.

command: .standards/scripts/check-code-principles.sh tests
exit: 0
at: 2026-12-10T14:28:03Z

Checking design principles in: tests (tier: mvp)

WARN Method body >20 lines (python): tests/e2e/harness.py:174:204:base_tenant:KISS_LINES=28 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN Method body >20 lines (python): tests/e2e/harness.py:242:269:calcom_access_probe:KISS_LINES=25 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN Method body >20 lines (python): tests/e2e/support.py:157:184:ws_call:KISS_LINES=25 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN Method body >20 lines (python): tests/support/selfhosted.py:71:99:sh_data:KISS_LINES=26 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN Method body >20 lines (python): tests/support/builders.py:81:111:make_tenant_data:KISS_LINES=28 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]
WARN Method body >20 lines (python): tests/support/whatsapp.py:51:84:wa_data:KISS_LINES=31 [approximate heuristic — comprehension/decorator forms can inflate the count; ADR 0006 warn phase]

--- DRY ---
WARN Possible duplication (3x identical 4-line block, first at tests/support/rig.py:19): from app.core.config import Settings /from app.core.container import build_container /from app.core.tenant_config import TenantConfig /from app.adapters.sms.in_memory import InMemorySmsGateway
WARN Possible duplication (3x identical 4-line block, first at tests/e2e/harness.py:188): "max_options": 3, /"slot_length_minutes": 60, /"booking_horizon_days": 7, /"slots": {
WARN Possible duplication (2x identical 4-line block, first at tests/support/rig.py:13): from typing import Any /from zoneinfo import ZoneInfo /from fastapi.testclient import TestClient /from pathlib import Path
WARN Possible duplication (2x identical 4-line block, first at tests/support/selfhosted.py:17): from sqlmodel import Session /from app.adapters.messaging.in_memory import InMemoryMessagingGateway /from app.adapters.sms.in_memory import InMemorySmsGateway /from fastapi.testclient import TestClient
WARN Possible duplication (2x identical 4-line block, first at tests/support/rig.py:11): from pathlib import Path /from typing import Any /from zoneinfo import ZoneInfo /from datetime import UTC, datetime, timedelta
WARN Possible duplication (2x identical 4-line block, first at tests/support/selfhosted.py:16): from fastapi.testclient import TestClient /from sqlmodel import Session /from app.adapters.messaging.in_memory import InMemoryMessagingGateway /from zoneinfo import ZoneInfo
WARN Possible duplication (2x identical 4-line block, first at tests/support/admin.py:9): from datetime import UTC, datetime, timedelta /from pathlib import Path /from typing import Any /from dataclasses import dataclass, replace
WARN Possible duplication (2x identical 4-line block, first at tests/support/selfhosted.py:10): from datetime import UTC, datetime, timedelta /from pathlib import Path /from typing import Any /from dataclasses import dataclass, field, replace
WARN Possible duplication (2x identical 4-line block, first at tests/support/admin.py:8): from dataclasses import dataclass, replace /from datetime import UTC, datetime, timedelta /from pathlib import Path /from contextlib import contextmanager
WARN Possible duplication (2x identical 4-line block, first at tests/support/selfhosted.py:9): from dataclasses import dataclass, field, replace /from datetime import UTC, datetime, timedelta /from pathlib import Path /from contextlib import contextmanager

--- YAGNI ---
PASS YAGNI (python): no premature abstractions detected

--- SOLID ---
WARN SRP: possible god file (python) — tests/support/media.py: 334 lines, 32 methods (split by responsibility)
WARN SRP: possible god file (python) — tests/support/selfhosted.py: 248 lines, 18 methods (split by responsibility)
WARN SRP: possible god file (python) — tests/support/whatsapp.py: 372 lines, 29 methods (split by responsibility)
PASS SOLID-OCP (python): no large type-dispatch chains
WARN LSP: 6 isinstance checks in one file (python) — tests/support/media.py (suggests broken substitutability or type dispatch)
PASS SOLID-ISP (python): no fat interfaces
PASS SOLID-DIP (java): no domain→infrastructure imports
PASS SOLID-DIP (go): no domain→infrastructure imports
PASS SOLID-DIP (node): no domain→infrastructure imports
PASS SOLID-DIP (python): no domain→infrastructure imports
PASS SOLID-DIP (rust): no domain→infrastructure imports

--- Component-per-file ---

--- Property tests ---
Property tests: skipped (project tier is mvp — production+ required)

--- Comments ---
PASS Comments gate: no violations found

--- Naming ---
WARN Naming: more than three parameters () (tests/e2e/flow.py:67)
WARN Naming: more than three parameters (reply_message) (tests/e2e/flow.py:90)
WARN Naming: more than three parameters (dial_status) (tests/e2e/flow.py:115)
WARN Naming: more than three parameters (meta) (tests/e2e/flow.py:125)
WARN Naming: more than three parameters (reply_message) (tests/e2e/flow.py:139)
WARN Naming: more than three parameters (Flow) (tests/e2e/flow.py:182)
WARN Naming: more than three parameters (sign_twilio) (tests/e2e/harness.py:163)
WARN Naming: single-character identifier (s) (tests/e2e/support.py:60)
WARN Naming: more than three parameters (datetime) (tests/support/admin.py:27)
WARN Naming: more than three parameters (AdminRig) (tests/support/admin.py:150)
WARN Naming: more than three parameters (datetime) (tests/support/builders.py:28)
WARN Naming: more than three parameters (datetime) (tests/support/builders.py:36)
WARN Naming: more than three parameters (say) (tests/support/media.py:107)
WARN Naming: more than three parameters (MediaRig) (tests/support/media.py:270)
WARN Naming: more than three parameters (post_signed) (tests/support/rig.py:51)
WARN Naming: more than three parameters (datetime) (tests/support/selfhosted.py:140)
WARN Naming: more than three parameters (TenantContainer) (tests/support/selfhosted.py:183)
WARN Naming: more than three parameters (replace) (tests/support/selfhosted.py:189)
WARN Naming: more than three parameters (ShRig) (tests/support/selfhosted.py:191)
WARN Naming: more than three parameters (create) (tests/support/tenant_users.py:51)
WARN Naming: more than three parameters (datetime) (tests/support/whatsapp.py:39)
WARN Naming: more than three parameters (datetime) (tests/support/whatsapp.py:85)
WARN Naming: more than three parameters (hand_off) (tests/support/whatsapp.py:362)

--- Null discipline ---

---------------------------------------------
✔ Design-principles check: 0 FAIL(s), 43 WARN(s).
  WARNs are review hints — verify each before merging.

WARN flag: 0 FAIL; 112 WARN (app) + 43 WARN (tests) recorded verbatim above for the Architect.

## Evidence: scenario-to-behavior spot check

command: read 20-acceptance/AC-004-admin-create-users.md (AC-018-20, AC-018-24) against tests/acceptance/test_s018_ac_004_admin_users.py
exit: 0
at: 2026-12-10T14:29:00Z

- AC-018-20 → test_ac_018_20_create_user_sends_default_menu_to_phone: asserts 1 user created, exactly one ("buttons", PHONE) message, default body "How can we help you?", option ids [MENU_CITA, MENU_RESERVA, MENU_OTRO]. Matches Given/When/Then.
- AC-018-24 → test_ac_018_24_name_is_html_escaped: seeds "<script>x</script>", GET admin page, asserts "&lt;script&gt;" present and raw tag absent. Matches.
- AC-018-22 (behavior) → param case "22_foreign_origin" of test_ac_018_21_22_forged_create_rejected asserts 403, 0 users, 0 messages — behavior matches, but the test name does not carry the ID AC-018-22, hence the traceability finding.

## Evidence: no unaccounted behavior

Finding lines (not a runnable command):
- app/ changes (deps, admin routers, meta_webhooks, container, db, admin_catalog, ports.EventTypeSource, whatsapp_conversation) + new modules trace to Tasks 1–7.
- Flag: test-only edits beyond the 5 approved baseline tests: tests/acceptance/test_s004_ac_003/006/007, test_s010_ac_005/009, test_s015_ac_006, tests/unit/selfhosted/test_s010_booking_tools_unit.py, test_s015_turn_lifecycle.py, tests/support/calendar_stubs.py, selfhosted.py, new tests/support/dates.py — replace hard-coded 2026-12 dates with future_date(). Test-data only, no assertion semantics changed in the sampled diff (s004_ac_007), but outside the human-approved list; justify or get approval.

## Failing gates

- traceability: exit 1 — AC-018-09, AC-018-10, AC-018-11, AC-018-12, AC-018-13 (covered by range-named test_ac_018_08_to_13_invalid_menus_rejected) and AC-018-22 (covered by test_ac_018_21_22_forged_create_rejected) have no test referencing their ID. Route: Coder (name tests/params after each ID).

## Raw log: full test suite

command: uv run pytest
exit: 0
at: 2026-12-10T14:19:55Z

........................................................................ [  5%]
........................................................................ [ 11%]
........................................................................ [ 17%]
........................................................................ [ 22%]
........................................................................ [ 28%]
........................................................................ [ 34%]
........................................................................ [ 39%]
........................................................................ [ 45%]
........................................................................ [ 51%]
........................................................................ [ 56%]
........................................................................ [ 62%]
........................................................................ [ 68%]
........................................................................ [ 73%]
........................................................................ [ 79%]
........................................................................ [ 85%]
........................................................................ [ 90%]
........................................................................ [ 96%]
.............................................                            [100%]
1269 passed, 32 deselected in 466.26s (0:07:46)

## Re-verification: traceability (attempt 2)

Attempt 2, phase 1 — scoped re-verification of the failing gate `traceability` only; all other gates' attempt-1 results stand.

command: .standards/scripts/check-scenario-traceability.sh --spec 018-admin-created-users --checks 1 --json
exit: 0
at: 2026-12-10T14:30:05Z

{
  "checks": [1],
  "passes": ["AC-018-01 — traced to a test", "AC-018-02 — traced to a test", "AC-018-03 — traced to a test", "AC-018-04 — traced to a test", "AC-018-05 — traced to a test", "AC-018-06 — traced to a test", "AC-018-07 — traced to a test", "AC-018-08 — traced to a test", "AC-018-09 — traced to a test", "AC-018-10 — traced to a test", "AC-018-11 — traced to a test", "AC-018-12 — traced to a test", "AC-018-13 — traced to a test", "AC-018-14 — traced to a test", "AC-018-15 — traced to a test", "AC-018-16 — traced to a test", "AC-018-17 — traced to a test", "AC-018-18 — traced to a test", "AC-018-19 — traced to a test", "AC-018-20 — traced to a test", "AC-018-21 — traced to a test", "AC-018-22 — traced to a test", "AC-018-23 — traced to a test", "AC-018-24 — traced to a test", "AC-018-25 — traced to a test", "AC-018-26 — traced to a test", "AC-018-27 — traced to a test", "AC-018-28 — traced to a test", "AC-018-29 — traced to a test", "AC-018-30 — traced to a test", "AC-018-31 — traced to a test", "AC-018-32 — traced to a test", "AC-018-33 — traced to a test", "AC-018-34 — traced to a test", "AC-018-35 — traced to a test", "AC-018-36 — traced to a test", "AC-018-37 — traced to a test", "AC-018-38 — traced to a test", "AC-018-39 — traced to a test", "AC-018-40 — traced to a test", "AC-018-41 — traced to a test"],
  "fails": []
}

command: .standards/scripts/check-scenario-traceability.sh --spec 018-admin-created-users --checks 2 --json
exit: 0
at: 2026-12-10T14:30:06Z

{
  "checks": [2],
  "passes": [],
  "fails": []
}

command: uv run pytest -q tests/acceptance/test_s018_ac_002_menu.py tests/acceptance/test_s018_ac_004_admin_users.py
exit: 0
at: 2026-12-10T14:30:07Z

...............                                                          [100%]
15 passed (per -rA: test_ac_018_07..14 and test_ac_018_19..25, incl. new per-ID test_ac_018_09/10/11/12/13 and test_ac_018_21/22)

Delta since attempt 1 (files newer than the attempt-1 report): tests/acceptance/test_s018_ac_002_menu.py, tests/acceptance/test_s018_ac_004_admin_users.py, runs.jsonl (attempt-1 telemetry append only). No app/ change.

**Verdict (attempt 2, phase 1): PASS** — traceability exit 0 (checks 1 and 2, 0 fails); supersedes the attempt-1 FAIL. Design-principles WARNs and the unaccounted-test-date-edit finding from attempt 1 remain flagged for the Architect.

## Phase 2: CI (round 1)

PR #35, branch spec/018-admin-created-users, head db2499cb7e4a984e79a6bedd49fa7525bd9c139b. Phase 2, round 1 (counter independent of phase 1).

command: timeout 1500 gh pr checks 35 --watch --interval 30; gh pr checks 35 --json name,state,bucket,workflow,link
exit: 0
at: 2026-12-10T14:49:53Z

| name | workflow | bucket | link |
|---|---|---|---|
| Typecheck | CI | **fail** | https://github.com/RexiAI/recepcionista-ai/actions/runs/48570867153/job/149238256359 |
| Unit Tests | CI | pass | https://github.com/RexiAI/recepcionista-ai/actions/runs/48570867153/job/149238256413 |
| Integration Tests | CI | pass | https://github.com/RexiAI/recepcionista-ai/actions/runs/48570867153/job/149243831244 |
| Contract Tests | CI | pass | https://github.com/RexiAI/recepcionista-ai/actions/runs/48570867153/job/149243528992 |
| Lint & Format | CI | pass | https://github.com/RexiAI/recepcionista-ai/actions/runs/48570867153/job/149238255873 |
| Security Scan | CI | pass | https://github.com/RexiAI/recepcionista-ai/actions/runs/48570867153/job/149238256407 |
| Build & Release | CI | skipping (job skipped by its workflow condition — not run on PR) | https://github.com/RexiAI/recepcionista-ai/actions/runs/48570867153/job/149244276871 |
| Docker Build & Push | CI | skipping (job skipped by its workflow condition — not run on PR) | https://github.com/RexiAI/recepcionista-ai/actions/runs/48570867153/job/149244277223 |
| Build image | Deploy | pass | https://github.com/RexiAI/recepcionista-ai/actions/runs/48570867131/job/149238823556 |
| Deploy with Kamal | Deploy | skipping (job skipped by its workflow condition — not run on PR) | https://github.com/RexiAI/recepcionista-ai/actions/runs/48570867131/job/149239544027 |
| security / Trivy Filesystem Scan | Security scans | pass | https://github.com/RexiAI/recepcionista-ai/actions/runs/48570867715/job/149238208404 |
| security / CodeQL SAST | Security scans | pass | https://github.com/RexiAI/recepcionista-ai/actions/runs/48570867715/job/149238209175 |

No neutral checks.

command: gh api repos/RexiAI/recepcionista-ai/commits/db2499cb7e4a984e79a6bedd49fa7525bd9c139b/check-runs --jq '.check_runs[]|select(.conclusion=="failure")|"\(.name) \(.id)"'
exit: 0
at: 2026-12-10T14:50:17Z

Typecheck 149238256359

command: gh run view 48570867153 --log-failed
exit: 0
at: 2026-12-10T14:50:09Z

Typecheck	Run uv run mypy --strict app tests	2026-12-10T14:42:06.6057494Z tests/unit/tenant_users/test_e2e_gate.py:25: error: Module "tests.e2e.test_s018_admin_users" does not explicitly export attribute "require_env"  [attr-defined]
Typecheck	Run uv run mypy --strict app tests	2026-12-10T14:42:06.6243206Z Found 1 error in 1 file (checked 368 source files)
Typecheck	Run uv run mypy --strict app tests	2026-12-10T14:42:06.6567073Z ##[error]Process completed with exit code 1.

Reason: CI runs `mypy --strict app tests`; `tests/unit/tenant_users/test_e2e_gate.py:25` calls `e2e.require_env` via module `tests.e2e.test_s018_admin_users`, which only re-imports it (`from tests.e2e.support import require_env`, line 32) — implicit re-export is forbidden under --strict. Fix (test code only): import `require_env` from `tests.e2e.support` directly. Route: Coder (test code typing defect). Verifier gap noted: stage-4 complexity evidence ran `mypy --strict app` only, not `app tests` as CI does.

**Phase 2 verdict (round 1): FAIL** — failing check: Typecheck (check-run 149238256359).

## Phase 2: CI (round 2)

PR #35, branch spec/018-admin-created-users, head d08a211470e62ddf236ffae3eee6cea06bb31cc4 (round-1 fix c1c7711 + evidence commit). Phase 2, round 2 of 3.

command: timeout 1500 gh pr checks 35 --watch --interval 30; gh pr checks 35 --json name,state,bucket,workflow,link
exit: 0
at: 2026-12-11T16:10:20Z

| name | workflow | bucket | link |
|---|---|---|---|
| Typecheck | CI | pass | https://github.com/RexiAI/recepcionista-ai/actions/runs/48820221113/job/150106721147 |
| Unit Tests | CI | pass | https://github.com/RexiAI/recepcionista-ai/actions/runs/48820221113/job/150106720801 |
| Integration Tests | CI | pass | https://github.com/RexiAI/recepcionista-ai/actions/runs/48820221113/job/150112164434 |
| Contract Tests | CI | pass | https://github.com/RexiAI/recepcionista-ai/actions/runs/48820221113/job/150111833853 |
| Lint & Format | CI | pass | https://github.com/RexiAI/recepcionista-ai/actions/runs/48820221113/job/150106719517 |
| Security Scan | CI | pass | https://github.com/RexiAI/recepcionista-ai/actions/runs/48820221113/job/150106720277 |
| Build & Release | CI | skipping (skipped by workflow condition on PR) | https://github.com/RexiAI/recepcionista-ai/actions/runs/48820221113/job/150112630400 |
| Docker Build & Push | CI | skipping (skipped by workflow condition on PR) | https://github.com/RexiAI/recepcionista-ai/actions/runs/48820221113/job/150112629781 |
| Build image | Deploy | pass | https://github.com/RexiAI/recepcionista-ai/actions/runs/48820221171/job/150106719357 |
| Deploy with Kamal | Deploy | skipping (skipped by workflow condition on PR) | https://github.com/RexiAI/recepcionista-ai/actions/runs/48820221171/job/150107327004 |
| security / Trivy Filesystem Scan | Security scans | pass | https://github.com/RexiAI/recepcionista-ai/actions/runs/48820222066/job/150106722726 |
| security / CodeQL SAST | Security scans | pass | https://github.com/RexiAI/recepcionista-ai/actions/runs/48820222066/job/150106723447 |

command: gh api repos/RexiAI/recepcionista-ai/commits/d08a211470e62ddf236ffae3eee6cea06bb31cc4/check-runs --jq '.check_runs[]|"\(.name)|\(.conclusion)|\(.id)|\(.head_sha[0:7])"'
exit: 0
at: 2026-12-11T16:10:21Z

Build & Release|skipped|150112630400|d08a211
Docker Build & Push|skipped|150112629781|d08a211
Integration Tests|success|150112164434|d08a211
Contract Tests|success|150111833853|d08a211
Deploy with Kamal|skipped|150107327004|d08a211
security / CodeQL SAST|success|150106723447|d08a211
security / Trivy Filesystem Scan|success|150106722726|d08a211
Typecheck|success|150106721147|d08a211
Unit Tests|success|150106720801|d08a211
Security Scan|success|150106720277|d08a211
Lint & Format|success|150106719517|d08a211
Build image|success|150106719357|d08a211

All 12 check-runs on head d08a211; 0 failure, 0 neutral. Round-1 failure (Typecheck 149238256359) resolved: Typecheck 150106721147 success.

**Phase 2 verdict (round 2): PASS** — resolved at phase 2, round 2.

## Quality gates

# 018-admin-created-users — Report (stage 5a)

Autopilot: false
Autopilot decisions: 0

## Verifier verdict (carried forward)

PASS — `25-verification.md`, attempt 2, phase 1 (attempt 1 FAIL on traceability; scoped re-verification passed).

## Mutation

Mutation: skipped (mvp tier) — mutation testing is a `production`-tier gate; Stryker not run. No score exists; none is claimed.

Equivalent mutants: none (no mutation run).

## Complexity summary (carried from 25-verification.md)

- ruff check (incl. C901 ≤6): exit 0, "All checks passed!"
- ruff format --check: exit 0, 423 files already formatted
- mypy --strict app: exit 0, no issues in 140 source files
- Design-principles gate: `app` 0 FAIL / 112 WARN; `tests` 0 FAIL / 43 WARN. WARNs are review hints, not stops; **flagged to the Architect** (full verbatim list in `25-verification.md` §Evidence: design-principles gate).
- Verifier flag carried forward: test-only date edits (hard-coded 2026-12 → `future_date()`) in tests beyond the 5 human-approved baseline tests; test-data only, no `app/` change; needs justification/approval.

## Evidence: mutation score

command: (none — skipped, mvp tier)
exit: 0
at: 2026-12-10T14:40:00Z

Mutation: skipped (mvp tier)

## Evidence: final test status

command: uv run pytest
exit: 0
at: 2026-12-10T14:39:55Z
Test-run hash: 555671d2d45cd162364a6c027fa57e9e12cb723a289a3b6e2d92f6bbea6a42ff

`test-run-reuse.sh --check` returned `RERUN hash-mismatch` (tree changed after the Verifier's attempt-1 run: attempt-2 test edits), so the suite was re-run via
`.standards/scripts/agent-test-summary.sh --run /tmp/pipeline/018-mutation-suite.log -- uv run pytest`.

SUMMARY: mode=run exit=0 signal=0 log_lines=19 log=/tmp/pipeline/018-mutation-suite.log
1269 passed, 32 deselected in 539.86s (0:08:59)
(pre-run hash identical to post-run hash 555671d2…a42ff — tree unchanged during run; started 2026-12-10T14:30:52Z)

## Remediation record

- BLOCK 1: Verifier gate `traceability` (phase 1), attempt 1 → resolved at phase 1, attempt 2 (scoped re-verification, PASS).
- No phase 2 / phase 3 BLOCKs recorded.

PR: https://github.com/RexiAI/recepcionista-ai/pull/35
Commits: 11 (10 before this record commit, plus this one)

## 40-deploy.md

# Deploy verification — 018-admin-created-users

Stage 5c (Deploy Verifier). PR #35, head `d08a211`. Phase 2 (post-PR CI) green.

## Classification

Repo type: non-frontend (Python/FastAPI backend, Docker + Kamal lane).
No `vercel.json`, no frontend framework dependency, no `.vercel` project link, no Vercel Git integration.

## Evidence

### Applicability check
command: n/a (recorded skip; no `vercel` command run, `e2e-runner` not invoked)
exit: n/a
at: 2026-12-11T00:00:00Z

Skip reason: non-frontend repo: no Vercel-linked preview deployment to verify

## Summary

- Deploy URL: n/a
- Build status: skip
- Health check: skip
- E2E verdict: skip
- Timestamp: 2026-12-11T00:00:00Z
- Phase-3 attempt count: 0

Verdict: SKIPPED — non-frontend repo: no Vercel-linked preview deployment to verify

## 45-decisions.md

Condition: Pipeline mode for /home/dbueno/projects/recepcionista-ai/specs/018-admin-created-users
Options: lite, full
Chosen: full
Why: classifier: 9 named path(s) include 'app/api/admin_pages.py', outside docs/, specs/, *.md and scripts/
Reversibility: append a new entry with an explicit lite or full token
At: 2026-12-10T12:48:03Z

