# LUNA-OPS

**Orbital intelligence and a lunar mission digital twin that runs on your laptop.**

One dashboard that follows a mission from today's real Earth-orbit environment, through a simulated rocket ascent and
translunar transfer, to a hypothetical lunar relay constellation and a rover planning routes on real NASA LOLA terrain
near the lunar south pole.

> Educational and research software. **Not flight-qualified, not operational, not validated against hardware.**

![Mission Control](reports/screenshots/mission.png)

| Earth orbit (real public data, SGP4) | Rover on real LOLA terrain |
|---|---|
| ![Earth orbital intelligence](reports/screenshots/earth.png) | ![Rover lab](reports/screenshots/rover.png) |

## Start

You need [Git](https://git-scm.com/) and [Python](https://www.python.org/downloads/) 3.10 or newer. Node.js is **not** needed.

```sh
git clone https://github.com/hamza-wesal/LUNA-OPS.git
cd LUNA-OPS
python run.py
```

Use `python3 run.py` or `./run.sh` on Linux and macOS. On Windows you can also double-click `run.bat`.

The first run creates a private `.venv` in the project folder, installs the Python packages (a few minutes, needs
internet) and opens the dashboard in your browser, normally at <http://127.0.0.1:8000>. Later runs start in seconds and
also work offline, using the stored data. Press Ctrl+C to stop. The server listens on your own machine only.

| Command | What it does |
|---|---|
| `python run.py --port 9000` | Use a specific port |
| `python run.py --no-browser` | Do not open a browser |
| `python run.py --stop` | Stop a running server from another terminal |
| `python run.py --setup-only` | Install and fetch data without starting |
| `python run.py --test` | Install test packages and run the test suite |

## What is in it

| Page | Content | Nature |
|---|---|---|
| Mission Control | Ten-phase mission timeline and event log | Combines the pages below |
| Earth Orbital Intelligence | CelesTrak catalogue, passes, Doppler, population statistics, conjunction awareness | Real elements, propagated |
| Rocket Design Lab | Multistage ascent with loss accounting, translunar transfer | Simulated |
| Lunar Orbital Lab | Relay constellation coverage and handovers | Hypothetical, simulated |
| Autonomous Rover Lab | A* routes over slope, energy, sunlight and relay link | Real terrain, simulated rover |
| Mission Analytics | Stored experiment results | From `experiments/` |
| Data & Methods | Every source, what is real, simulated or assumed, checks and limits | Reference |

Mission Control also shows **space weather now** from NOAA (solar protons, X-ray class, Kp, solar wind, recent
alerts) with a simple quiet / caution / hold radiation flag. It describes the present, not the simulated mission dates.

Other things you can do: export passes, relay coverage and rover routes as CSV or JSON; set the rover's departure time;
copy a link that reopens your rover settings; and get a warning when a relay orbit you designed would hit the Moon.

## Requirements

* Linux, macOS or Windows, 64-bit, with a browser that supports WebGL.
* Python 3.10 to 3.14. All packages are installed from ready-made wheels (`sgp4` may be built from source on unusual platforms).
* A few hundred MB of free disk space for the clone and `.venv`. About 4 GB of RAM is comfortable.

## Data

The repository includes what the dashboard needs: a CelesTrak catalogue snapshot (retrieved 2026-12-08; the page shows its
age), JPL DE421 and lunar orientation
kernels, and a 50 m terrain grid derived from NASA LOLA.

While the dashboard runs it updates the catalogue in the background once the copy is more than 24 hours old, within
CelesTrak's rate rules, and fetches NOAA space weather when you look at it (at most every 5 minutes). Downloads go to
`data/live/`, so the repository stays unchanged. Set `LUNA_OFFLINE=1` to make no network requests for data. The screen
always says whether a value is live or a stored copy.

The two raw elevation files (about 99 MB) are not committed. They are only needed to rebuild or re-verify the terrain
grid. After setup, restore them with checksum verification:

```sh
.venv/bin/python scripts/fetch_data.py          # Windows: .venv\Scripts\python scripts\fetch_data.py
```

Sources and hashes are in `configs/data_manifest.json` and `docs/data_sources.md`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `python` is not found, or Windows opens the Microsoft Store | Install Python from python.org and tick "Add python.exe to PATH", or use `py run.py` |
| "could not create a virtual environment" (Debian, Ubuntu) | `sudo apt install python3-venv`, then run again |
| Package installation fails | Check the internet connection or proxy and run again; if it persists, delete `.venv` |
| Port already in use | Without `--port`, the next free port from 8000 is chosen and printed |
| Browser does not open | Open the address printed in the terminal |
| Page loads but 3D views are empty | Enable hardware acceleration / WebGL, or try another browser |
| Something else fails | See `logs/server.log` |

## Limitations

Read [`docs/limitations.md`](docs/limitations.md) before relying on any number. In short:

* Satellite positions are SGP4 propagations of public elements, not telemetry; errors are kilometres and grow with age.
  Conjunction screening has no covariance and gives no collision probability.
* The rocket is an illustrative vehicle on a planar point-mass ascent; the transfer is planar; landing is a placeholder.
* The lunar relays do not exist. Rover and radio parameters are assumptions.
* Terrain is real but about 90 % of its 5 m pixels are interpolated, and the 50 m planning grid cannot see rocks or small craters.
* Developed and tested on Linux. macOS and Windows are supported by design but have not been tested on real machines.

## Development

* Python code is in `src/`, tests in `tests/`, the React/TypeScript interface in `frontend/`.
* The built interface (`frontend/dist`) is committed. After changing the interface, rebuild with Node.js
  (`cd frontend && npm ci && npm run build`) and commit the result.
* `./scripts/run_experiments.sh` re-runs the experiments (Linux or macOS; about 10 minutes).
* Report, slide and screenshot builders need `requirements-report.txt` and Google Chrome.

Further reading: [executive summary](reports/EXECUTIVE_SUMMARY.md), [system architecture](docs/system_architecture.md),
[reproducibility](docs/reproducibility.md), [handover notes](FINAL_HANDOVER.md).

## Licence

No licence has been chosen yet, so all rights are reserved by the author. Third-party data keep their providers' terms.
