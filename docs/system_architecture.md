# System architecture

```
 public data (cached on disk)                         configs/mission.json
 CelesTrak GP + SATCAT + SOCRATES   NASA LOLA DEMs     (one shared scenario)
        │                           JPL kernels                │
        ▼                                 ▼                    ▼
 data_sources → orbit → space_traffic   terrain → rover ◄── lunar_orbit ◄── mission ◄── rocket
        └───────────────┬─────────────────┴────────┬───────────────┴───────────┘
                        ▼                          ▼
              src/api (FastAPI, localhost)   experiments/ → outputs/ (CSV, JSON, PNG)
                        ▼
              frontend/ (React + TypeScript + Three.js + Plotly)
```

## Layers

| Layer | Location | Rule |
|---|---|---|
| Domain services | `src/{orbit,space_traffic,rocket,lunar_orbit,mission,terrain,rover}` | Pure Python, return JSON-safe values, no web code |
| Shared contract | `src/common/`, `docs/interfaces.md` | One lunar frame, one set of constants |
| API | `src/api/main.py` | Input bounds, lazy imports, one heavy job at a time, localhost only |
| UI | `frontend/src/` | Seven pages; panels are labelled real or simulated |
| Experiments | `experiments/run_*.py` | Regenerate `outputs/` from stored configs and cached data |

## Real versus simulated

| Item | Status |
|---|---|
| Earth orbital elements, SATCAT types, SOCRATES rows | Real public data; positions are SGP4 propagations |
| Lunar south-pole elevation | Real LOLA altimetry products |
| Sun direction | JPL DE421 ephemeris and lunar orientation kernel |
| Rocket, translunar transfer, descent | Simulated; vehicle values are illustrative assumptions |
| Lunar relay constellation | Hypothetical; not any deployed system |
| Rover, energy use, radio link | Simulated engineering estimates |

The Earth catalogue and the lunar constellation never share a propagator or a data path.

## Coordinate and time conventions

* Earth: SGP4 output in TEME, rotated to Earth-fixed, then WGS-84 geodetic (details in `docs/orbital_intelligence/`).
* Moon: Moon-centred Moon-fixed sphere of radius 1737.4 km; south polar stereographic for terrain
  (`src/common/lunar_frame.py`).
* Mission time: seconds from the configured surface epoch. All timestamps are UTC.

## Resilience and security

* The server binds to 127.0.0.1 and rejects other `Host` headers.
* No credentials, accounts or paid services. Outbound requests happen only on an explicit catalogue refresh,
  and respect CelesTrak's two-hour cadence.
* A failing subsystem returns HTTP 503 for its own endpoints; the rest of the dashboard keeps working.
* The browser never asks for device location. The Delhi ground station is a typed-in constant.
