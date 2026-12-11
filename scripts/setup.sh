#!/usr/bin/env bash
# Create .venv, install requirements and fetch data. No sudo, nothing global. Node is not needed.
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 run.py --setup-only "$@"
