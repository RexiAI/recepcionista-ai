#!/usr/bin/env bash
# Daily off-site SQLite backup: consistent snapshot -> gzip -> rclone upload -> retention.
#
# Environment:
#   RECEPTIONIST_DATABASE_URL  sqlite:///<path> of the live database (required)
#   BACKUP_REMOTE              name of an rclone remote configured on this host (required)
#   BACKUP_PATH                path prefix on the remote (default recepcionista/db)
#   BACKUP_RETAIN              how many newest copies to keep, integer >= 1 (default 30)
#   BACKUP_DATE                YYYY-MM-DD name override for the copy (default: today, UTC)
set -euo pipefail

fail() {
  echo "backup-sqlite: $*" >&2
  exit 1
}

: "${BACKUP_REMOTE:?BACKUP_REMOTE is not set (name of the rclone remote)}"
remote="${BACKUP_REMOTE%:}"
prefix="${BACKUP_PATH:-recepcionista/db}"
retain="${BACKUP_RETAIN-30}"
date_stamp="${BACKUP_DATE:-$(date -u +%F)}"
database_url="${RECEPTIONIST_DATABASE_URL:-}"

[[ "$retain" =~ ^[1-9][0-9]*$ ]] || fail "BACKUP_RETAIN must be an integer >= 1 (got '$retain')"
[[ "$date_stamp" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || fail "BACKUP_DATE must be YYYY-MM-DD"
[[ "$database_url" == sqlite:///* ]] || fail "RECEPTIONIST_DATABASE_URL must be a sqlite:/// URL"
db_file="${database_url#sqlite:///}"
[ -f "$db_file" ] || fail "database file not found: $db_file"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

name="app-${date_stamp}.db.gz"
sqlite3 "$db_file" ".backup '$work/snapshot.db'"
gzip -c "$work/snapshot.db" > "$work/$name"
rclone copyto "$work/$name" "${remote}:${prefix}/${name}" || fail "upload to ${remote} failed"

mapfile -t copies < <(rclone lsf "${remote}:${prefix}" | grep -E '^app-[0-9]{4}-[0-9]{2}-[0-9]{2}\.db\.gz$' | sort || true)
excess=$((${#copies[@]} - retain))
for ((i = 0; i < excess; i++)); do
  rclone deletefile "${remote}:${prefix}/${copies[i]}"
done
echo "backup-sqlite: uploaded ${name}, keeping the ${retain} newest"
