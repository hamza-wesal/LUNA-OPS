# LUNA-OPS product and code gap audit

Audit date 2026-12-11. Sources are local: project files (`file:line`, relative to `/home/hw/ResearchLab/LUNA-OPS`), fresh screenshots at 1920x1080 and 1366x768 in `/tmp/claude-1000/s/165364505930/scratchpad/shots/` (written `SH/` below; temporary, may be cleared), and measurements from throwaway scripts in `/tmp/claude-1000/s/165364505930/scratchpad/scripts/` run against a second server on port 8765. Headless Chrome used software WebGL, so browser timings are pessimistic. No project source, data or docs were modified. Ratings: effort S (under half a day), M (1-3 days), L (more); impact H/M/L. Effort estimates are the auditor's judgement.

Tags: **[BUG]** wrong or broken behaviour, **[UX]**, **[SCI]**, **[PERF]**.

## What looks or feels poor on each page

### Takeaway
It reads as a set of engineering panels, not a mission: the "integrated" view is a slideshow, the labs do not feed each other, several 3D scenes are visually weak or wrong, and newcomers get assumption bullets instead of explanation. No console errors appeared on normal page loads.

### Cited Findings

#### Cross-cutting
- **[BUG] H/M** The labs are disconnected. Rover Lab posts only `{request}`, never the constellation designed in Lunar Lab; Mission Control always uses `configs/mission.json`; Rocket Lab vehicle edits never reach the mission. [Source](frontend/src/pages/RoverLab.tsx:22), [Source](src/api/main.py:266)
- **[UX] M/M** Page state is lost on navigation (pages unmount; the URL hash holds only the page name). [Source](frontend/src/App.tsx:18)
- **[UX] M/H** No onboarding, glossary, tooltips or "what am I looking at". Explanation is 10-11.5 px grey assumption lists. [Source](frontend/src/styles.css), SH/1920_rocket_full.png, SH/1920_rover_full.png
- **[UX] S/M** Every page header shows a red "STALE catalogue ... median element age 58 h" chip, because anything older than 24 h is stale. A demo opens on a red warning. [Source](src/data_sources/celestrak.py:24), SH/1920_mission.png
- **[UX] M/M** At 1366x768: the mission timeline overflows horizontally (last phase cut off, 1145 px in 1114 px), the mission and rover timebars fall at or below the fold, and the Earth page's four analysis tabs are entirely below the fold. SH/1366_mission.png, SH/1366_earth.png, SH/1366_rover.png
- **[UX] S/M** Mouse wheel over any 3D view zooms and never scrolls the page (tested: scrollY stayed 0). With a viewport-sized 3D panel this traps the user. [Source](frontend/src/components/scene.ts:31)
- **[UX] S/L** Table rows and search results are mouse-only (`tr onClick`, `li onClick`), not keyboard reachable. [Source](frontend/src/components/ui.tsx:50)

#### 1. Mission Control
- **[UX] M/H** First load is a blank page with "Computing…" and six dashes; ready after 15.9 s on first visit (cold server, includes terrain grid 5.5 s and rover plan 8.6 s), 4.1 s warm. No skeleton or progress. SH/1920_mission_1s.png
- **[UX] L/H** "Play mission" is a 10-slide show at 4.5 s per phase, with no mission clock, speed control or spacecraft. [Source](frontend/src/pages/MissionControl.tsx:21)
- **[UX] M/H** Phases 1, 2, 3 show the identical static ascent chart; phases 5-8 show the identical looping Moon view. SH/sheet_m.png
- **[BUG] S/H** "Lunar arrival" (before relay deployment and landing) already shows all three relays with active links to the surface site. [Source](frontend/src/pages/MissionControl.tsx:84), SH/m4.png
- **[BUG] S/M** The rover animation is a free-running 18 s loop unrelated to the phase; "Mission completion" shows the rover back near the start. [Source](frontend/src/pages/MissionControl.tsx:92), SH/m9.png
- **[BUG] M/M** The event log mixes two different handover rules, so "surface" and "rover" rows disagree about which relay is active (surface: LR-3 to LR-1 at T+196.83 h; rover: LR-3 to LR-1 at T+199.05 h). [Source](src/lunar_orbit/service.py:59) (5 deg hysteresis), [Source](src/rover/mission.py:165) (hold until lost), SH/1920_mission.png
- **[UX] S/L** Internal keys leak into the log (`relay_deploy`, `->`); rows are not clickable and the highlighted phase is not scrolled into view. SH/1920_mission.png

