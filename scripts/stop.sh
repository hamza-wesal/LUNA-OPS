#!/usr/bin/env bash
# Stop a server started by run.py / run.sh.
exec python3 "$(dirname "$0")/../run.py" --stop
