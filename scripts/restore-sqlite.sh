#!/usr/bin/env bash
# Restore the SQLite database from an off-site copy: restore-sqlite.sh YYYY-MM-DD
# Downloads app-<date>.db.gz, checks PRAGMA integrity_check = ok, and only then replaces the DB.
# Stop the app first; this replaces the live file. Same environment as backup-sqlite.sh
# (RECEPTIONIST_DATABASE_URL, BACKUP_REMOTE, BACKUP_PATH).
set -euo pipefail

fail() {
  echo "restore-sqlite: $*" >&2
  exit 1
}

date_stamp="${1:-}"
[[ "$date_stamp" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || fail "usage: restore-sqlite.sh YYYY-MM-DD"
: "${BACKUP_REMOTE:?BACKUP_REMOTE is not set (name of the rclone remote)}"
remote="${BACKUP_REMOTE%:}"
prefix="${BACKUP_PATH:-recepcionista/db}"
database_url="${RECEPTIONIST_DATABASE_URL:-}"
[[ "$database_url" == sqlite:///* ]] || fail "RECEPTIONIST_DATABASE_URL must be a sqlite:/// URL"
db_file="${database_url#sqlite:///}"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

name="app-${date_stamp}.db.gz"
rclone copyto "${remote}:${prefix}/${name}" "$work/$name" || fail "cannot download ${name}"
gunzip -c "$work/$name" > "$work/restored.db" || fail "${name} is not a valid gzip file"
verdict="$(sqlite3 "$work/restored.db" "PRAGMA integrity_check;" 2>&1)" || verdict="error"
[ "$verdict" = "ok" ] || fail "integrity check failed for ${name}; database left unchanged"

staged="${db_file}.restore.$$"
cp "$work/restored.db" "$staged"
mv "$staged" "$db_file"
echo "restore-sqlite: restored ${db_file} from ${name}"
