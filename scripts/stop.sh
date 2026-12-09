#!/usr/bin/env bash
# Stop a running LUNA-OPS server started by run.sh.
pkill -f "[u]vicorn api.main" || true