#### 2. Earth Orbital Intelligence
- **[BUG] S/H** The time slider moves only the dots. At "+720 min preview" the inspector still says "Propagated to" the current time, with current lat/lon/altitude; the orbit track and pass table also ignore the offset. [Source](frontend/src/pages/EarthIntel.tsx:42), [Source](frontend/src/pages/EarthIntel.tsx:43), [Source](frontend/src/pages/EarthIntel.tsx:156), SH/e_offset.png (the API already accepts `t`)
- **[UX] M/H** Globe is unlit (no day/night terminator), 21,795 equal 2 px dots form a noise shell, no hover names, no density or trail modes, no camera follow. [Source](frontend/src/components/scene.ts:109), SH/1920_earth_full.png
- **[UX] S/M** Filtering to a high constellation (BeiDou, "29 shown") leaves an apparently empty globe; no auto-zoom or off-screen hint. SH/e_filter.png
- **[UX] M/M** Inspector is a raw state-vector dump (TEME/ECEF, BSTAR) with no plain-language summary. SH/1920_earth_full.png
- **[UX] M/M** Population tab is a wall of about 12 default Plotly charts (including eccentricity and RAAN histograms) with no takeaways; conjunction 3D relative-path plot is tiny with unreadable axes; parking report is a table. SH/e_pop.png, SH/e_traffic.png, SH/e_parking.png

#### 3. Rocket Design Lab
- **[UX] S/H** The ascent plot in inertial x-y shows the trajectory rising then curving down toward the surface line, which reads as a ballistic crash although the orbit succeeds. Plot altitude against downrange, or draw the full orbit. SH/1920_rocket_full.png
- **[BUG] S/H** A failed vehicle (payload 30 t: "NO ORBIT", perigee -2,017 km) still shows a successful translunar flight, arrival metrics and LOI Δv beside it. [Source](frontend/src/pages/RocketLab.tsx:61), SH/k_fail.png
- **[BUG] S/M** Changing "Parking alt km" refreshes the transfer but not the ascent, so "Δv margin after TLI" mixes a new transfer with a stale ascent. [Source](frontend/src/pages/RocketLab.tsx:61)
- **[UX] M/H** Transfer chart is static: no animation, no Moon at the encounter epoch (only "Moon at end", 10 h later), no sphere of influence, the path ends in an unexplained hook. SH/1920_rocket_full.png
- **[UX] M/M** No A/B comparison of vehicles, no presets of vehicles, no 3D, no export; six time-series plots share no hover cursor. SH/1920_rocket_full.png

#### 4. Lunar Orbital Lab
- **[UX] S/H** The Moon fills a small fraction of the viewport, and the site and coverage cap at the south pole (the whole point) are a few pixels. [Source](frontend/src/components/MoonGlobe.tsx:40), SH/1920_lunar_full.png
- **[UX] M/M** Orbit lines are 24 h Moon-fixed tracks, so they look like several misaligned, broken ellipses; Moon is flat-lit with no Sun, no Earth direction. SH/1920_lunar_full.png
- **[UX] M/M** Coverage metric saturates: sweep shows 100 % and 0 gap for every constellation of 2 or more at both inclinations, so the comparison table says almost nothing (only handover counts differ). [Source](frontend/src/pages/LunarLab.tsx:36)
- **[BUG] S/L** The "3 sat" preset is not the default 3-sat constellation (preset: mean anomaly 0/120/240, RAAN 0/90/0; default: 0/180/90, RAAN 0/0/90), so the "3" row is not the mission's set. [Source](frontend/src/pages/LunarLab.tsx:9), [Source](configs/mission.json)

