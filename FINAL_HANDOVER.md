# LUNA-OPS final handover

Educational and research software. Not flight-qualified, not operational, not validated against hardware.

## Where everything is
* Private GitHub repo (pushed at the user's explicit request): https://github.com/hamza-wesal/LUNA-OPS (`data/raw/rover` and textures are not in it; `scripts/fetch_data.py` restores them).
* Workspace: `/home/hw/ResearchLab/LUNA-OPS` (the directory did not exist beforehand; nothing outside it was changed).
* Launch: `cd /home/hw/ResearchLab/LUNA-OPS && ./scripts/run.sh` then open http://127.0.0.1:8000 (localhost only). Stop with `./scripts/stop.sh`.
* First-time install on a clean clone: `./scripts/setup.sh` (venv, data download with SHA-256 checks, UI build).
* Tests and UI build: `./scripts/test.sh`. All experiments: `./scripts/run_experiments.sh` (about 10 minutes, peak 1.4 GB, CPU only).
* Deliverables: `reports/LUNA_OPS_Technical_Report.md` and `.pdf` (11 pages), `reports/LUNA_OPS_Presentation.pptx` (15 slides), `reports/LUNA_OPS_Poster.pdf`,
  `reports/EXECUTIVE_SUMMARY.md`, `docs/DEMO_SCRIPT.md`, `reports/screenshots/`.
* Research and method docs: `docs/research/` (literature review, related work, research gap, `references.bib`), `docs/system_architecture.md`,
  `docs/experimental_methodology.md`, `docs/data_sources.md`, `docs/reproducibility.md`, `docs/limitations.md`, plus per-module `docs/*/README.md` and `sources.md`.

## Implemented modules
| Module | Location | Status |
|---|---|---|
| Earth orbital intelligence (ingestion, SGP4, frames, passes, Doppler, analytics, parking-orbit report) | `src/orbit`, `src/data_sources` | Working, tested |
| Conjunction awareness (SOCRATES Plus rows, local KD-tree screen) | `src/space_traffic` | Working, educational only |
| Rocket ascent (multistage, drag, staging, loss accounting) | `src/rocket` | Working, tested |
| Translunar transfer (planar RK4, TLI, LOI) | `src/mission/transfer.py` | Working, tested |
| Lunar relay constellation (Moon-centred Kepler, coverage, handovers) | `src/lunar_orbit` | Working, tested |
| Mission timeline (10 phases, event log) | `src/mission/timeline.py` | Working; descent is a 1 h placeholder |
| Terrain (LOLA DEM, slope, roughness, hazards, Sun, horizons) | `src/terrain` | Working on real data |
| Rover (A*, Dijkstra check, energy, link, four strategies) | `src/rover` | Working, tested |
| API and dashboard (seven pages, 3D Earth, Moon and terrain views) | `src/api`, `frontend/` | Working; all pages run in headless Chrome without errors |

## Added 2026-12-11
* NOAA space weather panel (`src/data_sources/swpc.py`), background catalogue refresh into `data/live/` (`src/data_sources/autorefresh.py`), Data & Methods page.
* CSV/JSON export, rover departure time, shareable rover link, relay impact warning, narrow-screen layout.
* The report, slides and poster in `reports/` predate these additions.

## Before any public launch
* No licence file; choose one. Third-party notices for bundled JavaScript and Python packages have not been compiled.
* CelesTrak terms for a commercial or multi-user product need to be confirmed with CelesTrak.
* Texture provenance: the Earth image came from a package mirror of NASA Blue Marble; replace it with a copy from NASA and add credits.
* The server is built for one user on localhost: no authentication, TLS or per-client rate limiting. Do not expose it publicly as it is.
* Not tested on real Windows or macOS machines.

## Data actually used
* **Orbital elements:** CelesTrak GP (OMM keyword CSV) groups active, stations, gnss, weather, oneweb, three debris clouds, and rocket bodies, retrieved 2026-12-08 22:50:15 to 22:50:42 UTC,
  plus SATCAT and SOCRATES Plus (22:51:04 UTC). Element epochs span 2026-11-09 to 2026-12-12 (median age 11.4 h at retrieval); five entries carry predicted epochs after retrieval and show age 0.
* **Objects processed:** 21,795 (16,929 payloads, 2,170 rocket bodies, 2,696 debris; LEO 19,788, MEO 349, GEO 649, HEO 791, other 218). Starlink 11,165 and OneWeb 651 are among them. Largest catalogue ID 101581 (six digits, kept as strings).
* **Propagation:** SGP4 (python-sgp4, WGS-72), TEME to Earth-fixed by IAU-82 GMST with UT1 = UTC and no polar motion, WGS-84 geodetic.
* **Freshness limits:** data are cached; refresh only on demand and never faster than CelesTrak's two-hour rule. Positions are propagations of public mean elements (kilometre-level errors, growing with age), not telemetry.
* **Terrain:** NASA PGDA LOLA `Site01_final_adj_5mpp_surf.tif` (5 m nominal, about 90 % of pixels interpolated), 16 km square near 89.46 S, planning grid 50 m (320 x 320); LOLA GDR `LDEM_75S_240M` for horizons; JPL DE421 and lunar orientation kernels. Provenance with hashes: `configs/data_manifest.json`.
* Space-Track was not used (needs an account). SatNOGS was used only for one ISS transmitter listing (flagged as unverified community data).

## Assumptions to keep in mind
* **Rocket:** illustrative two-stage vehicle (4 t payload), planar point mass, US 1976 atmosphere, constant drag coefficient, no winds. Not any real launcher.
* **Transfer:** planar Earth plus circular-orbit Moon, impulsive burns; the nominal case is a tuned design point; LOI and descent are budgeted against a declared lander (assumed descent values).
* **Relays:** three hypothetical satellites, 500 x 8,000 km, 52.85 degrees from the Earth orbit plane, numerically propagated with J2, C22 and Earth gravity, spherical Moon, 10 degree mask. Not any real or planned system.
* **Rover:** 200 kg, 0.15 m/s, 1,500 Wh, 180 W solar when lit, 60 W hotel, 25 W communications, assumed S-band link budget. A* with 8 connectivity; time-varying terms approximate.

## Actual experiment results (full tables in `outputs/*/SUMMARY.md`)
* Rocket: 195 x 205 km orbit, ideal Δv 12,734 m/s, losses 868 / 22 / 607 m/s; TLI 3,150 m/s, 74.0 h; -0.5 m/s TLI error gives a Moon impact.
* Relays: 100 % site availability with 3 relays at a 10 degree mask, about 6.3 handovers per day; 1 relay 74.4 % with a 3.0 h longest gap.
* Rover (36 pairs, 3 departures, 5 relay cases): comm-aware routing +0.00 to +0.75 points of linked time, blackout reduction accompanied by shorter, steeper routes and +1 to +80 Wh net energy; full coverage leaves nothing to optimise;
  a departure delay gives +0.3 to +11 points but +95 to +435 Wh and is not like-for-like. Research question answered: no material benefit from route shaping in this setup.
* Strategy comparison vs shortest path: terrain-aware strategies cut distance on slopes over 10 degrees by about 2.6 km per route for about 460 m more length and raise sunlit time by about 7.5 points.

## Tests
152 passed, 0 failed (api 51, mission 45, orbit 21, rover 19, live data 16). Start on any machine with `python run.py` (no Node needed; see README.md).
Windows and macOS have not been tested on real machines.

## Review
Each module was reviewed read-only by a different agent (orbit agent reviewed rocket, lunar, API and claims; mission agent reviewed rover, terrain and orbit). No critical findings. Fixed: API validation and
resource limits, refresh CSRF guard, SOCRATES co-located rows, rocket orbit criterion, wording ("NOW" instead of "LIVE", object-count labels, margin caveats), terrain resolution labelling, waiting-energy accounting in the timing arm, stale docs.

## Known bugs and unfinished work
* RRT* not implemented (Dijkstra and A* only). Descent and landing are a placeholder. 2D transfer only.
* After a failed CelesTrak request the code resumes after two hours automatically; CelesTrak's policy asks for a human to review non-200 responses.
* On a clean network the first `npm ci` can stall; `setup.sh` uses short fetch timeouts and retries, which cleared it.
* `object_detail` provenance names group "active" even when the winning record came from another group.
* The terrain `hazard` layer is fixed at 15 degrees regardless of a requested slope limit.
* The surface epoch has the Sun below 1 degree; many long routes are battery-infeasible. 2027-09-30 is a better window for this site but was not run.
* Time-dependent planning keeps one label per cell, so comm- and light-aware routes are approximate.
* Earth texture was taken from a package mirror of NASA Blue Marble because NASA's image server timed out; the JS bundle is 5.6 MB (Plotly).
* References: 17 DOIs re-verified on Crossref; several entries were checked by metadata or abstract only (marked in each `sources.md`); the Park et al. 2026 arXiv entry was checked by its author agent only.

## Deviations from the brief
* Exactly three specialist agents were used. After finishing, two were resumed to cross-review each other's modules (read-only) instead of adding a fourth agent. Worktree isolation was not used because the session's git repository is the home directory.
* Frontend uses React, TypeScript, Vite, Three.js and Plotly as preferred; the Python side uses sgp4, Skyfield, NumPy, SciPy and NetworkX. GMAT was not installed.
* No external hardware, credentials, sudo or global installs were used. The brief's rule against pushing to remote Git was later overridden by the user's explicit request to publish a private repository; see below.
