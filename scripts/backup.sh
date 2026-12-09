#!/usr/bin/env bash
# Creates a PostgreSQL custom-format dump in ./backups and deletes dumps older than RETAIN_DAYS.
set -euo pipefail

cd "$(dirname "$0")/.."
COMPOSE=(docker compose -f "${COMPOSE_FILE:-compose.prod.yml}")
BACKUP_DIR="${BACKUP_DIR:-backups}"
RETAIN_DAYS="${RETAIN_DAYS:-14}"

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"

out="$BACKUP_DIR/telemetry-$(date +%Y%m%d-%H%M%S).dump"
tmp="$out.tmp"
trap 'rm -f "$tmp"' EXIT

"${COMPOSE[@]}" exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$tmp"

# Check that the archive can be read before keeping it.
"${COMPOSE[@]}" exec -T db pg_restore --list < "$tmp" > /dev/null

mv "$tmp" "$out"
chmod 600 "$out"
find "$BACKUP_DIR" -name 'telemetry-*.dump' -mtime +"$RETAIN_DAYS" -delete

echo "Backup written: $out"
