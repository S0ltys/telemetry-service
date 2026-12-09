#!/usr/bin/env bash
# Deploys one published image tag on this host and rolls back automatically if the new
# version does not become healthy. Run it in the project directory on the server:
#   scripts/deploy.sh sha-1234567
# Exit code 0 = new version serving. Exit code 1 = deploy failed (rollback was attempted).
set -euo pipefail

new="${1:?usage: scripts/deploy.sh <tag>, e.g. sha-1234567}"
cd "$(dirname "$0")/.."

HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:8000/health}"
HEALTH_TIMEOUT="${HEALTH_TIMEOUT:-90}"
STATE_FILE=".last_good_tag"
LOG_FILE="${LOG_FILE:-deploy.log}"

log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$LOG_FILE"; }

# Start one tag. A failing pull or 'up' is not fatal here: the health check decides the outcome.
switch_to() {
  local tag="$1"
  IMAGE_TAG="$tag" docker compose -f compose.prod.yml pull api \
    || log "pull failed for $tag, trying cached images"
  IMAGE_TAG="$tag" docker compose -f compose.prod.yml up -d --wait api \
    || log "compose up reported an error for $tag"
}

# Succeeds only when /health answers 200 AND reports the expected version.
# Comparing the version matters: an old container still answering would look healthy.
wait_healthy() {
  local tag="$1" deadline=$((SECONDS + HEALTH_TIMEOUT)) body
  while (( SECONDS < deadline )); do
    body="$(curl -fsS --max-time 3 "$HEALTH_URL" 2>/dev/null || true)"
    if [[ "$body" == *"\"version\":\"$tag\""* && "$body" == *'"status":"ok"'* ]]; then
      return 0
    fi
    sleep 3
  done
  return 1
}

prev="$(cat "$STATE_FILE" 2>/dev/null || echo none)"
log "deploy start: $new (previous good: $prev)"
switch_to "$new"

if wait_healthy "$new"; then
  echo "$new" > "$STATE_FILE"
  log "deploy OK: $new"
  exit 0
fi

log "deploy FAILED: $new did not become healthy in ${HEALTH_TIMEOUT}s"
if [[ "$prev" == none ]]; then
  log "no previous good tag recorded, nothing to roll back to"
  exit 1
fi

log "rolling back to $prev"
switch_to "$prev"
if wait_healthy "$prev"; then
  log "rollback OK: $prev is serving"
else
  log "rollback FAILED: $prev is not healthy, check: docker compose -f compose.prod.yml logs api"
fi
exit 1
