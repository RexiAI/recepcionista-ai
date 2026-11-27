# AC-006: Runbook

## AC-006-01 — Required sections present
Given docs/runbooks/deploy.md
When its headings are read
Then it has "First deploy", "Adding a tenant", "Rollback", "Backups and restore", "Server backups", "WebSocket / voice"

## AC-006-02 — Adding a tenant needs no rebuild
Given the "Adding a tenant" section
When read
Then it names /srv/recepcionista/tenants/, scripts/deploy_secrets.py, and a deploy/boot command, and contains no `docker build`

## AC-006-03 — Rollback command
Given the "Rollback" section
When read
Then it contains `kamal rollback`

## AC-006-04 — Restore tested and recorded
Given the "Backups and restore" section
When read
Then it references restore-sqlite.sh, the daily schedule mechanism, 30-copy retention, and a dated test-restore entry with result

## AC-006-05 — Provider backups
Given the "Server backups" section
When read
Then it states 7 retained server backups enabled via the hosting provider console, and rclone setup of the BACKUP_REMOTE remote

## AC-009-16 — Variables documented by role
Given docs/runbooks/deploy.md
When its env var names are extracted
Then each is RECEPTIONIST_* or a role-named deploy variable, and the doc links docs/operations/puesta-en-marcha.md §Variables de entorno