#### 5. Autonomous Rover Lab
- **[BUG] S/H** Terrain has a visible stripe/grid artefact. The UI asks for a 256 grid from a 320 grid and the server decimates by nearest neighbour (drops every fifth row/column). A hillshade of the 320 cache is clean; the 256 version is striped. [Source](src/terrain/service.py:40), SH/hs.png, SH/1920_rover_full.png. Fix: request 320 or area-average.
- **[BUG] S/H** Start/goal are silently snapped to the largest connected region, but the pins stay where the user clicked, so the route starts kilometres from the green pin. The only notice is a row in the bottom events table. [Source](frontend/src/pages/RoverLab.tsx:49) (uses requested, not `plan.data.start`), [Source](src/rover/mission.py:87), SH/r_after.png
- **[BUG] S/H** With `max_slope_deg=3`, both endpoints are snapped into one tiny patch: requested about 8 km apart, planned about 250 m apart (`start [0.648,0.214]`, `goal [0.664,0.205]`), reported as `found` with no error. [Source](src/rover/mission.py:87)
- **[UX] S/H** Between picking a pin and pressing "Plan routes", old routes remain drawn with new pins, with no "stale" cue; two toolbar modes instead of draggable pins. SH/r_picked.png
- **[BUG] S/M** Battery goes negative and keeps being plotted and shown (for example -2,357 Wh) instead of stopping at depletion. [Source](src/rover/mission.py:126), SH/r_after.png
- **[UX] S/H** No departure-time control, although the API supports `start_offset_h`/`start_utc` and departure timing is the only lever the experiments found to matter. [Source](src/rover/service.py:74)
- **[UX] M/H** Illumination and relay overlays are time averages; shadows never move with the playhead although horizons and Sun model exist. The 3D light is a fixed arbitrary direction. [Source](frontend/src/components/TerrainView.tsx:55)
- **[UX] S/M** No scale bar, north arrow or stated 1.6x vertical exaggeration; roughness, illumination and comm colour bars say only "low/high". [Source](frontend/src/components/TerrainView.tsx:31), [Source](frontend/src/pages/RoverLab.tsx:52), SH/sheet_r.png
- **[UX] S/L** Relay overlay is uniformly cyan (100 % everywhere) in the default scenario, so it looks broken. SH/r_Relay.png
- **[UX] S/M** A raw Python dict (`{'frequency_hz': 2250000000.0, ...}`) is printed in the UI. [Source](src/rover/service.py:123), SH/1920_rover_full.png
- **[UX] S/M** "Net energy Wh" is consumption minus solar, so negative is good; unexplained in the UI. Twelve-column table with no highlighting of best values; no weight explanations. SH/1920_rover_full.png
- **[BUG] S/L** Hazard overlay is fixed at 15 deg whatever the user's max slope (documented in handover). [Source](src/terrain/service.py:57)

#### 6. Mission Analytics
- **[UX] M/H** It is a markdown file dumped into a panel next to unreadably small white matplotlib thumbnails on a dark UI; no interactive charts, no figure captions, headline not visualised. [Source](frontend/src/pages/Analytics.tsx:18), SH/1920_analytics.png, SH/a_1.png
- **[UX] S/M** Developer artefacts visible: file names as captions, column names such as `stage2_prop_t`, `remaining_dv_ms`, values `True`. SH/a_1.png
- **[UX] S/L** Lightbox closes only on click (no Escape, no next/previous). [Source](frontend/src/pages/Analytics.tsx:25)

### Inferences
- The "there's a lot to improve" reaction most plausibly comes from the first screen (slow, static, slideshow playback), the striped grey terrain, and the lack of cause and effect between pages. This is judgement, not user data.
- The visual system is coherent (consistent dark theme, REAL/SIM tags); the weaknesses are hierarchy, narrative and scene quality more than styling.

### Gaps
- No test on a real GPU, real display, touch device or screen reader. Frame rate was not measured.
- Orbit drag/zoom feel and the CelesTrak "Refresh catalogue" button were not exercised (no network fetch was triggered).

## Which interactions are missing

### Takeaway
There is no shared mission clock, no carry-over of a user's design between pages, no comparison and almost no export. These matter more than new modules.

### Cited Findings
Present today: sliders for Earth time offset, lunar step and rover fraction; click-to-pick satellite; click-to-set rover start/goal; orbit-drag; analytics raw file links. [Source](frontend/src/pages/EarthIntel.tsx:98), [Source](frontend/src/pages/RoverLab.tsx:49), [Source](frontend/src/pages/Analytics.tsx:23)

