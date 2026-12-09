#!/usr/bin/env bash
# Replaces the current database with the contents of a dump made by backup.sh.
# Destructive: requires CONFIRM_RESTORE=yes.
set -euo pipefail

dump="${1:?usage: CONFIRM_RESTORE=yes scripts/restore.sh backups/telemetry-<stamp>.dump}"
[ "${CONFIRM_RESTORE:-}" = "yes" ] || { echo "Restore drops the current database. Re-run with CONFIRM_RESTORE=yes" >&2; exit 1; }
[ -f "$dump" ] || { echo "No such file: $dump" >&2; exit 1; }

cd "$(dirname "$0")/.."
COMPOSE=(docker compose -f "${COMPOSE_FILE:-compose.prod.yml}")

"${COMPOSE[@]}" stop api
"${COMPOSE[@]}" exec -T db sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d postgres -c "DROP DATABASE IF EXISTS \"$POSTGRES_DB\"" -c "CREATE DATABASE \"$POSTGRES_DB\""'
"${COMPOSE[@]}" exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner --exit-on-error' < "$dump"
"${COMPOSE[@]}" up -d --wait api

echo "Restored from $dump"
