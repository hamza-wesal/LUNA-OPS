# Mission design models (Agent 2)

Educational simulation. Every vehicle, orbit and schedule value is an assumption; nothing here is flight software.

Run: `. ./env.sh && python experiments/run_mission.py` (results in `outputs/mission/`, numbers in `SUMMARY.md`).
Tests: `python -m pytest tests/mission`.

## Ascent (`src/rocket/`)

Planar motion about a spherical Earth, state (x, y, vx, vy, m), fixed-step RK4 at 0.5 s (steps trimmed at burnout and cutoff).

    r'' = -mu r/|r|^3 + (T/m) u - (1/(2m)) rho Cd A |v_rel| v_rel
    m'  = -T / (Isp g0)
    v_rel = v - w x r ,   w = w_Earth cos(launch latitude)   (0 if rotation is off)

* Atmosphere: US Standard 1976 layer formulae to 86 km; exponential tail (6 km scale height) to 200 km; zero above.
* Guidance: vertical rise; linear pitch-over; gravity turn (thrust along v_rel); for upper stages above 40 km
  (single-stage vehicles: above 50 km) a closed-loop law
  `a_r = 6 (h_t - h)/T^2 - 4 v_r/T`, `sin(pitch) = (a_r + mu/r^2 - v_h^2/r)/(T_thrust/m)`, with T the time-to-go
  from the rocket equation (floored at 25 s). Cutoff when orbital energy equals that of the circular target orbit.
* The pitch-over angle is found by a deterministic 1-D search (0.1 to 30 deg) maximising propellant left.
  `kick_deg` in the vehicle overrides it. Max-q is reported but not constrained.
* "Achieved" means perigee >= max(130 km, target - 30 km) and apogee <= target + 60 km. Failures are reported in
  `orbit.outcome`; invalid input raises `ValueError`.
* Delta-v bookkeeping (inertial speed): `|v_f| - |v_0| = ideal_used - gravity - drag - steering`.
  With rotation on, the initial velocity is horizontal while thrust is vertical, so part of the steering term is
  this frame effect and not a pitch inefficiency.

Default vehicle (illustrative): payload 4 000 kg, fairing 1 900 kg (jettison 110 km), diameter 3.7 m, Cd 0.4;
stage 1: dry 25 000 kg, propellant 400 000 kg, 7 400 kN, Isp 300 s; stage 2: 4 500 kg, 105 000 kg, 950 kN, 345 s;
launch latitude 28.5 deg, rise 10 s, pitch-over 10 s, 6 g throttle limit, 5 s staging coast.

## Translunar transfer (`src/mission/transfer.py`)

Earth-centred planar frame; Moon on a circle of 384 400 km with rate sqrt((muE+muM)/d^3):

    a = -muE r/|r|^3 - muM (r - rm)/|r - rm|^3 - muM rm/d^3

RK4 with step 0.012 x local dynamical time (perilune changes by about 0.01 km when the step is quartered).
TLI is impulsive and tangential; the nominal speed gives a two-body apogee of 480 000 km. The Moon's phase at TLI
is root-found for the requested perilune (pass ahead of the Moon). Offsets in delta-v keep that phase.
"Reaches Moon" = closest approach inside the sphere of influence, d (muM/muE)^0.4 (about 66 000 km).
v_inf and perilune come from the osculating Moon-centred conic at closest approach.
LOI = v_perilune - sqrt(muM/r_p). The analytic Earth-only Hohmann value is returned as `hohmann_reference`.

## Lunar relays (`src/lunar_orbit/`)

Keplerian two-body motion about the Moon (mu = 4902.800066 km^3/s^2, R = 1737.4 km), elements referred to the lunar
equator at the surface epoch, then rotated into MCMF (`common/lunar_frame.py`). SGP4 is never used.
Optional `"j2": true` adds first-order secular J2 rates (J2 = 2.033e-4, reference radius 1738 km).

* Visibility: elevation above `mask_deg` on a spherical Moon (no terrain horizon).
* Grid: lat -90..-60 by 2 deg, lon by 10 deg. Gaps are sampled at `step_s` (default 300 s), so edges are
  uncertain by one step and shorter outages can be missed.
* Handover: keep the active relay while above the mask unless another is higher by more than 5 deg
  (`handover_hysteresis_deg`); if it sets, take the highest. Re-acquisition after an outage is not a handover.
* Default site (when none is given): 89.45 S, 137.3 W (assumption, Shackleton-rim region).

### Frozen orbits

In the doubly-averaged Earth third-body model the elliptical frozen condition is
`argp = +/-90 deg, e = sqrt(1 - (5/3) cos^2 i)` (Eq. 13 of Park et al. 2026; see also Ely 2005 in `sources.md`).
The configured relays use i = 52.85 deg and e = 0.626, which satisfy it. (They were first drafted at i = 90 deg, which
does not; the experiment script keeps that case as a counter-example.) The 90-day check
(Earth point mass only) shows a polar i = 90 deg LR-1 eccentricity growing from 0.63 to 0.79 and perilune dropping below the surface,
while the configured orbit at i = 52.85 deg stays near e = 0.63-0.65 with perilune above 370 km. Over the 72 h surface
window the change in perilune is small (about 10 km polar, 50 km at 52.85 deg, which includes a short-period
oscillation). The service propagator does not model Earth tides, so do not extrapolate over weeks. Mission
dates are illustrative: the Moon phase at departure is solved, not taken from an ephemeris.

## Timeline (`src/mission/timeline.py`)

Launch epoch from the config; one parking revolution before TLI; flight time from the transfer; loiter until
1 h before the surface epoch; a 1 h placeholder descent (not simulated). The timeline stops with a `failure`
event if orbit is not reached, vehicle delta-v is short of TLI, or the transfer misses or hits the Moon.

## Limitations

2D only (no plane geometry: parking-orbit inclination, launch azimuth and the Moon's declination are ignored);
no winds, aerodynamic loads limit, finite-burn TLI/LOI, Sun, lunar eccentricity, navigation errors or corrections;
LOI and landing propellant are not budgeted against the payload; relay link budgets are not modelled.
