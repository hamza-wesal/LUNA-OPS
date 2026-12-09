# LUNA-OPS: A Live Orbital Intelligence and Autonomous Lunar Mission Digital Twin

*Technical report. Software version of 2026-12-09. Educational and research software; not flight-qualified.*

## 1. Abstract

LUNA-OPS is a locally running, reproducible platform that links five engineering domains in one scenario: live Earth orbital
intelligence from public catalogue data, a configurable multistage rocket ascent, a planar Earth-to-Moon transfer, a hypothetical
lunar relay constellation, and an autonomous rover planning routes on real NASA lunar elevation data. The Earth component ingests
21,795 catalogued objects from CelesTrak (retrieved 2026-12-08 22:50 UTC) and propagates them with SGP4. The rover component plans on a real LOLA
south-pole DEM (PGDA Site01, 16 km square, 50 m planning grid). We use the platform to test one question:
*does jointly optimising rover motion and orbital relay availability improve mission-level connectivity and resource efficiency?*
Across 36 seeded start and goal pairs, three departure times and five relay cases, adding relay visibility to the route cost gave at most
+0.6 percentage points of linked time. The apparent reduction in blackout minutes came mainly with shorter routes over steeper ground and about 8 to 77 Wh more
net energy. Choosing a departure delay raised linked time by 1 to 12 points but cost 349 to 527 Wh of net energy, and it is not a like-for-like comparison.
With three relays at a 10 degree mask, availability was already 100 %, leaving nothing to optimise. This is a negative result for route
shaping at one site under assumed rover and radio parameters. It is not a general claim. The software has 80 automated tests, and every
reported number comes from a stored script run.

## 2. Introduction

Lunar south-pole exploration depends on three things that are normally studied separately: getting there, communicating once there,
and moving safely across low-sun terrain. Mission-design tools handle trajectories. Space situational awareness tools handle Earth orbit. Rover planning
papers handle terrain. LUNA-OPS puts a small version of each in one open, inspectable pipeline so that couplings between them can be tested
instead of assumed.

## 3. Motivation

* Public orbital data are widely misrepresented as live tracking. A teaching platform should show exactly what is data, what is propagation, and how old each is.
* Relay-aware surface operations are an active planning topic (LunaNet, Moonlight), but open, reproducible testbeds for it are scarce.
* A negative or small result, honestly reported with paired statistics, is more useful to a student than a demonstration that always succeeds.

## 4. Related work

Section-by-section sources are in `docs/research/literature_review.md` (24 sources; 17 DOIs re-verified on Crossref).
SGP4 and its public implementation follow Vallado et al.; GP data formats and the move beyond five-digit catalogue numbers follow CelesTrak documentation.
Conjunction screening reports follow SOCRATES Plus and Alfano's maximum-probability method. Frozen elliptical lunar orbits follow Ely and Ely and Lieb,
with the frozen condition taken from a 2026 preprint by Park, Howell and Brack. Terrain and illumination data follow Barker et al. and Mazarico et al.
Rover planning draws on Hart et al. (A\*), Tompkins et al. (mission-level planning), Lamarre et al., Santra et al. and Chen et al.
High-fidelity alternatives (NASA GMAT, NAIF SPICE, Orekit, STK) exceed LUNA-OPS in fidelity; we did not compare against them.

## 5. Research question and hypotheses

*Does jointly optimising rover motion and orbital relay availability improve mission-level connectivity and resource efficiency?*
H1: weighting relay visibility in the route cost raises linked time and cuts blackout. H2: it does so without a resource penalty.
H3: the effect grows when the relay geometry leaves gaps that differ across the site. A full-coverage case acts as a control. We did not assume any hypothesis would hold.

## 6. System architecture

Domain services in Python (`orbit`, `space_traffic`, `rocket`, `lunar_orbit`, `mission`, `terrain`, `rover`) return JSON-safe values under a frozen interface
(`docs/interfaces.md`). A FastAPI layer binds to localhost, validates inputs and serialises heavy jobs. A React, TypeScript, Three.js and Plotly
front end provides six pages: Mission Control, Earth Orbital Intelligence, Rocket Design Lab, Lunar Orbital Lab, Autonomous Rover Lab, and Mission Analytics.
Every panel is labelled as real data or simulation. The real Earth catalogue and the hypothetical lunar constellation share no propagator or data path.

![Mission Control](screenshots/mission.png)

## 7. Live orbital intelligence

