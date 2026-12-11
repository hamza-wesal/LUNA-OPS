#!/usr/bin/env bash
# Python tests, plus a UI build if the Node dependencies are installed (cd frontend && npm ci).
set -euo pipefail
cd "$(dirname "$0")/.."
python3 run.py --test
if [ -d frontend/node_modules ]; then (cd frontend && npm run build); fi
