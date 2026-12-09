# Reproducibility

Everything stays inside the project directory. No sudo, no global installs, no accounts.

| Step | Command |
|---|---|
| Fresh install (venv, data, UI build) | `./scripts/setup.sh` |
| Launch the dashboard | `./scripts/run.sh` then open http://127.0.0.1:8000 |
| Run all tests and the UI build | `./scripts/test.sh` |
| Re-run all experiments | `./scripts/run_experiments.sh` (about 10 minutes; rover is the slowest) |
| Restore missing public data | `python scripts/fetch_data.py` (verifies SHA-256) |
| Dashboard screenshots | `python scripts/screenshots.py` (server must be running) |

* Python 3.10, Node 22, CPU only. Peak memory is below 3 GB.
* `source env.sh` puts caches and PYTHONPATH inside the project.
* The catalogue is refreshed only by the dashboard's refresh button or `orbit.service.refresh()`, and never more often than CelesTrak allows.
* Offline: the dashboard uses cached files and shows the data age and a stale marker.
* Determinism: rover experiments use fixed seeds; orbital results depend on the cached retrieval of 2026-12-08 22:50 UTC.
