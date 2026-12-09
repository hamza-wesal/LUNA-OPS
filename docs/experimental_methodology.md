# Experimental methodology

All experiments are scripts under `experiments/`, run with `./scripts/run_experiments.sh`. Each reads
`configs/mission.json` and cached public data, then writes CSV, JSON, PNG and a `SUMMARY.md` into `outputs/<domain>/`.
No number in the report is typed by hand; they are copied from those files.

## Earth orbital (`run_orbit.py`, real catalogue retrieved 2026-12-08 22:50 UTC)
1. Population by regime, type and constellation; 2. altitude and inclination distributions and a joint heatmap;
3. altitude-shell density (objects per 10^9 km^3, 50 km shells); 4. 72 h passes of two satellites over five ground stations
with a 10 degree mask; 5. Doppler over one ISS pass at a SatNOGS-listed frequency (labelled community data, not verified on air);
6. conjunction screen on 1,500 evenly thinned active objects over 24 h at 5 km with a KD-tree and closest-approach refinement,
compared with SOCRATES rows; 7. population density near hypothetical parking orbits.

## Rocket and lunar (`run_mission.py`, simulation)
Sweeps: stage-2 propellant, payload mass, number of stages at fixed total mass, parking altitude, TLI Δv error and departure phase error.
Constellation sweeps: satellite count 1-8, inclination 40-90 degrees, elevation mask 10 and 30 degrees, over 7 days, with coverage
on a south polar grid (latitude -90 to -60) and at the rover site. Gaps, handovers per day and a 90-day Earth-tide drift check.

## Rover (`run_rover.py`, real terrain, simulated rover and relays)
* 36 seeded start and goal pairs 3-9 km apart on the Site01 50 m grid; three departure times (0, 17, 40 h after the surface epoch);
  five relay cases chosen after a coverage survey, including a full-coverage control and stressed cases.
* Each planner variant is compared with the same planner with the comm weight set to zero (**paired** design).
  Intervals are 95 % bootstrap confidence intervals over pairs. Route metrics are re-evaluated exactly along the chosen path.
* Departure-timing scheduling is a separate arm so that route effects and timing effects are not confused.
* Checks: A* equals Dijkstra and networkx to 1e-12; max-slope sensitivity (10, 15, 20 degrees); the straight-line baseline is reported.

## Reproducibility controls
Seeds are fixed in the scripts, inputs are hashed in `configs/data_manifest.json`, and `requirements.lock.txt` pins Python packages.
The orbital catalogue is time-dependent: re-running after a refresh changes numbers. The cached 2026-12-08 files are kept for that reason.
