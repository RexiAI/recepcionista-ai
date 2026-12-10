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
