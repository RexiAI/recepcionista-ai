# ADR 0002 — Raise Python floor to 3.11 and re-resolve dependencies

## Status

Accepted (spec 011, 2026-11-27)

## Context

`pipecat-ai` 1.17.0 requires Python ≥ 3.11. CI and runtime already use 3.12 via
`.python-version`, but `pyproject.toml` declared a lower floor, so `uv` could not resolve.

## Decision

Set `requires-python = ">=3.11"` in `pyproject.toml`. Accept the re-resolution recorded in
`uv.lock`: fastapi 0.165.0, starlette 1.10.0, sqlmodel 0.0.50, sqlalchemy 2.1.9,
pydantic-settings 2.16.3, pipecat-ai 1.17.0.

Ruff `target-version` stays `py310` for now (follow-up: raise to `py311` in a separate change so
lint autofixes do not mix with feature work).

### Alternatives Considered

| Alternative | Pros | Cons |
|-------------|------|------|
| Keep 3.10, run pipecat in a separate service | No core upgrade | Second deployable, IPC, no benefit since runtime is already 3.12 |
| Pin older pipecat supporting 3.10 | Smaller diff | Loses DeepSeek service / Twilio serializer fixes; unsupported |

## Consequences

Risks: starlette 1.x and sqlalchemy 2.1 are major/minor jumps — behavior changes in routing,
`TestClient`, and session APIs are covered only by the existing test suite. Deployments on
Python 3.10 hosts break (breaking change listed in `docs/operations/puesta-en-marcha.md`).
Lint rules may under-report 3.11 idioms until ruff target is raised.

## Compliance

`uv lock --check` / `uv sync --locked` in CI; full test suite on 3.12.

## Notes

- 2026-11-27: Decision recorded. Sources: `pyproject.toml`, `uv.lock`, `.python-version`.
