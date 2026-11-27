# Deploy runbook — Docker on a VPS with Kamal

One VPS runs the app as a container behind the Kamal proxy (TLS via Let's Encrypt). Every hosting,
registry and backup choice is a configuration value: nothing provider-specific is written in the repo.
Environment variables are documented in `docs/operations/puesta-en-marcha.md` §Variables de entorno
(link: [Variables de entorno](../operations/puesta-en-marcha.md#variables-de-entorno)).

## Variables by role

| Role | Variable | Where it lives |
|---|---|---|
| VPS address | `DEPLOY_HOST` | CI secret / operator shell |
| SSH private key for the deploy user | `DEPLOY_SSH_KEY` | CI secret / operator shell |
| Public domain of the app | `APP_DOMAIN` | CI secret / operator shell |
| Container registry host | `REGISTRY_HOST` | CI secret |
| Registry user and token | `REGISTRY_USER`, `REGISTRY_TOKEN` | CI secret |
| Image path in the registry | `IMAGE_NAME` | derived in CI from the repository name |
| Off-site backup (rclone remote name) | `BACKUP_REMOTE` | host environment |
| Backup path prefix and retention | `BACKUP_PATH`, `BACKUP_RETAIN` | host environment (defaults `recepcionista/db`, 30) |
| Platform secrets and per-tenant secrets | `RECEPTIONIST_*` and the names a tenant's `*_env` keys hold | CI secrets, listed by `scripts/deploy_secrets.py` |

## First deploy

1. Provision a VPS (Ubuntu 22.04+) with SSH access and point `APP_DOMAIN` DNS at it.
2. On the host create the data directories: `/srv/recepcionista/tenants` and `/srv/recepcionista/db`
   (the container user has UID 10001, so `chown 10001 /srv/recepcionista/db`).
3. Copy the tenant YAML files to `/srv/recepcionista/tenants/` (see "Adding a tenant").
4. In the repository settings add the role secrets above plus every name printed by
   `uv run python scripts/deploy_secrets.py`. Until all of `DEPLOY_HOST`, `DEPLOY_SSH_KEY`,
   `APP_DOMAIN`, `REGISTRY_HOST` and `REGISTRY_TOKEN` exist, CI logs
   "deploy skipped: secrets not configured" and stays green.
5. From a workstation with the same variables exported run `kamal setup` once (installs Docker and the
   proxy on the host), or push to `main` and let `.github/workflows/deploy.yml` run `kamal deploy`.
6. Verify: `scripts/smoke-deploy.sh https://$APP_DOMAIN`.

## Adding a tenant

No image rebuild is needed: tenants are files on the host, mounted read-only into the container.

1. Copy the tenant YAML to `/srv/recepcionista/tenants/` on the VPS.
2. Run `uv run python scripts/deploy_secrets.py --tenants-dir <dir with the new file>` to list the env
   names the tenant now requires (it fails, naming file and key, on an invalid `*_env` value).
3. Add each new name as a CI secret, as a `NAME=$NAME` line in `.kamal/secrets` and in the deploy step's
   `env:` block of `.github/workflows/deploy.yml`.
4. Run `kamal deploy` (or `kamal app boot` to restart the container with the new files and secrets).

## Rollback

`kamal rollback <version>` where `<version>` is a previous commit SHA (`kamal app containers` lists the
available ones). Images are tagged with the commit SHA, so the old container is still on the host.

## Backups and restore

`scripts/backup-sqlite.sh` runs once a day from the host's cron (an `rclone` remote must be configured,
see "Server backups"): it takes a consistent `sqlite3 .backup` snapshot, gzips it as
`app-YYYY-MM-DD.db.gz`, uploads it to `$BACKUP_REMOTE` under `$BACKUP_PATH` and keeps the 30 newest
copies (`BACKUP_RETAIN`).

```
15 3 * * * RECEPTIONIST_DATABASE_URL=sqlite:////srv/recepcionista/db/app.db BACKUP_REMOTE=<remote> /opt/recepcionista/scripts/backup-sqlite.sh
```

Restore (stop the app first): `scripts/restore-sqlite.sh 2026-11-25` downloads that day's copy, checks
`PRAGMA integrity_check` returns `ok` and only then replaces the database file; a corrupt copy leaves the
live file untouched. Start the app again and run the smoke script.

Test restore log (add a line after every rehearsal):

- Test restore 2026-11-27: rehearsal against a temporary SQLite file and a local stand-in remote
  (the automated acceptance suite) — result ok. First run on the real VPS: pending.

## Server backups

Enable the hosting provider's server backups with 7 retained copies — a manual step in the provider's
console (Hetzner is the current choice; the repo does not depend on it). The off-site database backup is a
separate, second layer.

Create the off-site remote on the host with `rclone config`, naming it exactly as `BACKUP_REMOTE`, then check
it with `rclone lsf <remote>:`.

## WebSocket / voice

The Twilio media stream is `wss://$APP_DOMAIN/v1/voice/media-stream`, served by the same app process.
The Kamal proxy forwards the `Upgrade: websocket` request and `config/deploy.yml` sets
`proxy.response_timeout: 3600` so a live call is never cut by the proxy; `drain_timeout: 30` lets
in-flight calls finish before the old container stops during a deploy. Calls longer than one hour are out
of scope until a maximum call length is specified. `RECEPTIONIST_VOICE_MEDIA_STREAM_URL` and
`RECEPTIONIST_PUBLIC_BASE_URL` are derived from `APP_DOMAIN`. The app binds no host port, so the future
self-hosted voice service can share the VPS behind the same proxy.