**Data.** CelesTrak GP data in OMM-keyword CSV form (never fixed-width TLE), plus SATCAT types and the SOCRATES Plus report, were downloaded once at
2026-12-08 22:50 to 22:51 UTC and cached with a metadata sidecar. The code enforces CelesTrak's two-hour re-request rule. The merged catalogue holds 21,795 objects
(16,929 payloads, 2,170 rocket bodies, 2,696 debris); element epochs run from 2026-11-09 to 2026-12-12 with a median age of 11.4 h at retrieval.
Catalogue numbers are strings, and the largest is 101581.

**Propagation.** SGP4 (WGS-72 constants) via vectorised `SatrecArray` gives TEME states. TEME is rotated to Earth-fixed with the IAU-82 GMST, assuming UT1 = UTC and
no polar motion (error below about 0.5 km), and Earth-fixed velocity subtracts the rotation term. Geodetic coordinates use WGS-84. An independent review
cross-checked GMST against Skyfield (0.0003 degrees) and passes against Skyfield (rise and set elevation within 0.04 degrees).
Propagating all 21,795 objects takes about 0.03 s once loaded.

**Honesty about "live".** The dashboard states "Latest available public orbital data, propagated to current UTC time" and shows source, retrieval time, element epoch, propagation time and
data age for each object. It does not claim GPS telemetry.

![Earth orbital intelligence](screenshots/earth.png)

**Population analytics (descriptive, not collision probability).** LEO holds 19,788 objects, HEO 791, GEO 649, MEO 349. Starlink accounts for 11,165 and OneWeb 651.
The busiest altitude and inclination cell is 450 to 500 km at 50 to 55 degrees (3,823 objects). The densest 50 km shell is 450 to 500 km with 336.6 objects per 10^9 km^3,
against 41.0 for 350 to 400 km. Debris covers only three fragmentation clouds plus catalogued rocket bodies, so these are lower bounds.

**Passes and Doppler.** For a 10 degree mask over 72 h, Delhi sees 10 ISS passes (mean 320 s) and 11 NOAA-20 passes (mean 518 s); Svalbard sees none of the ISS (inclination 51.6 degrees)
but 37 NOAA-20 passes. A Doppler example for an ISS pass over Delhi (maximum elevation 72.7 degrees) uses 435.4 MHz taken from a community SatNOGS listing, flagged as unverified on air,
and spans +9.84 to -9.84 kHz with sign convention Δf ≈ -f·vr/c, vr positive when receding.

**Conjunction awareness.** SOCRATES Plus rows (199,398 published) are shown unchanged, with docked and co-orbiting pairs (relative speed below 0.1 km/s) hidden and counted.
A local educational screen with a KD-tree and closest-approach refinement, run on 1,500 thinned active objects for 24 h at 5 km, found 326 approaches among 1,124,250 possible pairs in about 6 s. Against SOCRATES,
61 of 150 of its closest pairs were recovered within 10 km and 120 s (median range difference 1.9 km among recovered pairs). This is a consistency check, not a validation: no pair had identical element epochs.
No collision probability is computed, because public elements lack covariance.

## 8. Rocket mission simulation

A planar point-mass ascent integrates gravity, thrust with mass flow from thrust over Isp·g0, US 1976 atmosphere drag, staging and fairing jettison, with gravity-turn and closed-loop upper-stage guidance.
The default illustrative two-stage vehicle (4 t payload) reaches a 195 by 205 km orbit at 7,784 m/s. Ideal Tsiolkovsky Δv is 12,734 m/s; used Δv is 8,872 m/s with gravity, drag and
steering losses of 868, 22 and 607 m/s, and the loss accounting closes to 0.0 m/s. Maximum dynamic pressure is 35.6 kPa. Sweeps show that payload up to about 20 t still reaches orbit and 24 t does not, that at equal total stage mass one stage cannot reach orbit
while two and three can (remaining Δv 3,005 and 4,343 m/s), and that raising the parking orbit from 200 to 600 km turns the Δv margin after trans-lunar injection from +706 to -719 m/s.

![Rocket Design Lab](screenshots/rocket_full.png)

**Transfer.** A planar Earth plus circular-Moon model integrated with RK4 (convergence checked) gives TLI Δv 3,150 m/s (Hohmann reference 3,131 m/s), 74.0 h flight, arrival v∞ 1.01 km/s and
lunar orbit insertion 889 m/s at 100 km. The outcome is extremely sensitive: a -0.5 m/s error moves perilune from 100 km to impact, and a 0.5 degree departure phase error turns a 100 km perilune into an impact.
The nominal case is a tuned design point and not a navigation solution. LOI and landing are not budgeted against the vehicle.

