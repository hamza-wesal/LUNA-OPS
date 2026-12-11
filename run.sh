#!/usr/bin/env sh
# Linux/macOS helper: ./run.sh [options]   (same options as run.py)
cd "$(dirname "$0")" || exit 1
for py in python3 python; do
  command -v "$py" >/dev/null 2>&1 && exec "$py" run.py "$@"
done
echo "Python 3.10+ not found. Install it from https://www.python.org/downloads/" >&2
exit 1