| Missing | Effort | Impact |
|---|---|---|
| Global mission clock with play, pause, speed (1x to 10,000x), UTC readout, driving every scene and chart cursor | L | H |
| Scenario store: vehicle, constellation, rover and route chosen in labs feed Mission Control | M | H |
| Departure-time slider in Rover Lab, plus a "coverage vs departure" strip chart | S | H |
| Draggable start/goal pins, hover readout (lat/lon, slope, light, link), snapped-position marker, reachable-region shading | M | H |
| Camera presets and follow (rover chase, satellite follow, south-pole view, GEO view) | M | H |
| Hover tooltips in all three 3D scenes | M | M |
| A/B comparison (pin a run: vehicle, constellation, route) with delta columns | M | M |
| Export: CSV/GeoJSON route, JSON scenario, PNG of scenes and charts (Plotly mode bar is disabled, [Source](frontend/src/components/ui.tsx:61)) | S | M |
| Shareable URL state; progress and cancel for long plans | M | M |
| Guided tour or "story mode" for newcomers | M | H |
| 2D top-down map toggle for the rover (planning is easier than on a tilted mesh) | M | M |

### Inferences
- A clock plus scenario store is the structural change that turns six dashboards into a "digital twin".

### Gaps
- No user research on which interactions the user actually wants.

## What is physically simplified or scientifically weak

### Takeaway
The most damaging weaknesses are internal consistency, not fidelity: the mission "succeeds" without enough Δv for lunar orbit insertion, relays appear for free, and Earth is absent from lunar comms. Several fixes are cheap.

### Cited Findings
- **[SCI/BUG] S/H** Upper-stage ideal Δv margin after TLI is 706 m/s but LOI needs 889 m/s, and the 4 t payload has no modelled propulsion. The timeline checks only the TLI margin and reports LOI, landing and completion. Descent is not budgeted at all. [Source](src/mission/timeline.py:60), [Source](src/mission/timeline.py:71), SH/1920_mission.png. Documented as a limitation ("LOI and landing are not budgeted", `docs/limitations.md`) but not shown as a mission failure or warning in the UI.
- Transfer is planar, circular Moon, impulsive, with the Moon phase solved rather than taken from an ephemeris; DE421 is already loaded for the Sun. [Source](src/mission/transfer.py), [Source](src/terrain/sun.py:36). M-L/M
- Descent and landing is a one-hour placeholder; relay deployment Δv, mass and phasing are not modelled. [Source](src/mission/timeline.py:78), [Source](docs/limitations.md). L/M
- Relays: two-body Kepler (optional J2), no Earth tide, spherical Moon, no libration. [Source](src/lunar_orbit/constellation.py:1). M/H
- Relay orbit elements are pinned to the surface epoch (inertial frame equals MCMF at t=0), so changing the scenario date changes sunlight but not relay geometry relative to the site. [Source](src/common/lunar_frame.py:9). S/M
- No Earth link: no direct-to-Earth option and no relay backhaul ("no ... Earth backhaul"). [Source](src/rover/comm.py:3). M/H
- Link budget never binds for the default orbit: margin is 6.6 dB at 5,000 km, 2.5 dB at 8,000 km, 0.5 dB at 10,000 km (computed from `link_margin_db`), while a visible satellite in the 500 x 8,000 km orbit is at most about 9,600 km away. "Link" is therefore pure geometry. [Source](src/rover/comm.py:16). S/M
- Rover: constant speed, constant `solar_w` times lit fraction regardless of panel azimuth, no thermal, no waiting or recharging, no slip dependence beyond a constant Crr. [Source](src/rover/energy.py), [Source](src/rover/mission.py:123), [Source](src/rover/service.py:19). M/H (waiting), M/M (thermal)
- 8-connected A* produces visible staircase routes, which also charge turn time and turn energy. [Source](src/rover/planner.py:39), [Source](src/rover/mission.py:109), SH/1920_rover_full.png. M/M (any-angle search such as Theta*, or path smoothing with re-check)
- Time-dependent search keeps one label per cell, so light/comm-aware routes are approximate; the UI also uses 15-min bins and 100 m link sampling. [Source](src/rover/planner.py:6), [Source](src/rover/service.py:41). M/M
- Terrain: 50 m planning grid, about 90 % of 5 m pixels interpolated, slope error 1.5-2.5 deg, hard 15 deg cut (62 % of terrain passable at 15 deg; 31 % at 10 deg with only 5 of 36 pairs connected). [Source](docs/limitations.md), [Source](outputs/rover/SUMMARY.md). M/M (propagate DEM uncertainty by Monte Carlo)
- Surface epoch has Sun below 1 deg and 36 % lit; the best 72 h window found (2027-09-30, 52 %) was never run. [Source](outputs/rover/SUMMARY.md). S/M
- Rocket: planar, constant Isp and thrust (no sea-level value), constant Cd, no J2 or winds. [Source](src/rocket/service.py:15), SH/1920_rocket_full.png. M/L
- Conjunction screen has no covariance, so no collision probability (honestly stated). [Source](docs/limitations.md). L/L

