# receptionist-ai

Bilingual (English / Spanish) demo receptionist backend: takes the end-of-call
event from a voice platform, classifies urgency, books a slot, texts the owner,
and reports call cost.

- **Stack:** Python 3.11+, FastAPI — see `.standards/language-specific/python/SKILL.md`
- **Conformance tier: mvp**

## Architecture

Every external vendor sits behind an adapter protocol defined in
`app/domain/ports.py`. Business logic (`app/services/`, `app/domain/`) imports
only those protocols, never a vendor SDK, and no test touches the network.

| Port | Implementations |
|---|---|
| `VoicePlatform` | `InMemoryVoicePlatform` (vendor-neutral payload); a self-hosted voice provider is added by a later spec |
| `MessagingGateway` | `InMemoryMessagingGateway` (WhatsApp-style text/buttons/list/template) |
| `CalendarGateway` | `InMemoryCalendarGateway`, `CalcomCalendarGateway`, `CalendlyCalendarGateway` |
| `SmsGateway` | `InMemorySmsGateway`; a Twilio adapter implements the same port |

The caller disclosure text owned by the backend is
`app.domain.disclosure.call_disclosure`. The voice agent's prompt itself lives
in the vendor console.

## Tenant configuration

Each customer is one YAML file in `config/tenants/` (override the directory with
`RECEPTIONIST_TENANTS_DIR`). Files are loaded once at startup; an invalid file
stops the app from starting. `config/tenants/example.yml` documents every key;
`config/tenants/default.yml` holds placeholder values. Real tenant files are
gitignored. Secrets are referenced by env var name (`*_env` keys), never inline.

**Removed env keys** (now per-tenant YAML): `RECEPTIONIST_OWNER_PHONE`,
`RECEPTIONIST_SLOT_LENGTH_MINUTES`, `RECEPTIONIST_BOOKING_HORIZON_DAYS`,
`RECEPTIONIST_CALENDAR_TIMEZONE`. Global settings (`RECEPTIONIST_DATABASE_URL`,
`RECEPTIONIST_WEBHOOK_SECRET`) stay in the environment.

## Calendar providers

Supported: **Cal.com** (API v2) and **Calendly** (API v2), selected per tenant with
`calendar.provider`; **Booksy is unsupported** (the schema rejects it). Provider access
findings and the recorded error shapes are in `docs/research/calendar-provider-access.md`.

- Each staff entry names its own `event_type_id`; slots are listed and booked per staff member.
- Customer emails are synthetic: the attendee is `<digits>@<booking_email_domain>` (the
  E.164 phone without `+`). The real phone goes in Cal.com booking notes only and is
  never sent to Calendly (Calendly would text it). Confirmations go to the customer via
  WhatsApp, never by email.
- Calendly Free allows one event type, so multi-staff tenants need a paid Calendly plan.
- A booking made by a voice turn whose confirmation was never spoken is cancelled through
  the provider's cancel endpoint when that turn was abandoned before the confirmation was
  spoken; a failed cancel is logged and recorded in the conversation, never raised to the
  call. Cancellation needs no new environment variable and no new YAML key: it reuses the
  tenant's `calendar.api_key_env` secret.

## Getting started

```bash
uv sync --dev
cp .env.example .env   # fill in the placeholders
uv run uvicorn app.main:app --reload
```

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/` | Liveness ping |
| `GET` | `/health` | Deep health check (database) |
| `POST` | `/v1/calls/{call_id}/outcome` | Classify urgency, book, notify the owner |
| `POST` | `/v1/webhooks/voice/{vendor}/end-of-call` | HMAC-authenticated voice-platform webhook |
| `GET` | `/v1/reports/cost` | Demo cost report |

The cost report is also available from the CLI:

```bash
uv run python -m app.cli report
```

## E2E tests and wiki

Real-sandbox E2E tests (`tests/e2e/`, marker `e2e`) are excluded from `uv run pytest`; run them with
`uv run pytest -m e2e tests/e2e`. A missing credential skips the test with `missing env var(s): <NAME>`.
The Spanish wiki sources live in `docs/wiki/`; publish them with `scripts/publish_wiki.sh`
(dry run by default, `--push` plus `WIKI_PUSH_TOKEN` to publish). See
`docs/wiki/Operaciones-y-pruebas-E2E.md`.

## Checks

```bash
uv run pytest                                      # full suite (unit + acceptance)
uv run pytest tests/unit --cov=app                 # CI unit job with coverage
uv run ruff check . && uv run ruff format --check .
uv run mypy --strict app
uv run bandit -r app/
```