## 9. Lunar constellation design

Hypothetical relays use Moon-centred Keplerian propagation (never SGP4) with an optional secular J2 term, in the Moon-fixed frame defined in `src/common/lunar_frame.py`.
The default set is three satellites at 500 by 8,000 km, inclination 52.85 degrees (the frozen condition for e = 0.626) and argument of perigee 90 degrees. With a 10 degree mask it gives 100 % availability at the south-pole
site, no gaps and about 6.3 handovers per day, with a grid mean of 99.83 % and worst cell 95.68 %. At a 30 degree mask the grid mean falls to 83.78 % while the site stays at 100 %.
A single relay gives 72.5 % site availability with 15 gaps and a longest gap of 3.25 h. Three 1,000 km circular polar satellites give only 68.8 %, 142 short gaps.
A 90-day side study shows that a polar variant of the same ellipse would see eccentricity rise from 0.63 to 0.79 and perilune fall below the surface under Earth perturbation, while the 52.85 degree orbit stays near 0.63 to 0.65 and above 377 km.
The service propagator omits Earth tides, so results hold over days.

![Lunar Orbital Lab](screenshots/lunar.png)

## 10. Lunar terrain processing

The terrain is the NASA PGDA LOLA 5 m product for Site01 (connecting ridge), a 16 by 16 km GeoTIFF centred near 89.46 S, with elevation from -517 to +1,958 m. Polar stereographic tags (sphere radius 1,737.4 km)
were verified against corner coordinates, and the DEM matches the independent PDS LOLA 240 m GDR product to a median 0.4 m (standard deviation 4.4 m). About 90 % of the 5 m pixels are interpolated and slope errors are 1.5 to 2.5 degrees (Barker et al.),
so the data are real but small features are not resolved. We block-average to a 320 by 320 grid at 50 m. Slope uses a central difference over 50 m, roughness is the RMS residual of the 5 m pixels about a fitted plane, and the hazard mask is slope above 15 degrees.
Sun direction comes from DE421 and the lunar orientation kernel, with a 72-azimuth ray-marched terrain horizon out to 300 km using the 240 m GDR. At the configured surface epoch (2027-01-12) the Sun is 0.79 degrees above the horizon at the site centre
and about 36 % of passable terrain is lit; 2027-09-30 would give 52 % for this site.

![Terrain overlays](../outputs/rover/terrain_overlays.png)

## 11. Autonomous rover navigation

An 8-connected A\* with an octile heuristic searches this cost on each edge of length L with arrival time t:
`c = L(f_i+f_j)/2 + w_climb·max(0, Δz)/Crr + L[w_shadow(1 - lit(t)) + w_comm(1 - link(t))]`, where `f = 1 + w_slope·min(slope/slope_max,1)^2 + w_rough·min(roughness/1 m, 2)`.
With static costs the heuristic is admissible, and A\* matched Dijkstra and networkx to 1e-12 while expanding 7,050 nodes against 25,157. Time-varying light and link terms use one label per cell in 10 minute bins, which is an approximation and not guaranteed optimal.
The rover model (200 kg, 0.15 m/s, 1,500 Wh battery, 180 W solar when lit, 60 W hotel, 25 W communications) is an assumed engineering estimate with rolling resistance, grade and turning terms. The link check requires elevation above the larger of the mask and the terrain horizon
plus a margin in an assumed S-band budget (2.25 GHz, 5 W, 8 dBi, 64 kbit/s). Geometric line of sight is distinguished from a validated link throughout.
RRT\* was not implemented.

![Autonomous Rover Lab](screenshots/rover_full.png)

## 12. Integrated mission optimisation

Four strategies are compared on identical start, goal, rover and relay set: **A** shortest (distance only; it blocks cells above the slope limit and nothing else), **B** terrain-safe (slope and roughness),
**C** terrain plus energy and illumination, **D** all terms plus relay availability. Across 36 seeded pairs (3 to 9 km) with one relay, and paired against A:

| Strategy | Length change (m) | Metres on >10° slope | Lit time (points) | Net energy (Wh) |
|---|---|---|---|---|
| B terrain-safe | +576 [+415, +744] | -2689 [-3430, -1988] | +1.76 [-1.04, +5.65] | +10 [-81, +86] |
| C energy + light (no terrain terms) | +98 [+63, +137] | -141 [-398, +111] | +8.34 [+4.69, +13.07] | -217 [-316, -136] |
| D all terms | +464 [+346, +587] | -2567 [-3311, -1861] | +7.49 [+4.17, +11.95] | -177 [-271, -101] |

