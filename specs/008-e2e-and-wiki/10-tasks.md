# 008 — E2E against real sandboxes + GitHub wiki: tasks

Source: `00-informal.md` (updated 2026-11-28 to merged code). Scenario IDs `AC-008-NN`; every test function name starts
with `test_s008_` and contains its scenario ID (`ac_008_NN`). All E2E tests live under `tests/e2e/`, carry
`@pytest.mark.e2e`, and are never run by plain `uv run pytest`. No production code under `app/` changes unless a task says so.

## Env var contract (exact names)

App secrets (role-based, already read by the app — ADR 0003 / spec 012):
`RECEPTIONIST_TELEPHONY_ACCOUNT_SID`, `RECEPTIONIST_TELEPHONY_AUTH_TOKEN`, `RECEPTIONIST_STT_API_KEY`,
`RECEPTIONIST_TTS_CREDENTIALS`, `RECEPTIONIST_LLM_API_KEY`, `RECEPTIONIST_MESSAGING_APP_SECRET`,
`RECEPTIONIST_MESSAGING_ACCESS_TOKEN` (named by the E2E tenant's `whatsapp.access_token_env`),
`RECEPTIONIST_CALENDAR_API_KEY` (named by the E2E tenant's `calendar.api_key_env`, Cal.com run),
`RECEPTIONIST_CALENDAR_API_KEY_SECONDARY` (Calendly run).

Test-only (`E2E_*`, never read by `app/`):
`E2E_RECIPIENT_PHONE` (E.164 phone receiving real WhatsApp/calls), `E2E_MESSAGING_PHONE_NUMBER_ID`,
`E2E_MESSAGING_FOLLOWUP_TEMPLATE`, `E2E_CALCOM_EVENT_TYPE_ID`, `E2E_CALENDLY_EVENT_TYPE_URI`,
`E2E_TELEPHONY_FROM_NUMBER`, `E2E_VOICE_NUMBER`, `E2E_PUBLIC_BASE_URL` (https tunnel to the local live server),
`E2E_REQUIRED`.

Assumption (recorded, reversible): the two calendar keys use the role name plus `_SECONDARY` rather than vendor words,
because spec 012 forbids vendor words in env names; event-type ids are test-only values and keep the provider
identifier, which spec 012 allows where it is the choice.

## Task 1 — E2E harness: env gating, run id, live server, signing
Scenarios: `20-acceptance/AC-001-e2e-harness.md`
- `tests/e2e/support.py::require_env(*names)` skips with reason `missing env var(s): <NAME>[, <NAME>]` and never includes a value;
  when `E2E_REQUIRED == "1"` it calls `pytest.fail` with the same reason instead.
- `tests/e2e/conftest.py` provides a function-scoped `run_id` fixture returning `e2e-` + 12 lowercase hex chars.
- A session fixture `live_server` starts `uv run uvicorn app.main:app` on a free port with a tmp SQLite DB and a tmp
  tenants dir, polls `GET /health` every 0.25 s until 200 with a 30 s deadline (no fixed sleep), raises `TimeoutError`
  naming the URL on expiry, terminates the process in teardown, and attaches the server log path to the failure report.
- Signed simulation helpers sign with `app.core.webhook_signatures` (`twilio_signature`) and HMAC-SHA256 `sha256=<hex>`
  (Meta), using the env secret — signature verification is never disabled.
- A tenant builder writes a tenant YAML into the tmp tenants dir from env values (no phone number literal).

## Task 2 — Phone-number and secret hygiene guard
Scenarios: `20-acceptance/AC-002-phone-hygiene.md`
- `tests/unit/test_s008_repo_hygiene.py` (default suite, not `e2e`): when `E2E_RECIPIENT_PHONE` is set, no file in
  `git ls-files` contains its digits (with or without `+`); skips with reason naming the var when unset.
- Same file: no file under `tests/e2e/`, `docs/wiki/` or `.github/workflows/ci-e2e.yml` contains a match of `\+\d{8,15}`
  unless it starts with a placeholder prefix from the test's allowlist constant: `+1305555` (US 555 fiction range,
  as in `config/tenants/example.yml`) or `+3491000` (as in `docs/operations/datos-del-cliente.md`).

## Task 3 — Calendar sandbox: Cal.com free-tier check, Calendly, booking cleanup
Scenarios: `20-acceptance/AC-003-calendar-sandbox.md`
- Cal.com access probe: one `GET` to the Cal.com v2 slots endpoint for `E2E_CALCOM_EVENT_TYPE_ID`; HTTP 401/403 ⇒
  `pytest.skip("Cal.com API not available on this plan (HTTP <code>)")` and the result appended as one line
  `<ISO-8601 UTC> calcom-api-access <allowed|denied HTTP <code>>` to `reports/e2e-provider-access.txt`.
- Booking tests (Cal.com and Calendly) go through the app's `CalcomCalendarGateway` / `CalendlyCalendarGateway`:
  list slots, book the first slot with a synthetic attendee `<digits>@<booking_email_domain>` tagged with `run_id`,
  assert the booking exists by reading it back from the provider API.
- A yield fixture cancels every booking created in the test via the provider's cancel API after `yield`; a cancel
  failure is logged as WARNING and never raised.
- Slot-taken race: booking the same slot twice ⇒ second result is the slot-taken Result error, no exception.

## Task 4 — Missed call → WhatsApp follow-up flow
Scenarios: `20-acceptance/AC-004-missed-call-flow.md`
- Tenant `contact_mode: whatsapp_followup`, `whatsapp.provider: meta_cloud`, Cal.com calendar (skip via Task 3 probe).
- Signed `POST /v1/webhooks/twilio/dial-status` with `DialCallStatus=no-answer`, `From=E2E_RECIPIENT_PHONE` ⇒ 200 and the
  Meta API accepted the template message (recorded message id non-empty).
- Signed Meta webhook simulations of the button tap, list pick and "Sí" ⇒ a booking exists in Cal.com (cancelled in
  teardown); "No" ⇒ the slot list is re-sent (second outbound list message id).
- Same dial-status replayed ⇒ no second template message.
- Tampered Twilio and Meta signatures ⇒ 403 and 401 respectively (current app contract).

## Task 5 — Inbound WhatsApp Cita / Reserva / Otro
Scenarios: `20-acceptance/AC-005-inbound-whatsapp.md`
- Signed inbound text ⇒ outbound buttons message accepted by Meta.
- "Cita" ⇒ list → "Sí" ⇒ booking in Calendly (cancelled in teardown). "Reserva" ⇒ same list path.
- "Otro" ⇒ handoff text sent once; a following customer text within `quiet_hours` produces no outbound message.

## Task 6 — Admin page against the live server
Scenarios: `20-acceptance/AC-006-admin-page.md`
- Uses `live_server` (Task 1); test generates its own session secret and Argon2id hash (no credential required, no skip).
- Login with the right password ⇒ session cookie set and settings page 200; wrong password ⇒ no cookie.
- Saving `slots.max_options` = 4 rewrites the tmp tenant YAML (value 4 read back) and the page shows the restart notice.

## Task 7 — Voice call with real providers and spec-011 limitations
Scenarios: `20-acceptance/AC-007-voice-call.md`
- The existing spec-011 smoke tests (`test_s011_ac_011_32..34`) run in the scheduled workflow (Task 8) — that is the
  live validation of Deepgram and Google; Task 7 does not duplicate them.
- Live call: requires `RECEPTIONIST_TELEPHONY_ACCOUNT_SID`, `RECEPTIONIST_TELEPHONY_AUTH_TOKEN`, `RECEPTIONIST_STT_API_KEY`,
  `RECEPTIONIST_TTS_CREDENTIALS`, `RECEPTIONIST_LLM_API_KEY`, `E2E_TELEPHONY_FROM_NUMBER`, `E2E_VOICE_NUMBER`,
  `E2E_PUBLIC_BASE_URL`. Places a Twilio call from `E2E_TELEPHONY_FROM_NUMBER` to `E2E_VOICE_NUMBER` with inline TwiML
  that says a Spanish booking request; the app runs in `live_server` with
  `RECEPTIONIST_VOICE_MEDIA_STREAM_URL=wss://<E2E_PUBLIC_BASE_URL host>/v1/voice/media-stream`.
- Assertions: the WS handshake signature check accepted the real Twilio request (validates the "signature unverified
  live" limitation); at least one transcription and one TTS audio frame were produced; usage minutes > 0 recorded for the
  tenant; the Twilio call reaches status `completed` within 120 s (polled, not slept).
- Barge-in-while-thinking limitation: in-process real-provider test sends a second utterance before the first bot audio;
  asserts the call completes without error and the second utterance is transcribed; the test docstring and the wiki
  voice page state the limitation (no `clear` is sent while the LLM is thinking).

## Task 8 — Scheduled E2E workflow
Scenarios: `20-acceptance/AC-008-e2e-ci.md`
- `.github/workflows/ci-e2e.yml` derived from `.standards/ci/templates/child-ci-python-e2e.yml`: triggers only `schedule`
  (weekly) and `workflow_dispatch`; no `pull_request`/`pull_request_target`; `permissions: contents: read`; every `uses:`
  pinned to a 40-hex SHA with version comment; concurrency group without cancel-in-progress.
- Every env var from the contract above mapped from `secrets.<NAME>` in the job `env:`; no secret interpolated in a
  `run:` body.
- First step checks whether any app secret is set; if none, it writes a notice to `$GITHUB_STEP_SUMMARY` and later steps
  are skipped (job result success).
- `E2E_REQUIRED` comes from `vars.E2E_REQUIRED` (repository variable, default unset ⇒ skips allowed).
- Runs `uv run pytest -m e2e tests/e2e --junitxml=reports/e2e-junit.xml`; uploads `reports/` on failure and always uploads
  `reports/e2e-provider-access.txt` when present.

## Task 9 — Wiki sources in Spanish
Scenarios: `20-acceptance/AC-009-wiki-sources.md`
- `docs/wiki/` contains: `Home.md`, `_Sidebar.md`, `Flujo-llamada-perdida-WhatsApp.md`, `Flujo-WhatsApp-entrante.md`,
  `Flujo-reserva-calendario.md`, `Flujo-llamada-de-voz-IA.md`, `Pagina-de-administracion.md`, `Configuracion-tenant.md`,
  `Puesta-en-marcha.md`, `Operaciones-y-pruebas-E2E.md`.
- Each `Flujo-*.md` has at least one ` ```mermaid ` block whose first line is `sequenceDiagram`.
- `Configuracion-tenant.md` lists every top-level key of `config/tenants/example.yml`.
- `Operaciones-y-pruebas-E2E.md` lists every env var of the contract above, how to run `uv run pytest -m e2e`, and the
  three spec-011 limitations plus the Cal.com free-tier status.
- `Flujo-llamada-de-voz-IA.md` states the barge-in-while-thinking limitation.
- All `[...](...)` links between wiki pages resolve to files in `docs/wiki/`.
- A default-suite test `tests/unit/test_s008_wiki.py` checks the above mechanically.

## Task 10 — Wiki publication script
Scenarios: `20-acceptance/AC-010-wiki-publish.md`
- `scripts/publish_wiki.sh`: clones `<origin>.wiki.git` into a temp dir, copies `docs/wiki/*.md`, shows `git status`/diff;
  pushes only with `--push`; without `--push` exits 0 having pushed nothing.
- With `--push` and no usable credential (neither `WIKI_PUSH_TOKEN` set nor an SSH remote) ⇒ exits non-zero with a message
  naming `WIKI_PUSH_TOKEN`; never prompts.
- Token passed via env / git credential helper, never in argv or printed.
- Documented in `docs/wiki/Operaciones-y-pruebas-E2E.md` and `README.md`. No workflow auto-publishes.

## Open questions
None blocking. Recorded assumptions: env naming for the two calendar keys (above); `E2E_REQUIRED` via repository variable;
live voice call needs a public tunnel (`E2E_PUBLIC_BASE_URL`), otherwise skipped.
