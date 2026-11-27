# 009 — Deployment: Docker on a VPS

## Why
The repo has no Dockerfile and no deploy workflow. To serve real tenants we need a
reproducible production deployment.

## What
- Multi-stage `Dockerfile` for the FastAPI app (non-root user, HEALTHCHECK on `/health`).
- Deploy to a single VPS with Kamal (default per .standards/docs/DEPLOYMENT.md), TLS via Let's Encrypt.
- Tenant YAML directory mounted as a volume (real tenant files never baked into the image);
  secrets via env (KAMAL_ENV_* / CI secrets), never committed.
- SQLite file on a persistent volume, with a daily backup.
- CI: build and push image to GHCR on merge to main, then deploy; skip deploy gracefully when secrets are absent.
- Public HTTPS endpoints for Retell/Vapi, Twilio and Meta webhooks.
- Runbook: first deploy, adding a tenant (drop YAML + env, restart), rollback.

## Decisions (human, 2026-11-25 "todo ok")
- Backups: Hetzner server backups (7 copies) + daily off-site SQLite backup (Backblaze B2 or Hetzner Storage Box),
  retain 30 daily copies; restore procedure in runbook and tested.

## Decisions (human, 2026-11-27, after specs 003–007, 010, 011 merged)
- Principle (applies to everything in this spec): `.env`/secrets and tenant YAML must be configurable and never hardcoded
  to a provider. Deployment config (Kamal secrets, CI secrets, runbook, .env.example) uses the role-based, vendor-neutral
  `RECEPTIONIST_*` names already in app/core/config.py and config/tenants/example.yml (see docs/operations/puesta-en-marcha.md
  "Variables de entorno" and docs/adr/0003). The secret list deployed is derived from those, not a vendor-named list.
  Hosting/backup/registry targets are configuration (e.g. BACKUP_REMOTE, deploy host), not hardcoded vendors.
- Real-time voice (spec 011) runs in the same app: the public endpoint must support WebSocket upgrade for
  `/v1/voice/media-stream` through the Kamal proxy (wss), and long-lived connections must not be cut by proxy timeouts.
- Python runtime from .python-version (3.12); floor 3.11 (ADR 0002).
