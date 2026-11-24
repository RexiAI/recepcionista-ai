# receptionist-ai — bilingual demo receptionist backend
#
# Python 3.10+, FastAPI per `.standards/language-specific/python/SKILL.md`.
# Conformance tier: mvp.
#
# Every external vendor sits behind an adapter protocol:
#
#   VoicePlatform   RetellVoicePlatform (concrete), VapiVoicePlatform (stub that
#                   normalizes payloads but is not wired for live traffic)
#   CalendarGateway InMemoryCalendarGateway today; a Google Calendar adapter
#                   implements the same port
#   SmsGateway      InMemorySmsGateway today; a Twilio adapter implements the
#                   same port
#
# Business logic (`app/services/`, `app/domain/`) imports none of them directly —
# only the protocols in `app/domain/ports.py`. No test touches the network.
#
# ## Run
#
#     uv sync --dev
#     cp .env.example .env          # fill in the placeholders
#     uv run uvicorn app.main:app --reload
#
# ## Check
#
#     uv run pytest                                  # full suite (unit + acceptance)
#     uv run pytest tests/unit --cov=app             # CI's unit job + coverage
#     uv run ruff check . && uv run ruff format --check .
#     uv run mypy --strict app
#     uv run bandit -r app/
#
# ## Surfaces
#
#     GET  /                                  liveness ping
#     GET  /health                            deep check (database)
#     POST /v1/calls/{call_id}/outcome        classify + book + notify the owner
#     POST /v1/webhooks/voice/{vendor}/end-of-call
#                                             HMAC-authenticated voice webhook
#     GET  /v1/reports/cost                   demo cost report
#     uv run python -m app.cli report         the same numbers, from the CLI
#
# The disclosure text the backend owns (the voice-platform agent prompt lives in
# the vendor console) is `app.domain.disclosure.call_disclosure`.