Cheapest fixes with the biggest gain, in order: (1) Δv ledger across TLI, LOI, descent with red/green status (S); (2) direct-to-Earth link from DE421 plus terrain horizon, which reuses `elevation_gridaz` and `horizon_at` (M); (3) wait/recharge action in the planner (M); (4) path smoothing (S-M); (5) Earth third-body term in a numerical relay propagator to show drift (M).

### Inferences
- The reported losses (drag 22 m/s, steering 607 m/s) look unusually low and unusually high respectively compared with the auditor's general knowledge of launchers; a reviewer may question them. Not verified against a source.
- A planar Earth-Moon-plane transfer cannot show how the vehicle reaches a south-polar landing or the relay orbit planes; a reviewer will see the transfer and surface segments as unconnected.

### Gaps
- No independent validation of any model against GMAT, published trajectories or flight data was done in this audit. Test files were not re-run.

## Why the research question gave a null result and how to make it informative

### Takeaway
The experiment could not have returned a meaningful positive: in the tested relay setups, location barely changes the link, so even a perfect planner has almost nothing to gain. A direct-to-Earth link, where Earth sits on the horizon, is strongly location-dependent and gives a fair test.

### Cited Findings
- Reported route-only gains: +0.07 to +0.64 points of linked time; 3 relays at 10 deg is 100 % everywhere, so routes are unchanged. [Source](outputs/rover/SUMMARY.md)
- Auditor's upper-bound check (4,424 sampled passable cells, 96 h, 20 min steps; a rover allowed to be at any sampled cell at each instant). [Source](/tmp/claude-1000/s/165364505930/scratchpad/scripts/diag.py)

| Case | Mean availability % | "Anywhere on site" oracle % | Mean gain from best cell within 1 km, points |
|---|---|---|---|
| 1 relay, mask 0 (terrain) | 74.4 | 77.4 | 1.29 |
| 1 relay, mask 5 | 73.2 | 74.3 | 0.67 |
| 1 relay, mask 10 | 71.5 | 71.9 | 0.20 |
| 1 relay, mask 20 | 64.5 | 64.6 | 0.02 |
| 2 relays, mask 10 | 97.5 | 97.6 | 0.11 |
| 1 relay 100 x 100 km polar, mask 0 | 8.4 | 10.8 | 0.87 |
| 1 relay 500 x 500 km polar, mask 0 | 19.1 | 21.6 | 1.03 |
| Direct to Earth, one month (8 h steps) | 23.1 | 51.2 | 13.24 |
| Direct to Earth, first 72 h of scenario (2 h steps) | 41.7 | 100.0 | 23.34 |
| Direct to Earth, days 7-10 | 51.1 | 100.0 | 27.72 |
| Direct to Earth, days 14-17 and 21-24 | 0.0 | 0.0 | 0.00 |

- Terrain horizon over all azimuths and cells: median 3.84 deg, 90th percentile 10.56 deg, max 20.16 deg; only 12 % of (azimuth, cell) combinations exceed the 10 deg mask. [Source](/tmp/claude-1000/s/165364505930/scratchpad/scripts/diag.py)
- Earth elevation at the site ranged -7.5 to +6.2 deg over the month (same script), i.e. within the range of local horizons.
- The planner cannot wait or change speed, so its only timing lever is path length; the project's own summary notes the blackout-minute reduction comes with shorter routes. [Source](src/rover/service.py:19), [Source](outputs/rover/SUMMARY.md)
- The departure-timing arm charges hotel load while waiting but gives no solar credit, which biases its energy cost upward. [Source](experiments/run_rover.py:102)
- Relay cases used one fixed orbit family and phasing (subsets of the three default satellites). [Source](experiments/run_rover.py:43)

### Inferences
- Why: the site is 16 km across (about 0.5 deg of lunar arc), so relay elevation is nearly identical everywhere; only terrain masking differs, and a 5-10 deg mask sits above most horizons. Gaps are set by orbit phase, which is global.
- "No material benefit" is a correct statement about this setup but should be reframed as "benefit is bounded by spatial controllability", which is itself a publishable-style result if swept systematically.
- Blackout minutes confound route duration with connectivity; use linked fraction, longest outage, or data volume at fixed mission deadline.

