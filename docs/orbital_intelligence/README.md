# Orbital intelligence (orbit, data_sources, space_traffic)

**What this is:** SGP4 propagations of public CelesTrak GP mean elements. It is not GPS
telemetry, not operator ephemerides and not an operational space-safety product.

## Run
    . ./env.sh
    python experiments/run_orbit.py            # cached data -> outputs/orbit/
    python experiments/run_orbit.py --refresh  # fetch whatever the policy allows first
    python -m pytest tests/orbit -q            # offline

Service functions follow `docs/interfaces.md` (`orbit/service.py`, `space_traffic/service.py`).

## Data
| item | source | minimum re-request interval |
|---|---|---|
| GP groups active, stations, gnss, weather, oneweb, 3 debris clouds | `gp.php?GROUP=...&FORMAT=CSV` | 2 h |
| rocket bodies | `gp.php?NAME=R%2FB` (no such group exists) | 2 h |
| object type, owner, ops status | `pub/satcat.csv` | 12 h |
| conjunction report | `SOCRATES/sort-minRange.csv` | 14 h |
| ISS transmitters (experiment only) | SatNOGS DB API | cached permanently |

- Cache: `data/raw/orbit/<name>.csv` with `<name>.csv.meta.json` (url, retrieved_utc, bytes,
  error). Any non-200 answer stops all CelesTrak requests for 2 h; nothing is retried.
  A person should read `_cooldown.json` before trying again.
- Freshness: a source is `stale` when older than 24 h or its last refresh failed. Services
  only read the cache; `refresh()` is the only call that fetches GP data.
- `starlink` is derived by name from `active` (CelesTrak asks users not to download
  overlapping groups). `cosmos-1408-debris` is no longer listed by CelesTrak.
- IDs are strings everywhere. Five-digit numbers ran out in 2026, so TLE format is not used.
  python-sgp4 stores IDs in Alpha-5 form (ceiling 339999); above it the propagator gets a
  placeholder 0 and the true ID stays in our table (`data_sources/omm.py`).

## Methods and conventions
- **Propagation:** SGP4 with WGS-72 constants (as the elements are fitted), `SatrecArray`.
- **Frames:** SGP4 gives TEME. TEME -> ECEF is a GMST (IAU 1982) rotation with UT1 = UTC and
  no polar motion (strictly PEF). Errors: below 0.5 km from UT1-UTC, about 10 m from polar
  motion. `v_ecef = R v_teme - w x r_ecef`. `speed_inertial` is `|v_teme|`.
- **Geodetic:** WGS-84, iterative. **Look angles:** topocentric ENU, azimuth clockwise from
  north, no refraction or terrain.
- **Doppler:** `df = -f vr / c`, `vr` positive when receding; first order, one way.
- **Passes:** 20 s sampling, bisection for rise/set. Grazing passes shorter than 20 s can be
  missed. GEO objects appear as one pass spanning the window.
- **Derived orbit values:** from mean motion and eccentricity (two-body); altitudes are above
  6378.137 km, so they differ by some km from geodetic height.
- **Regimes:** LEO apogee < 2000 km; GEO a within 200 km of 42164 km and e < 0.1; HEO
  e >= 0.25; MEO perigee >= 2000 km and below GEO; otherwise OTHER.
- **Type:** SATCAT `OBJECT_TYPE`, falling back to the name. **Constellation:** name matching.

## Conjunction screen (educational only)
1. Propagate a bounded subset (at most 3000; larger selections are thinned evenly) every 30 s.
2. `cKDTree.query_pairs` with radius threshold + 16 km/s x 15 s.
3. Keep pairs whose straight-line closest approach is below threshold + 5 km.
4. Refine each with bounded scalar minimisation of the SGP4 separation.
Pairs within 1 km and 0.01 km/s (docked modules) are excluded and counted.

**No collision probability is computed**: public GP data carry no covariance. Miss distances
inherit element errors of kilometres. A listed event is not a warning; no event is not
clearance. SOCRATES maximum probability is shown as published (an upper bound under
assumed covariance shape).

SOCRATES comparison (`outputs/orbit/06_socrates_comparison.*`) is not like-for-like: the
report was computed from older element sets than the cached GP files. See SUMMARY.md.

## Limitations
- Population covers only the listed groups. Debris is three historical fragmentation clouds;
  most catalogued debris and all untracked debris are missing. Density figures are lower bounds.
- Element age, manoeuvres (especially electric propulsion) and drag dominate error.
- Some GP epochs lie in the future relative to retrieval; they are used as published.
- Parking-orbit report counts band overlap, not collision risk or orbital lifetime.
