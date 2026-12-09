# Literature review

Scope: 24 sources, collected by the three engineering agents and re-checked by the orchestrator
(all 17 DOIs resolve on Crossref with matching titles). Per-domain lists with what was and was not read are in
`docs/orbital_intelligence/sources.md`, `docs/mission_design/sources.md` and `docs/autonomous_navigation/sources.md`.
Several items were verified from metadata or abstracts only, as marked there; no claim below depends on text that was not read.
Source type is stated in brackets: **[paper]** peer-reviewed, **[preprint]**, **[agency]** official agency page or report,
**[docs]** software or data documentation. No vendor marketing is used as evidence.

## 1. Orbit propagation and public orbital data

Public general-perturbations (GP) elements are mean elements fitted for the SGP4 model. Vallado et al. [paper]
republished the SGP4 theory with maintained code and test cases, which is the basis of the `python-sgp4` library
and of our verification tests. CelesTrak documents the GP query service and its OMM keyword CSV/JSON formats [docs],
and states that catalogue numbers above 99,999 cannot be written in the fixed-width TLE format. This is why LUNA-OPS
ingests OMM CSV and keeps identifiers as strings. The largest identifier in our 2026-12-08 download is 101581.

## 2. Space situational awareness and orbital population

Kessler and Cour-Palais [paper] described collisional cascading in which fragments raise further collision rates.
Boley and Byers [paper] argue that mega-constellations create shared risks in low Earth orbit. The ESA Space
Environment Report 2026 [agency] summarises the current state and its long-term projections. These works motivate
descriptive density analysis. Density of catalogued objects is not a collision probability, and the dashboard says so.

## 3. Conjunction assessment

CelesTrak SOCRATES Plus [docs] screens active payloads against the catalogue and publishes a maximum probability
derived from assumed covariance, following Alfano [paper]. Kelso and Alfano [paper] describe the service.
Public elements carry no covariance, so a defensible probability cannot be computed from them. LUNA-OPS therefore
ingests the published rows unchanged and adds only a geometric educational screen with a spatial index.

## 4. Launch ascent and Earth-Moon transfer

Dukeman [paper] presents closed-loop atmospheric ascent guidance, a far more capable approach than the gravity turn with
pitch search used here. Schwaniger (NASA TN D-1833) [agency] and Miele and Mancuso [paper] treat Earth-Moon trajectories in
restricted three-body models. Our integrator is a planar Earth plus circularly orbiting Moon model with
phase targeting. Its TLI cost of 3,150 m/s agrees with the Hohmann-type reference (3,131 m/s) within the expected margin.
NASA GMAT and NAIF SPICE [docs] are the reference tools for high-fidelity work and were not used for results.

## 5. Lunar relay constellations

Ely [paper] and Ely and Lieb [paper] show that inclined elliptical frozen lunar orbits (ELFO) can give long-lived
south-polar service without station-keeping. A 2026 preprint by Park, Howell and Brack [preprint] gives the frozen
condition used here, e = sqrt(1 - 5/3 cos^2 i) at argument of perigee 90 degrees. For e = 0.626 this gives inclination 52.85 degrees.
NASA, ESA and JAXA's LunaNet specification [agency] and ESA's Moonlight announcement [agency, plans not results]
describe real programmes. The relay set in LUNA-OPS is hypothetical and is not a model of either.

## 6. Lunar south-polar terrain and illumination

Mazarico et al. [paper] computed polar illumination from LOLA topography with horizon methods, and Barker et al. [paper]
produced the improved 5 m/pixel LOLA elevation maps with error estimates. These are the data LUNA-OPS loads, and the
authors report that most 5 m pixels are interpolated. That limits the validity of slope at metre scale.
Speyerer et al. [paper] show traverse planning against illumination and slope.

## 7. Rover planning

Hart, Nilsson and Raphael [paper] define A* and its admissibility condition. Tompkins et al. [paper] treat route,
timing and energy as one mission-level problem. Lamarre et al. [paper] handle shadowed-region planning under
uncertainty. Santra et al. [paper] add communication constraints between surface agents. Chen et al. [paper] plan a south-pole rover
mission with obstacles, illumination and communication. Together they cover each ingredient of our cost function.

## What the literature does not settle

None of the sources above reports a paired, open, reproducible test of whether weighting rover routes by
*orbital-relay* visibility changes mission connectivity compared with an otherwise identical planner. That question is
what the project evaluates, with a negative result for route choice (see `research_gap.md` and the report).
