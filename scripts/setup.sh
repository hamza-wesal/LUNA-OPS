#!/usr/bin/env bash
# Create the local venv, install dependencies and build the UI. No sudo, nothing global.
set -euo pipefail
cd "$(dirname "$0")/.."
. ./env.sh
if [ ! -x .venv/bin/python ]; then
  if command -v uv >/dev/null; then uv venv -p python3.10 .venv; else python3 -m venv .venv; fi
fi
. .venv/bin/activate
if command -v uv >/dev/null; then uv pip install -r requirements.lock.txt; else pip install -r requirements.lock.txt; fi
python scripts/fetch_data.py
(cd frontend && npm ci --no-audit --no-fund --prefer-offline --fetch-timeout=30000 --fetch-retries=5 && npm run build)
echo "Setup complete. Start with ./scripts/run.sh"
