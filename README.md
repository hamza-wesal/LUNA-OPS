<div align="center">

# 🌕 LUNA-OPS

### The Moon, on your laptop.

**Explore the Moon. Track space. Design and fly your own mission.**

An interactive space knowledge explorer and mission lab, bringing together every lunar mission since 1959, live spaceflight data, and hands-on rocket and rover simulations.

[![Tests](https://github.com/hamza-wesal/LUNA-OPS/actions/workflows/tests.yml/badge.svg)](https://github.com/hamza-wesal/LUNA-OPS/actions/workflows/tests.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React + Three.js](https://img.shields.io/badge/React%20%2B%20Three.js-frontend-61DAFB?logo=react&logoColor=black)](https://threejs.org/)
![No Node.js required](https://img.shields.io/badge/Node.js-not%20required-334155)

[Quick start](#-quick-start) · [Take the tour](#-take-the-tour) · [How it works](#-how-it-works) · [Data & offline mode](#-data--offline-mode) · [Limitations](#%EF%B8%8F-limitations) · [Development](#-development)

<img src="reports/screenshots/moon.png" alt="Moon Atlas: lunar missions on a 3D globe with a timeline" width="100%">

</div>

## One workspace. A whole universe to explore.

| 🌍 **Real data** | ⚙️ **Real physics** | 🔍 **Honest labels** |
|---|---|---|
| JPL ephemerides, NASA LOLA terrain, CelesTrak orbits, NOAA space weather and live launch feeds | SGP4, perturbed lunar orbits, multistage ascent integration and A* rover planning | Every value is marked **real**, **simulated** or **assumed**, with source-checking status where available |

## 🚀 Quick start

You need [Git](https://git-scm.com/) and [Python](https://www.python.org/downloads/) **3.10 or newer**. Node.js is **not** needed to run the app.

```sh
git clone https://github.com/hamza-wesal/LUNA-OPS.git
cd LUNA-OPS
python run.py
```

That's it. The first run creates a private `.venv`, installs dependencies, prepares the included data and opens **<http://127.0.0.1:8000>**.

> **macOS / Linux:** use `python3 run.py` if needed. **Windows:** you can also double-click `run.bat`.

<details>
<summary><strong>Useful commands</strong></summary>
<br>

| Command | What it does |
|---|---|
| `python run.py --port 9000` | Use a specific port |
| `python run.py --no-browser` | Start without opening a browser |
| `python run.py --stop` | Stop a running server |
| `python run.py --setup-only` | Install dependencies and fetch data without starting |
| `python run.py --test` | Install test dependencies and run the test suite |

</details>

## 🛰 Take the tour

### 🌗 Moon Atlas
Explore landings, impacts, orbiters and rovers on a zoomable 3D globe. Play the timeline from 1959 to today, inspect Apollo landing sites, and see who is orbiting the Moon right now.

| Zoom to Tranquility Base | Live lunar orbiters |
|---|---|
| ![Apollo 11 landing site](reports/screenshots/moon_apollo11.png) | ![Live lunar orbiters](reports/screenshots/moon_now.png) |

### 🚀 Mission Lab
Build a rocket, watch its 3D design change as you edit it, and follow a simulated ten-phase mission from launch to rover traverse.

| Live spaceflight feed | Rocket Design Lab |
|---|---|
| ![Launch countdowns, space weather, ISS and asteroids](reports/screenshots/live.png) | ![3D Rocket Design Lab](reports/screenshots/rocket.png) |
| **Mission Control** | **Autonomous Rover Lab** |
| ![Mission Control](reports/screenshots/mission.png) | ![Rover on real LOLA terrain](reports/screenshots/rover.png) |

### 🛰 Orbital Intelligence & Space Directory
Track everything in Earth orbit, explore pass predictions and conjunction awareness, or discover 280+ space agencies, companies, careers and open-data resources.

| Earth Orbital Intelligence | Space Directory |
|---|---|
| ![Earth Orbital Intelligence](reports/screenshots/earth.png) | ![Space Directory](reports/screenshots/directory.png) |

## 🧭 How it works

```mermaid
flowchart LR
  subgraph Sources[Trusted sources]
    A[JPL Horizons]
    B[CelesTrak]
    C[NOAA SWPC]
    D[NASA LOLA]
    E[Launch Library 2<br/>and news]
  end
  Sources --> F[Python + FastAPI<br/>Cache and offline snapshots]
  F --> G[Physics engines<br/>SGP4 · lunar orbits · ascent · rover A*]
  G --> H[React + Three.js<br/>Globes · timeline · charts]
```

## 🧪 What's inside

| Module | What you can do | Data / model |
|---|---|---|
| **Start here** | Follow guided entry points and quiz challenges | Guide |
| **Moon Atlas** | Explore lunar missions, discoveries, rovers and live orbiters | Curated sources + JPL ephemerides |
| **Live Space Feed** | Follow launches, news, people in space, the ISS, asteroids, space weather and the Deep Space Network | Live public feeds |
| **Earth Orbital Intelligence** | Browse the catalogue, passes, Doppler and conjunction awareness | Real elements, propagated |
| **Mission Control** | Follow a ten-phase mission timeline and event log | Simulated mission |
| **Rocket Design Lab** | Design a 3D vehicle, multistage ascent and translunar transfer | Simulated |
| **Lunar Orbital Lab** | Explore relay constellation coverage | Hypothetical |
| **Autonomous Rover Lab** | Plan routes using slope, energy, sunlight and relay links | Real terrain, simulated rover |
| **Space Directory** | Find agencies, companies, careers, open data and courses | Curated links |
| **Mission Analytics, Data & Methods** | Inspect experiments, sources, checks and limits | Reference |

## 💻 Requirements

- **OS:** 64-bit Linux, macOS or Windows
- **Browser:** WebGL support; hardware acceleration recommended
- **Python:** 3.10–3.14 (ready-made wheels; `sgp4` may build from source on unusual platforms)
- **Disk:** a few hundred MB for the repository and `.venv`
- **Memory:** about 4 GB RAM recommended

## 📡 Data & offline mode

The repository includes the data needed to get started: a CelesTrak catalogue snapshot (retrieved **2026-12-08**, with its age shown in the app), JPL DE421 and lunar orientation kernels, and a 50 m terrain grid derived from NASA LOLA.

While the dashboard runs, it refreshes the catalogue once the local copy is more than 24 hours old, respecting CelesTrak's rate limits. NOAA space weather is fetched on demand, at most every 5 minutes. Downloads go to `data/live/`, leaving the repository unchanged.

Set `LUNA_OFFLINE=1` to disable all data network requests. The interface always shows whether a value is live or from a stored copy.

<details>
<summary><strong>Rebuild or re-verify the terrain data</strong></summary>
<br>

The two raw elevation files (about 99 MB) are not committed. They are only needed to rebuild or re-verify the terrain grid. After setup, restore them with checksum verification:

```sh
.venv/bin/python scripts/fetch_data.py          # Windows: .venv\Scripts\python scripts\fetch_data.py
```

Sources and hashes are recorded in [`configs/data_manifest.json`](configs/data_manifest.json) and [`docs/data_sources.md`](docs/data_sources.md).

</details>

## ⚠️ Limitations

**LUNA-OPS is an exploration and simulation tool, not flight software.** Read the [full limitations](docs/limitations.md) before relying on any number.

- Many Moon Atlas descriptions are not yet fact-checked; each record shows its status.
- Satellite positions are SGP4 propagations of public elements, not telemetry. Errors are measured in kilometres and grow with age. Conjunction screening has no covariance and gives no collision probability.
- The rocket is an illustrative vehicle on a planar point-mass ascent. Transfer is planar; landing is a placeholder.
- Lunar relays do not exist. Rover and radio parameters are assumptions.
- Terrain is real, but about 90% of its 5 m pixels are interpolated. The 50 m planning grid cannot see rocks or small craters.
- Developed and tested on Linux. macOS and Windows are supported by design but have not been tested on real machines.

## 🛠 Troubleshooting

| Problem | Fix |
|---|---|
| `python` is not found, or Windows opens the Microsoft Store | Install Python from python.org and tick **Add python.exe to PATH**, or use `py run.py` |
| “Could not create a virtual environment” on Debian/Ubuntu | Run `sudo apt install python3-venv`, then try again |
| Package installation fails | Check your connection or proxy, then retry; if it persists, delete `.venv` |
| Port already in use | Without `--port`, the next free port from 8000 is selected and printed |
| Browser does not open | Open the address printed in the terminal |
| Page loads, but 3D views are empty | Enable hardware acceleration / WebGL, or try another browser |
| Something else fails | Check `logs/server.log` |

## 👩‍💻 Development

```text
src/       Python backend and simulation engines
frontend/  React + TypeScript interface
tests/     Automated tests
```

The built interface (`frontend/dist`) is committed. After changing the interface, rebuild it and commit the result:

```sh
cd frontend
npm ci
npm run build
```

- Run `./scripts/run_experiments.sh` to re-run the experiments (Linux/macOS; about 10 minutes).
- Report, slide and screenshot builders require `requirements-report.txt` and Google Chrome.

### 📚 Documentation

[System architecture](docs/system_architecture.md) · [Data sources](docs/data_sources.md) · [Limitations](docs/limitations.md) · [Reproducibility](docs/reproducibility.md) · [Executive summary](reports/EXECUTIVE_SUMMARY.md) · [Handover notes](FINAL_HANDOVER.md)

## Credits

Built with [Claude Code](https://claude.com/claude-code), using parallel agents for development and critic agents for fact and product review. See [third-party notices](THIRD_PARTY_NOTICES.md) for data and dependency credits.

## Licence

No licence has been chosen yet, so **all rights are reserved by the author**. Third-party data retain their providers' terms.
