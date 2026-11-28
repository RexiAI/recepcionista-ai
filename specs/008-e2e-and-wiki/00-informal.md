# 008 — E2E against real sandboxes + GitHub Wiki of customer flows

> Updated 2026-11-28 to match merged code (specs 003–007, 009–012). Original ask kept below the update.

## State of the code this spec builds on
- pytest marker `e2e` is registered and excluded by default (`pyproject.toml` addopts `-m 'not e2e'`);
  `tests/e2e/` already holds spec-011 real-provider voice smoke tests (`test_s011_real_providers.py`) and
  `tests/e2e/support.py` with `require_env(*names)` (skips naming missing vars; no `E2E_REQUIRED` handling yet).
- Env names are role-based (ADR 0003, spec 012): `RECEPTIONIST_TELEPHONY_ACCOUNT_SID`, `RECEPTIONIST_TELEPHONY_AUTH_TOKEN`,
  `RECEPTIONIST_STT_API_KEY`, `RECEPTIONIST_TTS_CREDENTIALS`, `RECEPTIONIST_LLM_API_KEY`,
  `RECEPTIONIST_MESSAGING_APP_SECRET`, `RECEPTIONIST_MESSAGING_VERIFY_TOKEN`, `RECEPTIONIST_ADMIN_SESSION_SECRET`,
  `RECEPTIONIST_WEBHOOK_SECRET`; tenant YAML names per-tenant secrets via `*_env` keys.
- Routes: `POST /v1/webhooks/twilio/voice`, `POST /v1/webhooks/twilio/dial-status` (missed call, spec 006),
  `GET|POST /v1/webhooks/meta` (WhatsApp, X-Hub-Signature-256, spec 007), WS media stream (spec 011),
  `/v1/admin/<tenant>` login/settings/preview (spec 005), `/v1/inbox/<token>` (spec 007), `GET /health`.
- Calendar adapters: Cal.com v2 and Calendly v2 (spec 004); no cancel operation in the app.
  Cal.com cloud-free API access is still unverified (docs/operations/puesta-en-marcha.md §4.4).
- Spec-011 known limitations to validate here: no barge-in while the LLM is thinking; Twilio Media Streams
  signature scheme unverified live; Deepgram and Google never run live.
- CI: `.github/workflows/ci-python.yml` never runs `e2e`. Template: `.standards/ci/templates/child-ci-python-e2e.yml`.
  Standard: `.standards/language-specific/python/TESTING.md §E2E`.
- Operator docs (Spanish): `docs/operations/{casos-de-uso,datos-del-cliente,puesta-en-marcha}.md`, `docs/runbooks/deploy.md`.

## What (human, 2026-11-28 "ok to all, continue")
- Real-sandbox E2E, one per customer flow: missed call → WhatsApp follow-up; inbound WhatsApp Cita/Reserva/Otro;
  Cal.com and Calendly booking; admin page; voice call (Twilio + Deepgram + Google TTS + DeepSeek).
- Credentials only from env, role-based names (`RECEPTIONIST_*` for app secrets, `E2E_*` for test-only values such as
  `E2E_RECIPIENT_PHONE`). Each test skips with a reason naming the missing var. The user's phone number never appears
  in the repo.
- Yield-fixture cleanup (cancel bookings), signed webhook simulation, readiness polling.
- Cover the spec-011 voice limitations and a Cal.com free-tier API access check that skips and records when not allowed.
- Scheduled CI workflow from the template: SHA-pinned, secrets via env, skips cleanly without secrets.
- GitHub wiki: sources in `docs/wiki/` in Spanish, one Mermaid diagram per customer flow, setup/operations pages;
  publication documented (script), never auto-push without credentials.
- Scenario IDs `AC-008-NN`; tests prefixed `test_s008_`.

## Original ask (pre-merge)
- E2E suite running against real sandboxes: Meta WhatsApp Cloud API test number,
  Cal.com (self-hosted or cloud free), Calendly (if API allows on available plan).
  Credentials from CI secrets / gitignored env; suite skips with reason when absent.
- Scenarios: missed call → WhatsApp → slot → Sí → booking exists in provider;
  inbound WhatsApp Cita → booking; Otro → bot silent; slot taken race; No → re-offer;
  AI voice tenant booking (existing flow) via factory config.
- GitHub Wiki: one page per customer flow with Mermaid sequence diagrams, plus
  configuration reference (YAML keys, providers, display formats) and admin page guide.
  Wiki sources versioned in `docs/wiki/` and published to the GitHub wiki.