Brackets are 95 % bootstrap intervals over pairs. The soft-objective strategies help on their own terms: D cuts distance on steep slopes by about 2.6 km per route for 460 m more length and about 7.5 points more sunlight.
They do not change linked time (all within 71.2 to 71.4 %), and 26 to 36 % of routes are battery-infeasible at this Sun elevation (feasible share 64 to 74 % across variants).

## 13. Experimental methodology

All experiments are scripts (`experiments/run_*.py`) reading `configs/mission.json` and cached public data, with fixed seeds, input hashes in `configs/data_manifest.json` and a locked environment.
The full suite takes about 10 minutes on the 8-thread laptop (peak 1.4 GB, CPU only). Rover comparisons are paired: each variant is compared with the same planner at zero comm weight on the same pair.
Departure timing is a separate arm so route effects and timing effects are not mixed. Five relay cases were chosen after a coverage survey, deliberately including those where location matters most, which biases toward finding an effect.
Details are in `docs/experimental_methodology.md`.

## 14. Results

**Research question.** Linked-time change and blackout change against the identical comm-blind planner (means with 95 % intervals over pairs):

| Relay case | Comm-blind linked % | Route, w=20: linked pts | Route, w=20: blackout min | Route, w=20: net Wh | Timing only: linked pts | Timing only: net Wh |
|---|---|---|---|---|---|---|
| 1 relay, 10° mask | 70.97 | +0.64 [+0.16, +1.19] | -8.9 [-15.0, -4.0] | +69 [+30, +114] | +11.67 [+7.93, +15.63] | +455 [+421, +491] |
| 2 relays, 10° mask | 97.46 | +0.07 [-0.02, +0.16] | -0.3 [-1.1, +0.6] | +8 [+2, +16] | +1.25 [+0.96, +1.56] | +349 [+300, +404] |
| 3 relays, 10° mask | 100.00 | 0 | 0 | 0 | 0 | 0 |
| 3 relays, 45° mask | 41.89 | +0.09 [-0.58, +0.76] | -18.8 [-27.7, -10.5] | +77 [+44, +115] | +6.86 [+5.30, +8.48] | +527 [+486, +572] |

The route-shaping gain is at most +0.6 points. Location changes the link in only 2 to 16 % of time steps because relay orbit phase affects the whole 16 km site almost at once (cell availability spreads
of 4.5 to 14 points in the gap cases). Much of the blackout reduction comes with routes 2 to 280 m shorter that accept 20 to 700 m more steep ground and 0 to 2 points less sunlight, so it is not a resource gain.
Departure timing is more effective for connectivity, but it is an exhaustive best of 12 delays scored exactly, against a one-shot binned search, and it costs 349 to 527 Wh of hotel energy while waiting.
Timing plus a comm-aware route was no better than timing alone.

**Answer.** For this site, these assumed parameters and this planner, jointly optimising route and relay availability did not materially improve connectivity or resource efficiency. H1 held only marginally, H2 and H3 were not supported, and the control behaved as expected.

![Comm effect](../outputs/rover/comm_effect.png)

## 15. Discussion

The negative result has a physical reading. Relay visibility on the Moon is dominated by orbital geometry, which changes the link everywhere on a small site together. A rover can only exploit local differences,
such as terrain horizon blocking, which exist mainly at low relay elevations. This suggests that relay design and operations scheduling matter more than route shaping for sites of this size, and that terrain obstruction at low elevation (the 3-relay, 45 degree-mask case, where location matters in 16 % of steps)
is where route shaping has the most to offer. The sensitivity of the transfer (a 0.5 m/s error changes perilune by hundreds of kilometres) and the Earth-tide drift of non-frozen relay orbits show how fragile hand-tuned design points are.

## 16. Limitations

Full list in `docs/limitations.md`. Positions are SGP4 propagations, not telemetry. Conjunction screening is educational, with no covariance and no probability. Rocket, transfer and rover models are simplified and use assumed parameters;
the relay set is hypothetical, with Earth tides omitted and a spherical, non-librating Moon. About 90 % of 5 m terrain pixels are interpolated and the planning grid is 50 m. One 16 km site and one epoch window were studied, and the chosen epoch has the Sun below 1 degree elevation.
The time-dependent search is approximate. No wheel-soil, thermal, localisation or fault models exist, and RRT\* is not implemented.

