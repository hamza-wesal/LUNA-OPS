<div align="center">

# 🌕 LUNA-OPS — The Moon, on your laptop.

**A space knowledge explorer and mission lab: every lunar mission since 1959, live spaceflight data, and a rocket you can design, fly and follow to the Moon's south pole.**

[![tests](https://github.com/hamza-wesal/LUNA-OPS/actions/workflows/tests.yml/badge.svg)](https://github.com/hamza-wesal/LUNA-OPS/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React%20%2B%20Three.js-frontend-61DAFB?logo=react&logoColor=black)
![Built with Claude Code](https://img.shields.io/badge/Built%20with-Claude%20Code-D97757)

[Quick start](#-quick-start) · [Tour](#-tour) · [How it works](#-how-it-works) · [Data and honesty](#data) · [Limitations](#limitations)

<img src="reports/screenshots/moon.png" alt="Moon Atlas: lunar missions on a 3D globe with a timeline" width="100%">

</div>

## ✨ Why it is different

| 🌍 Real data | ⚙️ Real physics | 🔍 Honest labels |
|---|---|---|
| JPL ephemerides, NASA LOLA terrain, CelesTrak orbits, NOAA space weather, live launch feeds | SGP4, perturbed lunar orbit propagation, multistage ascent integration, A* rover planning | Every value is marked real, simulated or assumed; atlas records show how far they were source-checked |

## 🚀 Quick start

You need [Git](https://git-scm.com/) and [Python](https://www.python.org/downloads/) 3.10 or newer. Node.js is **not** needed.

```sh
git clone https://github.com/hamza-wesal/LUNA-OPS.git
cd LUNA-OPS
python run.py        # python3 on Linux and macOS; on Windows you can double-click run.bat
```

The first run creates a private `.venv`, installs the packages (a few minutes) and opens <http://127.0.0.1:8000>.

## 🛰 Tour

### Moon Atlas
Landings, impacts, orbiters and rovers on a zoomable globe, with a timeline you can play from 1959 to today.

| Zoom to Tranquility Base | Who is orbiting the Moon right now |
|---|---|
| ![Apollo 11 landing site](reports/screenshots/moon_apollo11.png) | ![Live lunar orbiters](reports/screenshots/moon_now.png) |

### Live feed and rocket lab

| Launch countdowns, space weather, ISS, asteroids | A 3D rocket that changes as you edit it |
|---|---|
| ![Live Space Feed](reports/screenshots/live.png) | ![Rocket Design Lab](reports/screenshots/rocket.png) |

### Fly a mission

| Launch to rover traverse | Rover on real LOLA terrain |
|---|---|
| ![Mission Control](reports/screenshots/mission.png) | ![Rover Lab](reports/screenshots/rover.png) |

| Everything in Earth orbit | 280+ space agencies and companies |
|---|---|
| ![Earth Orbital Intelligence](reports/screenshots/earth.png) | ![Space Directory](reports/screenshots/directory.png) |

## 🧭 How it works

```mermaid
flowchart LR
  subgraph Sources
    A[JPL Horizons]; B[CelesTrak]; C[NOAA SWPC]; D[NASA LOLA]; E[Launch Library 2 and news]
  end
  Sources --> F[Python and FastAPI<br/>cache + offline snapshots]
  F --> G[Physics engines<br/>SGP4 · lunar orbits · ascent · rover A*]
  G --> H[React + Three.js<br/>globes, timeline, charts]
```

## Commands

| Command | What it does |
|---|---|
| `python run.py --port 9000` | Use a specific port |
| `python run.py --no-browser` | Do not open a browser |
| `python run.py --stop` | Stop a running server |
| `python run.py --setup-only` | Install and fetch data without starting |
| `python run.py --test` | Run the test suite (174 tests) |

## What is in it

| Page | Content | Nature |
|---|---|---|
| Start here | Guided entry points and quiz challenges | Guide |
| Moon Atlas | Lunar missions, timeline, live orbiters, rovers, discoveries | Curated with sources; JPL ephemerides |
| Live Space Feed | Launches, news, people in space, ISS, asteroids, space weather, Deep Space Network | Live public feeds |
| Earth Orbital Intelligence | Catalogue, passes, Doppler, conjunction awareness | Real elements, propagated |
| Mission Control | Ten-phase mission timeline and event log | Simulated mission |
| Rocket Design Lab | 3D vehicle, multistage ascent, translunar transfer | Simulated |
| Lunar Orbital Lab | Relay constellation coverage | Hypothetical |
| Autonomous Rover Lab | Routes over slope, energy, sunlight and relay link | Real terrain, simulated rover |
| Space Directory | Agencies, companies, careers, open data, courses | Links |
| Mission Analytics, Data & Methods | Experiments, sources, checks, limits | Reference |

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

* Many Moon Atlas descriptions are not yet fact-checked; each record shows its status.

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

## Built with

Built with [Claude Code](https://claude.com/claude-code), using parallel agents for building, and critic agents for fact and product review.

## Licence

No licence has been chosen yet, so all rights are reserved by the author. Third-party data keep their providers' terms.
