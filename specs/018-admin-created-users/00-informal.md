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
