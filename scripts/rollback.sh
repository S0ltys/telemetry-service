#!/usr/bin/env bash
# Runs a previously published image by its tag, e.g. scripts/rollback.sh sha-9a9bd7b.
# The database schema is NOT rolled back: see docs/deploy.md before downgrading migrations.
set -euo pipefail

tag="${1:?usage: scripts/rollback.sh <tag>, e.g. sha-9a9bd7b}"
cd "$(dirname "$0")/.."

IMAGE_TAG="$tag" docker compose -f compose.prod.yml pull api
IMAGE_TAG="$tag" docker compose -f compose.prod.yml up -d --wait api

echo "API now runs image tag: $tag"
