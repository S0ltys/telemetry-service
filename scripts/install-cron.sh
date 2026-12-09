#!/usr/bin/env bash
# Installs the daily backup job (03:00) in the current user's crontab.
# Idempotent: running it again replaces the same line instead of adding a second one.
set -euo pipefail

cd "$(dirname "$0")/.."
marker="# telemetry-service daily backup"
line="0 3 * * * cd $PWD && scripts/backup.sh >> backup.log 2>&1 $marker"

existing="$(crontab -l 2>/dev/null || true)"
kept="$(printf '%s\n' "$existing" | grep -vF "$marker" || true)"
printf '%s\n%s\n' "$kept" "$line" | sed '/^$/d' | crontab -

echo "installed: $line"
echo "check with: crontab -l"
