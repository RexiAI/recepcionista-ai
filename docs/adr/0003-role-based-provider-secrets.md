# ADR 0003 — Vendor-neutral, role-based secrets and provider registries

## Status

Accepted (spec 011, 2026-11-27)

## Context

Secrets were named after vendors (the former Twilio-specific auth-token variable), so swapping a vendor meant
renaming env vars and touching code. The voice pipeline adds STT, TTS and LLM providers that are
expected to change (cost/latency, `docs/research/voz-ia-self-hosted.md`).

## Decision

Name secrets by **role**, not vendor:
`RECEPTIONIST_STT_API_KEY`, `RECEPTIONIST_TTS_CREDENTIALS`, `RECEPTIONIST_LLM_API_KEY`,
`RECEPTIONIST_TELEPHONY_ACCOUNT_SID`, `RECEPTIONIST_TELEPHONY_AUTH_TOKEN`.
Tenant YAML (`voice.selfhosted.*`, see `config/tenants/example.yml`) holds `provider:` plus the
*name* of the env var (`*_env`), never the value. Each role has a registry mapping a provider
id to its adapter; swapping a provider is a YAML change. The former Twilio-specific error code is renamed to `TELEPHONY_NOT_CONFIGURED`.

### Alternatives Considered

| Alternative | Pros | Cons |
|-------------|------|------|
| Vendor-named vars | Obvious mapping | Rename on every swap; breaking change each time |
| Secrets inline in YAML | Simple | Violates `.standards/docs/SECURITY.md` §Secrets Management |

## Consequences

One-time breaking rename for operators. Adding a provider = new registry entry + adapter.

## Compliance

PR review; config loader rejects unknown providers at startup.

## Notes

- 2026-11-27: Decision recorded.
