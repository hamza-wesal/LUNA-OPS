#!/usr/bin/env bash
# Launch LUNA-OPS on http://127.0.0.1:8000 (localhost only). Usage: ./scripts/run.sh [port]
set -euo pipefail
cd "$(dirname "$0")/.."
. ./env.sh
[ -x .venv/bin/python ] || { echo "Run ./scripts/setup.sh first"; exit 1; }
[ -f frontend/dist/index.html ] || (cd frontend && npm run build)
PORT="${1:-8000}"
echo "LUNA-OPS: open http://127.0.0.1:${PORT}   (Ctrl+C to stop)"
exec python -m uvicorn api.main:app --app-dir src --host 127.0.0.1 --port "$PORT" --log-level warning
