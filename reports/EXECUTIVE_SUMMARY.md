# LUNA-OPS: Executive summary

## Problem
A lunar south-pole mission depends on three things that are usually studied apart: reaching the Moon, keeping a communications link, and driving across
low-sun terrain. Public tools also tend to blur what is measured, what is propagated and what is simulated. We wanted one small, open, reproducible
pipeline in which the couplings can be tested instead of assumed, and in which every panel says whether it shows real data or a simulation.

## What was built
A locally running platform (React, Three.js, FastAPI, NumPy; CPU only, no accounts) with six pages and five linked modules:

1. **Live Earth orbital intelligence.** 21,795 objects from CelesTrak (retrieved 2026-12-08 22:50 UTC) are propagated with SGP4 in a 3D globe, with
   state vectors, ground tracks, passes, Doppler, population analytics and published SOCRATES conjunction rows plus an educational local screen.
2. **Rocket mission design.** A configurable multistage ascent to a 195 by 205 km orbit and a planar translunar transfer (TLI 3,150 m/s, 74 h).
3. **Lunar relay constellation.** Three hypothetical relays (numerically propagated) with coverage, windows, gaps and handovers.
4. **Autonomous rover.** A* planning on a real NASA LOLA south-pole DEM with slope, roughness, hazards, energy, Sun and relay-link terms.
5. **Integrated mission control.** One timeline from launch to rover completion with an event log and the matching 3D view for each phase.

## Actual results
* **Orbital catalogue:** LEO holds 19,788 of 21,795 objects; the densest 50 km shell is 450 to 500 km (336.6 objects per 10^9 km^3). Starlink is 11,165 objects.
* **Rocket:** ideal Δv 12,734 m/s, losses 868 (gravity), 22 (drag), 607 (steering) m/s, closing to 0.0 m/s. A 0.5 m/s TLI error turns a 100 km perilune into a Moon impact.
* **Relays:** 100 % site availability with three relays at a 10 degree mask; a single relay gives 74.4 % with a 3.0 h longest gap.
* **Research question** (*does jointly optimising rover motion and relay availability improve connectivity and resource efficiency?*): **not materially, by route choice.**
  Across 36 seeded pairs, 3 departure times and 5 relay cases, relay-aware routing gained at most +0.75 points of linked time. Its apparent blackout reduction came with shorter, steeper routes and
  1 to 80 Wh more net energy. With full relay coverage there was nothing to optimise. Choosing a departure delay raised linked time by 0.3 to 11 points but cost 95 to 435 Wh while waiting, and it is not a like-for-like comparison.
* **Verification:** 80 automated tests, a frontend build, a browser run of every page without errors, and cross-review of each module by a different agent. Review findings were fixed or documented.

## Limits
Orbital positions are propagated public elements, not telemetry; conjunction screening is educational with no collision probability. Rocket, transfer, rover and radio models are simplified with assumed parameters.
The relay set is hypothetical. About 90 % of the 5 m terrain pixels are interpolated; one 16 km site was studied, with the Sun below 1 degree elevation at the chosen epoch.

## Future research
Give the planner wait and recharge actions so timing and routing compete fairly; test the better illumination window (2027-09-30); add other LOLA sites and Earth-link constraints;
cross-check against GMAT and SPICE; model Earth tides and libration; add covariance-based conjunction analysis where operator data exist.
