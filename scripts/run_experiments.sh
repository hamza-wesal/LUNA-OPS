#!/usr/bin/env bash
# Re-run every experiment from stored configs and cached data. Results land in outputs/.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 run.py --setup-only --dev
. ./env.sh
for domain in orbit mission rover; do
  echo "== experiments: $domain =="
  python "experiments/run_${domain}.py"
done
