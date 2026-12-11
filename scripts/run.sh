#!/usr/bin/env bash
# Launch LUNA-OPS on localhost. Usage: ./scripts/run.sh [port]
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 run.py ${1:+--port "$1"}
