# Limitations

Read these before relying on any number from LUNA-OPS. This is educational and research software. It is not flight-qualified,
operational or validated against hardware.

## Earth orbital intelligence
* Positions are SGP4 propagations of public mean elements to the stated UTC. They are not GPS telemetry and carry kilometre-level error that grows with element age.
* TEME to Earth-fixed uses UT1 = UTC and ignores polar motion (errors below about 0.5 km).
* Debris is limited to three fragmentation clouds plus catalogued rocket bodies, so densities are lower bounds. Operational status of unknown objects is not assumed.
* Conjunction screening is educational. There is no covariance, so no collision probability is computed and no manoeuvre advice is given.
  The comparison with SOCRATES is a consistency check on non-identical element sets, not a validation.
* Doppler uses an illustrative frequency unless the user supplies one. The only transmitter metadata used is a community SatNOGS listing for the ISS.

## Space weather
* NOAA measurements are taken near Earth, not at the Moon, and describe the present, not the simulated mission dates.
* The radiation flag uses two proton-flux thresholds only. It is not a dose model or operational advice.

## Rocket and transfer
* Planar point-mass ascent with assumed vehicle values, US 1976 atmosphere, constant drag coefficient, no winds, no structural or thermal limits.
* The transfer is planar with a circular-orbit Moon and impulsive burns. A 0.5 m/s TLI change moves perilune by hundreds of kilometres, so the nominal case is a tuned design point and not a navigation solution.
* Lunar orbit insertion and descent are budgeted against a declared lander, but descent delta-v is assumed and descent is not simulated.

## Lunar relays
* Hypothetical constellation. Not any deployed or planned system.
* Relay propagation includes J2, C22 and Earth gravity but not the Sun, radiation pressure or higher harmonics, and is not validated against GMAT.
* Spherical Moon, no libration; geometric visibility uses an elevation mask. The RF budget is a simplified assumed S-band budget. Line of sight is not a validated link.

## Terrain and rover
* Real LOLA elevation, but about 90 % of 5 m pixels are interpolated and slope errors are 1.5-2.5 degrees. The planning grid is 50 m, so rocks and small craters are invisible.
* One 16 km site, one epoch window. At the configured surface epoch the Sun is below 1 degree elevation and about 36 % of passable terrain is lit; many long routes are battery-infeasible.
  A better window for this site is 2027-09-30 (52 % lit).
* Rover mass, power, battery, drivetrain efficiency and the radio link are assumptions. No wheel-soil model, thermal model, localisation error, faults or replanning.
* The time-dependent search keeps one label per cell, so comm- and light-aware routes are approximate, not guaranteed optimal. RRT* was not implemented.

## Integration
* The Earth catalogue and the lunar constellation share no propagator or data. Only the scenario times link them.
* Relay frame ignores libration while the Sun uses the DE421 lunar orientation. The mismatch is small compared with the 50 m cell and 10 minute bins, but unquantified.