## 17. Future work

Add wait and recharge actions to the search so timing and routing compete fairly. Use a better illumination window (2027-09-30 for this site). Extend to other LOLA sites and to Earth-link constraints. Cross-check transfers and relay orbits in GMAT or SPICE.
Model Earth tides and libration. Add covariance-based conjunction analysis where operator data exist. Implement RRT\* for comparison.

## 18. Conclusion

LUNA-OPS delivers an integrated, reproducible and openly documented chain from public Earth orbital data through launch, transfer and lunar relays to rover planning on real terrain. Its main scientific output is a carefully
bounded negative result: shaping a rover's route around orbital relay visibility offered little benefit here, while relay design and departure timing mattered more. The platform makes it simple to test that conclusion under other assumptions.

## 19. References

The full bibliography is in `docs/research/references.bib`. Principal sources:

1. Vallado, Crawford, Hujsak, Kelso (2006). Revisiting Spacetrack Report #3. AIAA 2006-6753. doi:10.2514/6.2006-6753
2. CelesTrak. GP data formats documentation. https://celestrak.org/NORAD/documentation/gp-data-formats.php
3. CelesTrak. SOCRATES Plus. https://celestrak.org/SOCRATES/
4. Kelso, Alfano (2006). SOCRATES. Proc. SPIE 6221. doi:10.1117/12.665612
5. Alfano (2005). Relating position uncertainty to maximum conjunction probability. J. Astronaut. Sci. 53(2). doi:10.1007/BF03546350
6. Kessler, Cour-Palais (1978). Collision frequency of artificial satellites. JGR 83(A6). doi:10.1029/JA083iA06p02637
7. Boley, Byers (2021). Satellite mega-constellations create risks in Low Earth Orbit. Sci. Rep. 11, 10642. doi:10.1038/s41598-021-89909-7
8. ESA Space Debris Office (2026). ESA Space Environment Report 2026.
9. Ely (2005). Stable constellations of frozen elliptical inclined lunar orbits. J. Astronaut. Sci. 53(3). doi:10.1007/BF03546355
10. Ely, Lieb (2006). Constellations of elliptical inclined lunar orbits providing polar and global coverage. J. Astronaut. Sci. 54(1). doi:10.1007/BF03256476
11. Park, Howell, Brack (2026). Elliptical lunar frozen orbit constellations. arXiv:2608.10417 (preprint).
12. Miele, Mancuso (2001). Optimal trajectories for Earth-Moon-Earth flight. Acta Astronaut. 49(2). doi:10.1016/S0094-5765(01)00007-8
13. Schwaniger (1963). NASA TN D-1833. 14. Dukeman (2002). AIAA 2002-4559. doi:10.2514/6.2002-4559
15. NASA, ESA, JAXA. LunaNet Interoperability Specification v5. 16. ESA (2024). Moonlight press release 60-2024.
17. Mazarico et al. (2011). Illumination conditions of the lunar polar regions using LOLA topography. Icarus 211. doi:10.1016/j.icarus.2010.10.030
18. Barker et al. (2021). Improved LOLA elevation maps for south pole landing sites. Planet. Space Sci. 203. doi:10.1016/j.pss.2020.105119
19. Speyerer et al. (2016). Optimized traverse planning for future polar prospectors. Icarus 273. doi:10.1016/j.icarus.2016.03.011
20. Tompkins, Stentz, Wettergreen (2006). Mission-level path planning and re-planning for rover exploration. Robot. Auton. Syst. 54(2). doi:10.1016/j.robot.2005.09.027
21. Lamarre, Malhotra, Kelly (2024). Safe mission-level path planning for exploration of lunar shadowed regions. IEEE Aerospace. doi:10.1109/aero58975.2024.10521136
22. Santra, Staudinger, Yoshida (2024). Communication-constrained path planning for multi-rover exploration. IEEE CASE. doi:10.1109/case59546.2024.10711719
23. Chen, Jackson, Allard, Beltrame (2025). Path planning algorithm for a South Pole lunar rover mission. Acta Astronaut. 237. doi:10.1016/j.actaastro.2025.07.059
24. Hart, Nilsson, Raphael (1968). A formal basis for the heuristic determination of minimum cost paths. IEEE Trans. SSC 4(2). doi:10.1109/tssc.1968.300136