Proposed design, fixed before running (avoids cherry-picking):
1. Primary hypothesis: planner gain scales with spatial controllability C (oracle gain computed as above), measured before any planning. Report every cell of the grid, including C near 0.
2. Factors: link type {relay, direct-to-Earth, either}; relay count {1,2,3}; mask {terrain only, 5, 10 deg}; at least 20 random relay RAAN/mean-anomaly draws; departures sampled uniformly across a full lunar month (not only good Earth windows) and several seasons for sunlight; several PGDA 5 m south-polar sites, not only Site01; seeded start/goal pairs stratified by distance.
3. Planner: time-expanded search over (cell, time) with a wait action and battery state or multi-label pruning, so route shaping, waiting and joint planning are compared like for like. Include an oracle upper bound and the comm-blind baseline.
4. Declare a minimum meaningful effect in advance (for example 2 points linked time or 10 min longest outage), with paired bootstrap CIs clustered by pair and by constellation draw.
5. Account for solar input and hotel load during waits identically in all arms.
6. Robustness: repeat on perturbed DEMs (the stated slope error), because horizon masking near grazing Earth angles is sensitive to elevation noise.

Effort: oracle map and direct-to-Earth link S-M; time-expanded planner M; multi-site sweep M (data download plus horizon cache per site). Impact H.

### Gaps
- The oracle figures are upper bounds from a sampled grid, ignoring travel feasibility, slope connectivity over time, sunlight and energy. They are not planner results.
- Direct-to-Earth here is geometry only (Earth centre above local horizon); no station visibility, link budget or antenna model.
- Other sites were not downloaded or tested.
- No literature search was done (local audit by assignment).

## Actual bugs, slow endpoints and broken behaviour

### Takeaway
Normal endpoints are mostly fast; the problems are rover planning latency, first-load cost, and animation timers that saturate the browser main thread. Input validation largely holds.

### Cited Findings
- **[PERF] S-M/H** Playing animations saturate the main thread: Lunar Lab 100 % playing vs 6 % paused; Rover Lab 100 % vs 6 %; Mission Control rover phase 98 %; ascent phase with a static chart 16 %. Headless software GL, 1366x768; the paused scene still renders WebGL each frame, so the difference is the timer-driven work. [Source](/tmp/claude-1000/s/165364505930/scratchpad/scripts/perf.py)
- Cause visible in code: timers every 50-90 ms set React state; `Plot` calls `Plotly.react` whenever the `data`/`layout` object identity changes (every render); Mission Control passes a new `routes` array each tick so route geometry is rebuilt; the rover mesh is disposed and recreated each frame. [Source](frontend/src/components/ui.tsx:56), [Source](frontend/src/pages/MissionControl.tsx:76), [Source](frontend/src/pages/RoverLab.tsx:25), [Source](frontend/src/components/TerrainView.tsx)
- Endpoint timings (seconds; cold = fresh server process):

| Endpoint | Cold | Warm | Payload (uncompressed) |
|---|---|---|---|
| `/api/terrain/grid?size=256` | 6.02 | 0.47 | 1.80 MB |
| `/api/mission` | 4.86 | 0.00 | 0.01 MB |
| `POST /api/rover/plan` default | 4.11 | 3.85-4.20 (changed request) | 0.06 MB |
| `POST /api/rover/plan` corner to corner | - | 8.68 | 0.15 MB |
| `POST /api/rover/plan` speed 0.02 m/s | - | **26.65** | 0.06 MB |
| `/api/traffic/screen` (400 objects, 24 h) | 1.46 | 1.42 | 0.01 MB |
| `/api/orbit/status` | 0.93 | 0.01 | small |
| `/api/orbit/objects` | 0.39 | 0.47 | 3.26 MB |
| `/api/orbit/positions` (re-fetched every 15 s) | 0.25 | 0.28 | 1.64 MB |
| `/api/rocket/simulate` | 0.70 | 0.62 | 0.08 MB |
| `/api/traffic/socrates` | 0.80 | 0.38 | 0.12 MB |

