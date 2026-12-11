# Reproducibility

Everything stays inside the project directory. No sudo, no global installs, no accounts.

| Step | Command |
|---|---|
| Install and launch (no Node needed) | `python run.py` |
| Run all tests (offline) | `python run.py --test` |
| Stop a running server | `python run.py --stop` |
| Rebuild the interface after editing it | `cd frontend && npm ci && npm run build` |
| Re-run all experiments | `./scripts/run_experiments.sh` (about 10 minutes; rover is the slowest) |
| Restore the raw elevation files | `.venv/bin/python scripts/fetch_data.py` (verifies SHA-256) |
| Dashboard screenshots | `.venv/bin/python scripts/screenshots.py` (server running; needs `requirements-dev.txt` or `requirements-report.txt` for Playwright, and Chrome) |

* Developed on Python 3.10 and Node 22, CPU only. Peak memory is below 3 GB.
* `source env.sh` puts caches and PYTHONPATH inside the project.
* The running dashboard refreshes a stale catalogue into `data/live/`. Experiments and tests use the committed files in
  `data/raw/`; orbital results depend on the retrieval of 2026-12-08 22:50 UTC.
* `LUNA_OFFLINE=1 python run.py` makes no data requests.
* Rover experiments use fixed seeds.
