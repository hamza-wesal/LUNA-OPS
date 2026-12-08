#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
. ./env.sh
python -m pytest -q
(cd frontend && npm run build)
