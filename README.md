# receptionist-ai

Bilingual (English / Spanish) demo receptionist backend: takes the end-of-call
event from a voice platform, classifies urgency, books a slot, texts the owner,
and reports call cost.

- **Stack:** Python 3.10+, FastAPI — see `.standards/language-specific/python/SKILL.md`
- **Conformance tier: mvp**

## Architecture

Every external vendor sits behind an adapter protocol defined in
`app/domain/ports.py`. Business logic (`app/services/`, `app/domain/`) imports
only those protocols, never a vendor SDK, and no test touches the network.

| Port | Implementations |
|---|---|
| `VoicePlatform` | `InMemoryVoicePlatform` (vendor-neutral payload); a self-hosted voice provider is added by a later spec |
| `MessagingGateway` | `InMemoryMessagingGateway` (WhatsApp-style text/buttons/list/template) |
| `CalendarGateway` | `InMemoryCalendarGateway`; a Google Calendar adapter implements the same port |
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

## Checks

```bash
uv run pytest                                      # full suite (unit + acceptance)
uv run pytest tests/unit --cov=app                 # CI unit job with coverage
uv run ruff check . && uv run ruff format --check .
uv run mypy --strict app
uv run bandit -r app/
```
