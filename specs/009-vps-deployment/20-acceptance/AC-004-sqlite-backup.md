# AC-004: Daily off-site SQLite backup

## AC-004-01 — Consistent snapshot uploaded with dated name
Given RECEPTIONIST_DATABASE_URL pointing to a DB file with one row, BACKUP_REMOTE set to a local rclone remote, date 2026-11-25 UTC
When scripts/backup-sqlite.sh runs
Then the remote under BACKUP_PATH contains app-2026-11-25.db.gz which decompresses to a DB containing that row

## AC-004-02 — Retention keeps 30 newest
Given the remote holds 30 files app-2026-10-26..app-2026-11-24.db.gz
When the backup runs on 2026-11-25
Then 30 files remain and app-2026-10-26.db.gz is gone

## AC-004-03 — Fewer than 30 copies: nothing deleted
Given the remote holds 3 backup files
When the backup runs
Then 4 files remain

## AC-004-04 — Missing DB fails
Given the DB file does not exist
When the backup runs
Then it exits non-zero and nothing is uploaded

## AC-004-05 — BACKUP_REMOTE unset fails
Given BACKUP_REMOTE is unset
When the backup runs
Then it exits non-zero naming BACKUP_REMOTE

## AC-004-06 — Upload failure fails and cleans up
Given the remote is unreachable
When the backup runs
Then it exits non-zero, no retention deletion happens and no local temp snapshot remains

## AC-004-07 — Restore verifies before replacing
Given the remote holds app-2026-11-25.db.gz
When scripts/restore-sqlite.sh 2026-11-25 runs
Then integrity_check returns "ok" and the DB file equals the backup contents

## AC-004-08 — Corrupt backup not restored
Given app-2026-11-25.db.gz contains a corrupt DB
When restore runs
Then it exits non-zero and the existing DB file is unchanged

## AC-009-09 — Retention configurable
Given BACKUP_RETAIN=5 and the remote holds 5 backup files
When the backup runs
Then 5 files remain and the oldest is gone

## AC-009-10 — Invalid retention refused
Given BACKUP_RETAIN=0
When the backup runs
Then it exits non-zero naming BACKUP_RETAIN and nothing is uploaded

## AC-009-11 — Backup scripts are provider-neutral
Given scripts/backup-sqlite.sh and scripts/restore-sqlite.sh
When scanned for vendor tokens
Then none is found
