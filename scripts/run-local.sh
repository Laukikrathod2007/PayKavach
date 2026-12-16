#!/usr/bin/env bash
set -euo pipefail

PORT="${PORT:-8000}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

STATIC_ROOT="$ROOT/tmp/static"
mkdir -p "$STATIC_ROOT"

ln -sfn "$ROOT/apps/landing/static" "$STATIC_ROOT/landing"
[ -d "$ROOT/apps/dashboard/dist" ] && ln -sfn "$ROOT/apps/dashboard/dist" "$STATIC_ROOT/dashboard"
[ -d "$ROOT/apps/landing-3d/dist" ] && ln -sfn "$ROOT/apps/landing-3d/dist" "$STATIC_ROOT/universe"

export PAYKAVACH_UNIFIED=1
export PAYKAVACH_STATIC_DIR="$STATIC_ROOT"
export PYTHONPATH="$ROOT/services/engine/backend/src:$ROOT/services"
export ECOSYSTEM_API_URL="http://127.0.0.1:${PORT}"

echo "Starting PayKavach unified server on http://127.0.0.1:${PORT} ..."
exec python3 -m uvicorn main:app --app-dir services/engine/backend/src --host 127.0.0.1 --port "$PORT"
