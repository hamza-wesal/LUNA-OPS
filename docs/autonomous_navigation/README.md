# Terrain and rover autonomy (`src/terrain`, `src/rover`)

Simulation study. Terrain is real; rover, relay and radio parameters are assumptions.

## Run
    . ./env.sh
    python -m pytest tests/rover -q        # offline, synthetic fixtures (one smoke test uses the real cache)
    python experiments/run_rover.py        # -> outputs/rover/ (--quick for a smoke run)

## Data (`data/processed/rover/PROVENANCE.json` has URL, size, sha256, time)
| item | use |
|---|---|
| PGDA LOLA `Site01_final_adj_5mpp_surf.tif` (5 m, 16 x 16 km, connecting ridge) | planning grid, near-field horizon |
| PDS LOLA GDR `LDEM_75S_240M_FLOAT` (240 m, poleward of 75 S) | horizon out to 300 km |
| DE421, `moon_pa_de421_1900-2050.bpc`, `moon_080317.tf` | Sun direction in MOON_ME |

Both DEMs are heights above a 1737.4 km sphere in south polar stereographic coordinates (GeoTIFF tags / PDS
label are checked on read). Check: the two products differ by 0.4 m median, 4.4 m std over the site
(`validation.json`). Centre 89.46 S, 222.5 E; elevation -517 to +1958 m.

## Pipeline
1. 5 m DEM -> 50 m grid (320 x 320, block mean). Slope: central-difference gradient on a 25 m DEM (a 50 m baseline), each cell takes the worst of its
   four values. Roughness: RMS residual of the 5 m pixels about a fitted plane. Relief: 250 m window range.
   Classes: <5, 5-10, 10-max, >max deg. Hazard: slope > `max_slope_deg` (15).
2. Horizon: 72 grid azimuths per cell, ray marched on the sphere to 300 km, cached (`terrain_site01_50m.npz`,
   rebuilt automatically from the raw files, about 1 min).
3. Sun: Skyfield unit vector -> per-cell elevation/azimuth; lit fraction = clip((el - horizon)/0.533 + 0.5, 0, 1).
4. Relays: `lunar_orbit.constellation.Constellation.positions_mcmf`; per-cell elevation; geometric line of sight if
   el >= max(mask, horizon); link additionally needs margin >= 0 in the assumed budget
   `margin = EIRP - FSPL + G/T - losses + 228.6 - 10log R - Eb/N0req - reserve`
   (2.25 GHz, 5 W, 8 dBi, G/T -7 dB/K, 3 dB losses, 64 kbit/s, 2.5 dB, 3 dB reserve). Line of sight is not a
   validated link.
5. A*, 8-connected, no diagonal corner cutting.

## Cost function
Edge i -> j of length L (m), arrival time t:

    c = L (f_i + f_j)/2 + w_climb max(0, z_j - z_i)/Crr + L [ w_shadow (1 - lit_j(t)) + w_comm (1 - link_j(t)) ]
    f = 1 + w_slope min(slope/slope_max, 1)^2 + w_rough min(roughness/1 m, 2)

Defaults: w_slope 4, w_rough 1, w_climb 1, w_shadow 2, w_comm 2.

| strategy | active terms |
|---|---|
| shortest | none (distance only; blocks only slope > max) |
| terrain | slope, rough |
| energy_solar | climb, shadow (no soft terrain terms) |
| full | all five |

Heuristic: octile distance. All extra terms are >= 0 and f >= 1, so it is admissible and static searches are optimal
(tested against networkx Dijkstra). Time-varying terms are evaluated at the arrival time in 10-minute bins with
**one label per cell**: a time-dependent approximation, not guaranteed optimal. Turning is charged in the route
simulation but not in the search. Waiting is not a search action; departure delay is studied separately.
Route metrics are re-evaluated exactly (not binned) along the chosen path. RRT* was not implemented.

## Energy model (estimates)
    P_drive = max(0, m g (Crr cos th + sin th)) v / eta ;  E_turn = 0.15 Wh/rad
    battery' = min(capacity, battery - drive - (hotel + comm*link) dt + solar * lit * dt)
m 200 kg, v 0.15 m/s, Crr 0.2, eta 0.5, hotel 60 W, comm 25 W, solar 180 W, battery 1500 Wh.
`feasible` = battery never below 0 and no cell above the slope limit.

## Research design
See `outputs/rover/SUMMARY.md`. Comm-aware planning is compared pair by pair with the same planner with w_comm = 0,
and with choosing a departure delay (0-11 h) for the unchanged route. 36 seeded pairs, 3 departure times, 5 relay
cases (including full coverage as a control and stressed cases); bootstrap CIs over pairs. Relay cases were chosen
after a coverage survey, deliberately including those where location matters most.

## Result on the research question (36 pairs x 3 departures; current 52.85 deg relay set; details in SUMMARY.md)
Not supported by route choice; modest and costly by departure timing.
- With 3 relays and a 10 deg mask availability is 100 % everywhere, so there is nothing to optimise.
- With gaps (1 relay: 71 % available; 3 relays at a 45 deg mask: 43 %), the relay-orbit phase affects the whole
  site almost simultaneously (cells differ by only a few points; location matters in 4-16 % of time steps).
- Comm-aware routing (w_comm 2 or 20) gained at most +0.6 points of linked time (CI includes ~0 for w=2).
  Blackout fell by 0.3-19 min, mostly because routes got 2-280 m shorter by accepting 20-700 m more steep
  (>10 deg) ground and 0-2 points less sunlight (net energy +8 to +77 Wh worse). Not a resource-efficiency gain.
- Choosing the departure time for the unchanged route gave +1 to +12 points of linked time (-10 to -82 min
  blackout) for a 5-8 h average wait and about +349 to +527 Wh net energy (the wait is charged at hotel power, with no solar
  credit; a larger energy cost than any route change).
  Adding a comm-aware route on top changed nothing significant.
- Route shaping with a planner that cannot wait therefore gave no material gain. Departure timing helps connectivity but is not like-for-like: it is an exhaustive best of 12 delays scored exactly, against a one-shot binned search. The conclusion holds
  for this site, these assumed parameters and a 10-min/50 m resolution, and depends on perfect ephemeris knowledge.
- The soft-objective strategies do help on their own terms: vs shortest, `full` cut distance on >10 deg slopes by
  about 2.6 km per route for +460 m length, and raised sunlit time by about 7.5 points.

## Limitations
- 50 m planning cells; ~90 % of the 5 m pixels are interpolated. Rocks and small craters that would stop a real
  rover are invisible. Slope uncertainty is a few degrees near the 15 deg limit.
- Horizon limited to 300 km and 5 deg azimuth spacing; no Earthshine, thermal, or scattered light.
- Relay geometry uses the project frame without libration, while the Sun uses MOON_ME; two-body relay orbits.
- No localisation error, no replanning, no faults, constant speed, no waiting or hibernation actions, no
  direct-to-Earth link. Departure scheduling assumes a perfectly known ephemeris, and waiting is charged hotel power only (no solar credit).
- Results apply to one 16 km site and one epoch window.