- **[PERF] S/M** All heavy endpoints share one lock, so a long rover plan blocks rocket, transfer, screening and mission requests; sliders fire requests with no debounce. [Source](src/api/main.py:34), [Source](frontend/src/pages/RocketLab.tsx:61) (the blocking is from code reading, not load-tested)
- **[PERF] S/M** Rover plan clears illumination and link caches on every request, so changing only weights recomputes everything. [Source](src/rover/service.py:90)
- **[PERF] M/M** JS bundle is 5.6 MB in one chunk (`frontend/dist/assets/index-CzUJSsOY.js`, 5,616,874 bytes). Code-split Plotly and Three.
- Confirmed bugs (details above): inspector/track/passes ignore time slider; pins do not match snapped route; absurd snap at small max slope; negative battery; relays before deployment; completion animation unrelated; conflicting handovers; failed rocket still flies to Moon; stale ascent margin; terrain striping; "3 sat" preset mismatch.
- Validation probes behaved: zero thrust, negative propellant, zero Isp, malformed constellation and unknown catalogue ID returned 400/404 with messages. Rover speed 0 in the UI shows "invalid rover parameters" without saying which field or range. [Source](src/rover/energy.py:34), SH/r_speed0.png
- `/api/orbit/profile` accepted a one-year window and returned quickly (200, 0.02 s); whether it is silently truncated or coarsely sampled was not checked. [Source](src/api/main.py:131)

### Inferences
- Fixing the render loop (animate in `requestAnimationFrame` with refs, memoise plot data, move a cursor shape instead of redrawing) is probably the single best "feels better" change.
- On a real GPU the percentages will be lower, but laptop fan noise and stutter are likely.

### Gaps
- No load or concurrency test, no memory-leak check across repeated page switches, and the existing test suite was not re-run.
- Note for the coordinator: a LUNA-OPS server started 2026-12-09 was already listening on port 8000 before this audit; it was left running. `scripts/stop.sh` was deliberately not used because its `pkill` would also kill that one; only the auditor's own port-8765 process was stopped.

## Ranked top-20

Ranked by impact per effort, weighted towards what a first-time user and a reviewer hit first.

| # | Item | Type | Effort | Impact |
|---|---|---|---|---|
| 1 | Fix terrain striping (serve 320 or area-average); add hillshade, real Sun light, scale bar, north arrow, exaggeration label | BUG/UX | S | H |
| 2 | Fix the render loop that pegs the main thread (refs + rAF, memoised plots, no per-tick geometry rebuild) | PERF | S-M | H |
| 3 | Time slider must drive inspector, track and passes | BUG | S | H |
| 4 | Rover endpoints: show snapped position, draggable pins, refuse or warn on large snaps, mark routes stale | BUG/UX | S-M | H |
| 5 | Δv ledger (TLI, LOI, descent) with honest failure/warning; stop showing transfer success for a failed ascent | SCI/BUG | S | H |
| 6 | Mission Control phase truthfulness: no relays before deployment, rover tied to phase, one handover rule | BUG | S | H |
| 7 | One mission clock with play and speed that animates ascent, transfer, orbit, relays, rover and chart cursors | UX | L | H |
| 8 | Scenario store so lab designs flow into rover and Mission Control | UX | M | H |
| 9 | Newcomer layer: landing narrative, "what to notice" per page, tooltips, glossary; move assumption walls into drawers | UX | M | H |
| 10 | Redesign the research experiment around controllability with a direct-to-Earth link and oracle bound | SCI | M | H |
| 11 | Time-expanded planner with wait/recharge | SCI | M | H |
| 12 | Departure-time slider and time-varying shadows/link overlays in Rover Lab | UX | S-M | H |
| 13 | Camera: pole-framed larger Moon, follow modes, regime zoom presets; clearer orbit trails | UX | S-M | H |
| 14 | First load: precompute/warm mission, terrain and plan at startup; skeletons and progress | PERF/UX | S | M |
| 15 | Rocket plot readability (altitude-downrange or full orbit) and animated transfer with Moon at encounter | UX | S-M | M |
| 16 | Analytics page: native interactive charts with one headline figure and plain conclusions | UX | M | H |
| 17 | Earth globe: terminator, hover names, density control | UX | M | M |
| 18 | 1366x768 layout: compact timeline, shorter 3D panels, visible tabs, no wheel trap | UX | S-M | M |
| 19 | Rover correctness polish: clamp battery at depletion, named validation errors, labelled colour bars, hazard follows max slope, no raw dict | BUG/UX | S | M |
| 20 | Compare and export (pin runs; CSV/GeoJSON/PNG; shareable URL) | UX | M | M |
