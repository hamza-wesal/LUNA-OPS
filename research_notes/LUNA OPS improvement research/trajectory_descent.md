# Trajectory chain upgrade: translunar transfer, LOI, powered descent, landing (research notes, Dec 2026)

Reading guide: "Cited Findings" come from the linked sources. "Inferences" include design recommendations and results marked [Prototype]: numbers computed during this research with throwaway scripts (project .venv: NumPy 2.2.6, SciPy 1.15.3, Skyfield 1.55; the project's DE421 and lunar PCK kernels; 8-core CPU machine, no GPU used). Prototype scripts are in /tmp/claude-1000/s/165364505930/scratchpad/traj/ (temporary; may be cleared). They are not tested production code. Everything here is educational, not flight-qualified.

Current code observed: src/mission/transfer.py is planar RK4 with a circular 384,400 km Moon (no Sun, no J2, impulsive TLI and LOI); src/mission/timeline.py uses DESCENT_H = 1.0 as the descent; configs/mission.json has launch epoch 2027-01-04 and surface epoch 2027-01-12.

## Q1. 3D ephemeris n-body translunar propagation and TLI targeter

### Takeaway
A DE421 + Earth J2 + Moon + Sun propagator with a two-stage differential corrector fits the budget easily: the prototype converged to a 100 km, 90 deg selenographic-inclination, south-side perilune in about 8-9 s total, with about 0.1 s per propagation. J2 and the Sun are not optional, because dropping either moves perilune by more than 100 km for the same TLI.

### Cited Findings
- Artemis I trajectory design was optimized with Copernicus/SNOPT using multiple shooting; flyby states are parameterised by periapsis radius, eccentricity, inclination, node etc., perilune is bounded to at least 100 km altitude, and entry interface is 121.92 km geodetic altitude - [AAS 20-649](https://ntrs.nasa.gov/api/citations/20205005150/downloads/AAS20649_Artemis1_Trajectory_Design_Optimization.pdf)
- B-plane targeting with a differential corrector is the standard teaching workflow: STK's lunar tutorial starts from an Earth parking orbit, performs TLI and targets the lunar B-plane - [AGI tutorial](https://help.agi.com/stk/Content/training/tx-lunar.htm)

### Inferences
Recommended implementation:
1. Frame: Earth-centred ICRF. Sample Moon and Sun from DE421 once on a 1 h grid and use `scipy.interpolate.CubicSpline` (build took milliseconds), so the integrator never calls Skyfield per step.
2. Acceleration: Earth point mass + J2 + third bodies in the form `mu_b*((rb-r)/|rb-r|^3 - rb/|rb|^3)` for Moon and Sun. J2 term: `-1.5*J2*mu*Re^2/r^5 * [x(1-5z^2/r^2), y(1-5z^2/r^2), z(3-5z^2/r^2)]` (ICRF z used as Earth's pole, an approximation).
3. Integrator: `solve_ivp(method="DOP853", rtol=1e-10)`. Find perilune with an event on `d_moon . v_rel = 0`.
4. Lunar frame at perilune: Skyfield `PlanetaryConstants`, frame `MOON_ME_DE421` (moon_080317.tf + moon_pa_de421_1900-2050.bpc, already in data/raw/rover/ephem). Rotate relative position and inertial relative velocity into axes frozen at that instant (do not add frame rotation rate). Keep the .bpc file handle open or jplephem fails with "seek of closed file".
5. Unknowns: parking-orbit RAAN, argument of latitude at TLI, TLI delta-v (inclination fixed at 28.5 deg). RAAN physically maps to launch time.
6. Initial guess: RAAN that puts the Moon's arrival-time position in the parking plane (`x=asin(tan(dec)/tan(i)); RAAN = RA - x` or `RA - pi + x`); apogee about 1.05 x Moon distance; coarse scan of +/-8 deg in argument of latitude and -10..+20 m/s in delta-v.
7. Stage 1: `least_squares` on position at fixed arrival time relative to an aim point near the Moon (3x3).
8. Stage 2: damped Newton, finite-difference Jacobian (steps 1e-5 rad, 1e-5 rad, 1e-6 km/s), residuals `[B.T - B.T*, B.R - B.R*, (t_peri - t*)/60 s]`. With `T = unit(S x k)`, `R = S x T`, `B.R > 0` is the south-side pass. Required `b = rp*sqrt(1 + 2*muM/(rp*vinf^2))`; B direction is chosen so that `(Bhat x S).k = cos(i*)`. Recompute the target B each iteration from the current v_inf and S.
9. LOI: `dv = v_p - sqrt(muM/rp)` (circular) or `v_p - sqrt(muM*2*ra/(rp*(rp+ra)))` (elliptical capture).

[Prototype] TLI epoch 2027-01-04 00:00 UTC, 200 km, 28.5 deg parking orbit, perilune at +96 h:

| Quantity | Value |
|---|---|
| Moon distance at arrival | 406,468 km (current model assumes 384,400) |
| Solved RAAN / argument of latitude | 352.79 deg / 120.65 deg |
| TLI delta-v | 3141.4 m/s |
| Perilune altitude / inclination | 99.999 km / 89.9995 deg |
| Perilune latitude | -44.1 deg |
| v_inf / perilune speed | 0.826 / 2.453 km/s |
| LOI to 100 km circular | 819.9 m/s |
| LOI to 100 x 10,000 km | 305.3 m/s |
| Newton iterations (stage 2) | 4, about 2.5 s |
| Total wall time incl. stage 1 | about 9 s |
| One propagation | 0.08-0.11 s |
| rtol 1e-10 vs 1e-13 | 0.3 m position difference |

[Prototype] Force-model sensitivity with the same converged TLI (target 100 km, 90 deg):

| Omitted | Perilune altitude | Inclination | Perilune time shift |
|---|---|---|---|
| Earth J2 | 747 km | 119 deg | -45 min |
| Sun | 227 km | 76 deg | +12 min |
| Both | 427 km | 108 deg | -39 min |

[Prototype] +1 m/s TLI error moves perilune altitude from 100 to about 480 km (a teaching case for mid-course corrections).

- "Perilune over the south pole" is not what a direct impulsive arrival gives: choosing 90 deg inclination makes the capture orbit pass over the pole, but the perilune itself sat at -44 deg latitude. Word the requirement as "polar orbit, south-side approach". Moving the line of apsides to the pole needs later manoeuvres or a different arrival design.
- Two validation tests are worth adding: perilune residual < 1 km and inclination < 0.01 deg; and LOI delta-v in the 800-850 m/s range for a 100 km circular orbit at this v_inf (self-consistency check, not a flight value).
- The targeted RAAN differs from the config's raan_deg = 0, so the ascent/launch-time model should take RAAN from the targeter.

### Gaps
- The prototype omits lunar non-spherical gravity (J2/C22), solar radiation pressure, finite burns and Earth precession/nutation. Their effect on perilune was not quantified.
- No cross-check against GMAT or any external propagator was run.

## Q2. Powered descent guidance

### Takeaway
Use three layers: a convex fuel-optimal braking solve (LP with polyhedral cones in `scipy.optimize.linprog`, about 0.5 s per solve), Apollo polynomial guidance for approach and terminal tracking, and gravity turn only as a comparison case. A flat-Moon convex model is wrong for braking from orbit, because the centrifugal term at powered-descent initiation (1.60 m/s^2) is as large as gravity (1.57 m/s^2).

### Cited Findings
Apollo guidance law:
- Explicit guidance equation (7): `ACG = 12(RTG - RG)/T^2 + 6(VTG + VG)/T + ATG`, where T is target-referenced time (negative before the target). It yields a quartic position profile. Apollo computed T from a cubic in the downrange target jerk (eq. 12) - [Klumpp, Apollo Lunar-Descent Guidance, R-695](https://www.ibiblio.org/apollo/Documents/Apollo%20Lunar%20Descent%20Guidance.pdf); [NTRS record](https://ntrs.nasa.gov/citations/19740044219)
- Approach phase (P64) typically starts at 2.2 km altitude, 7.5 km ground range, -44 m/s vertical, 129 m/s forward and takes 146 s; terminal descent (P66) starts at about 30 m altitude - [Klumpp](https://www.ibiblio.org/apollo/Documents/Apollo%20Lunar%20Descent%20Guidance.pdf)

Apollo 11 premission nominal (time from ignition; ft and ft/s) - [NASA TN D-6846, Bennett 1972](https://ntrs.nasa.gov/api/citations/19720018205/downloads/19720018205.pdf):

| Event | Time | Velocity | Alt. rate | Altitude | Cumulative dV |
|---|---|---|---|---|---|
| PDI | 0:00 | 5560 | -4 | 48,814 | 0 |
| Throttle to max | 0:26 | 5529 | -3 | 48,725 | 31 |
| Throttle recovery | 6:24 | 1456 | -106 | 24,639 | 4239 |
| High gate | 8:26 | 506 | -145 | 7515 | 5375 |
| Low gate | 10:06 | 55 (horizontal) | -16 | 512 | 6176 |
| Touchdown | 11:54 | -15 (horizontal, as extracted) | -3 | 12 | 6775 |

- Operational descent requirement 6827 ft/s; Apollo 11 landed about 3 nmi off target; Apollo 12's flown powered descent took 12 min 26 s (premission automatic nominal 11 min 20 s); Apollo 11 premission 99% landing ellipse +/-3.6 nmi downrange by +/-1.3 nmi crossrange; terminal auto descent from about 150 ft at 3 ft/s - [TN D-6846](https://ntrs.nasa.gov/api/citations/19720018205/downloads/19720018205.pdf)
- Table values were read by text extraction from a scanned report; check against the PDF before hard-coding.

Chandrayaan-3:
- Four phases: rough braking from 30 km to 7.4 km (initial 1.68 km/s, four 800 N engines), 10 s attitude hold (thrust at 50 deg), fine braking to 800 m above site, terminal descent; two engines off in terminal descent. Initial mass 1729 kg. Trajectory design allows 5% engine underperformance. Onboard law is polynomial guidance with net acceleration cubic in time - [Kumar et al., arXiv 2511.03594 (preprint)](https://arxiv.org/pdf/2511.03594)
- After fine braking: 12 s hover, descent to 150 m, hover up to 22 s for hazard identification, retarget at 60 m, -1 m/s down to 10 m, then constant velocity. Landing site 69.373560 S, 32.319750 E. That paper's simulation (not flight data) uses 1050 kg, thrust 1480-3120 N and a fine-braking start of 6.8 km altitude, 28.5 km range, 59 m/s vertical, 336 m/s horizontal - [arXiv 2605.29412 (preprint)](https://arxiv.org/html/2605.29412)
- Planned touchdown velocity below 2 m/s vertical and 0.5 m/s horizontal - [PIB document](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2023/aug/doc2023825244401.pdf)
- Main engines fired about 12 minutes down to about 7 km, removing about 80% of horizontal speed - [Scientific American](https://www.scientificamerican.com/article/chandrayaan-3-makes-historic-touchdown-on-the-moon/)

Convex fuel-optimal guidance:
- Acikmese and Ploen (JGCD 30(5), 2007, 1353-1366) relax the nonconvex minimum-thrust bound with a slack variable and prove the relaxation lossless - cited and restated in [Blackmore, Acikmese, Scharf, JGCD 2010, DOI 10.2514/1.47202](https://ece.uwaterloo.ca/~ece602/Projects/2016/Papers/paper9.pdf) (course-site copy; the 2007 paper itself was not opened)
- Formulation: variables `u = Tc/m`, `sigma = Gamma/m`, `z = ln m`; `r'' = u + g`, `z' = -alpha*sigma`, `||u|| <= sigma`, `rho1 e^-z0 [1-(z-z0)+(z-z0)^2/2] <= sigma <= rho2 e^-z0 [1-(z-z0)]`, `z0 = ln(m_wet - alpha*rho2*t)`; glide-slope cone; line search on flight time - [same paper](https://ece.uwaterloo.ca/~ece602/Projects/2016/Papers/paper9.pdf)
- Mars test case: g = 3.7114 m/s^2, m_wet 1905 kg, m_dry 1505 kg, alpha = 4.53e-4 s/m, thrust 4972-13260 N, glide slope 4 deg, r0 = (1500, 500, 2000) m (first axis vertical), v0 = (-75, 0, 100) m/s (the minus sign is lost in text extraction and was inferred). Reported: 399.4 kg fuel, tf = 78.4 s; case 2 (vy = 40 m/s) needs at least 414 kg - [same paper](https://ece.uwaterloo.ca/~ece602/Projects/2016/Papers/paper9.pdf)
- Extension with thrust pointing constraints: Carson, Acikmese, Blackmore, ACC 2011 - [paper](https://skoge.folk.ntnu.no/prost/proceedings/acc11/data/papers/1020.pdf) (link seen in search, not opened)

### Inferences
Solving with SciPy only (no CVXPY needed):
- Replace `||u|| <= sigma` with `d_k . u <= c*sigma` for a set of unit directions d_k, where c = min over unit u of max_k(d_k.u) (inscribed polytope, so the true bound is never violated). 2D: 32 directions, c = cos(pi/32). 3D: 200 Fibonacci directions, c = 0.985. Use the first-order form of both sigma bounds to keep it a linear program; `linprog(method="highs")` with `scipy.sparse` matrices; maximise z(N).
- A true SOCP via `scipy.optimize.minimize` is not recommended; the LP is faster and deterministic.

[Prototype] Reproduction of the Blackmore Mars case (N = 55, 0.35-0.46 s per solve):

| Case | Paper | LP with alpha = 4.53e-4 | LP with alpha = 1/(225*9.80665*cos 27 deg) = 5.09e-4 |
|---|---|---|---|
| Case 1 fuel / tf | 399.4 kg / 78.4 s | 367.3 kg / about 78-79 s | 405.5 kg / 78 s |
| Case 2 fuel | at least 414 kg | 378.6 kg | 417.6 kg |

The stated alpha does not reproduce the paper's fuel (8% low); including a 27 deg engine cant factor brings it within 1.5%. That the paper's runs included the cant factor is my guess, not confirmed. Use tf (78 s) as the firm check and fuel with a tolerance.

Curved-Moon braking LP: state (h, downrange x, v_h, v_x, z), with `h'' = u_h - mu/r^2 + v_x^2/r` and `v_x' = u_x - v_x*v_h/r`. Evaluate the nonlinear terms on the previous iterate and re-solve until final mass changes < 0.2 kg (took 3 iterations).

[Prototype] Chandrayaan-3-like braking: 30 km, 1680 m/s to zero velocity at 1683 m above the reference sphere (800 m over 883 m terrain); 1729 kg; thrust 1480-3040 N; Isp 310 s (ASSUMED; not given in the sources read).

| Quantity | Value |
|---|---|
| Delta-v / propellant | 1928-1929 m/s / 812 kg |
| Flight time | 815-855 s (fuel flat to < 0.2 kg) |
| Downrange | 721-787 km (set by tf) |
| One solve (N = 120, 3 iterations) | 0.57 s; 7-9 point tf scan 1-2.4 s |
| Independent RK45 replay of the controls | final altitude 24 m off, speed 0.05 m/s off |
| Isp 300 / 320 | 829 / 796 kg |

The 815-855 s is consistent with the roughly 12 min rough braking plus a few minutes of fine braking reported above. Flight time is nearly free for fuel, so downrange can be specified and tf solved for. This lumps rough braking and fine braking, with no attitude hold, so it is a lower-bound style comparison, not a replica.

Other delta-v for the chain [Prototype, two-body]: 100 x 100 km to 100 x 30 km descent-orbit insertion = 15.9 m/s; perilune speed 1681.6 m/s (matches the 1.68 km/s quoted for Chandrayaan-3).

Apollo guidance implementation (tgo = time to go, positive): `a = 12(rT - r)/tgo^2 - 6(vT + v)/tgo + aT`; `thrust_acc = a - (g_moon + curvature)`; freeze commands for the last 2-5 s to avoid the 1/tgo^2 singularity.
[Prototype] High gate to low gate (7515 ft, 4.5 nmi out, to 512 ft, 2000 ft out, 100 s): delta-v 790-793 ft/s versus 801 ft/s from the TN D-6846 table (6176 - 5375), about 1% difference, insensitive to the assumed target acceleration (three values tried). Initial horizontal speed was taken as sqrt(506^2 - 145^2) ft/s.

Gravity turn [Prototype]: constant anti-velocity thrust of 3040 N from the Chandrayaan-3-like state takes 905 s to slow to 30 m/s and would end 110 km below the surface (2400 N: 297 km below). A pure gravity turn from PDI is therefore infeasible at lunar-lander thrust-to-weight; show it as the "why guidance is needed" case, or use it only for the final near-vertical segment.

Suggested phase model to replace DESCENT_H = 1.0: DOI burn, half-orbit coast (about 57 min), braking (LP), approach (polynomial guidance), hover and retarget (hazard step), terminal descent at constant rate.

### Gaps
- No official ISRO table of flown Chandrayaan-3 delta-v, throttle history, Isp, total descent downrange or measured touchdown speed was found. Do not hard-code a downrange figure.
- Apollo actual flown delta-v was not extracted; the table above is premission.

## Q3. Hazard detection, dispersion ellipse, Monte Carlo landing

### Takeaway
Plane-fit slope and residual roughness over a lander-sized window, then convolve the safe mask with the landing dispersion ellipse; on the project's 3200 x 3200, 5 m Site01 DEM this takes about 5 s in total. The DEM can support slope screening but not rock-scale hazard detection.

### Cited Findings
- Artemis III landing criteria as briefed: land within 6 deg latitude of the South Pole, landing surface slope (over 100 m) < 10 deg, EVA slope (2 km) < 20 deg, land within 100 m of a target - [NASA HLS update 2024](https://ntrs.nasa.gov/api/citations/20240009596/downloads/ArtemisHLSUpdate_2024.pdf); same in [2025 overview](https://ntrs.nasa.gov/api/citations/20250009323/downloads/ArtemisOverview2025IntSPAPPSChallenge.pdf)
- LOLA 5 m/pix south-pole site DEMs ship with slope and uncertainty layers; reported median RMS height error about 0.30-0.50 m and median RMS slope error about 1.5-2.5 deg in the regions of interest - [PGDA product 78](https://pgda.gsfc.nasa.gov/products/78)
- ALHAT treated a 30 cm rock as a hazard and used Monte Carlo analysis for the probability of finding a safe site - [NTRS 20080009586](https://ntrs.nasa.gov/api/citations/20080009586/downloads/20080009586.pdf) (from search summary)
- A footprint-based method evaluates slope and roughness at touchdown for every lander orientation and calls a site safe only if both are under threshold - [arXiv 2305.04249](https://ar5iv.labs.arxiv.org/html/2305.04249)
- Detecting small rocks needs terrain resolution of at least half the maximum tolerable rock height - [arXiv 2409.09309](https://arxiv.org/html/2409.09309v2) (from search summary)

### Inferences
- The project's own note (src/rover/service.py) says about 90% of 5 m pixels at Site01 are interpolated, so small rocks and craters are not resolved. With a 30 cm rock criterion, rock detection from this DEM is impossible; add a statistical rock-abundance or synthetic-crater layer and label it synthetic.
- Method: (1) least-squares plane in a w x w window using `scipy.ndimage` separable filters: slope = atan|grad|, roughness = sqrt(var(z) - var(plane)); (2) `safe = (slope <= s_max) & (rough <= r_max)`, plus a margin of about 1.5-2.5 deg for DEM slope uncertainty; (3) `P_safe = fftconvolve(safe, rotated 2D Gaussian ellipse)`; (4) Monte Carlo by sampling touchdown points from the ellipse, report P with `1.96*sqrt(p(1-p)/N)`; (5) rank by P_safe, then distance to target, illumination, comms.
- [Prototype] 5x5 window (25 m): median slope 12.2 deg, 90th percentile 20.4 deg; median roughness 0.13 m, p90 0.27 m. Safe fraction: 36% (10 deg, 0.5 m), 25% (8 deg, 0.5 m), 9% (5 deg, 0.3 m). Plane fit 2.8 s, ellipse convolution 2.1 s, 100,000 Monte Carlo samples 4 ms. Roughness thresholds are illustrative assumptions.
- [Prototype] With a 1-sigma ellipse of 100 m x 50 m there are places with P_safe = 1.0 (median over the tile 0.21), so use larger dispersions (e.g. Apollo-scale kilometres) to show the contrast between eras, and apply a secondary ranking criterion.
- Closing the loop: draw dispersed PDI states (position, velocity, mass, thrust bias, Isp), fly the closed-loop polynomial guidance with a vectorised NumPy integrator, collect touchdown points and speeds, and test them against the hazard map and the 2 m/s / 0.5 m/s touchdown limits. This gives a derived ellipse instead of an assumed one. Not prototyped.

### Gaps
- No primary source for a Chandrayaan-3 slope or rock threshold or landing-box size was obtained in this research.
- No official roughness threshold was found for Artemis.

## Q4. Reference mission numbers for validation; GMAT / poliastro

### Takeaway
The best end-to-end check is the Artemis II free return: given only TLI epoch, closest-approach time and altitude, the prototype predicted return time within 0.2 h and maximum distance matching the NASA figure to about 12 km (under the stated radius convention). Do not build on poliastro, which is archived; GMAT is the external cross-check.

### Cited Findings
Artemis II (April 2026):
- Closest approach about 4,067 miles (6,545 km) above the Moon around 7:00 p.m. EDT April 6; maximum distance from Earth 252,756 miles (406,771 km) - [NASA flight day 6](https://www.nasa.gov/blogs/missions/2026/04/06/artemis-ii-flight-day-6-crew-wraps-historic-lunar-flyby/)
- TLI April 2, 7:49 p.m. EDT; splashdown April 10, 8:07 p.m. EDT - [Britannica](https://www.britannica.com/topic/Artemis-II)
- Pre-flight: flyby altitude 4,000-6,000 miles depending on launch date; TLI performed by Orion's main engine from a high Earth orbit - [press kit](https://www.nasa.gov/wp-content/uploads/2026/01/artemis-ii-press-kit.pdf)

Artemis I (launch 2022-11-16 06:47:44 UTC) Orion burns, reference / flown, m/s - [Artemis I trajectory history, NTRS 20230010149](https://ntrs.nasa.gov/api/citations/20230010149/downloads/Artemis1-History%20Rev%201.pdf):

| Burn | Reference | Flown |
|---|---|---|
| Outbound powered flyby | 178.68 | 178.64 |
| DRO insertion | 110.48 | 110.63 |
| DRO departure | 145.29 | 138.48 |
| Return powered flyby | 293.00 | 292.90 |

- Same paper: an earlier EM-1 free-return design had 7.16 days flight time and 8,118 km flyby altitude (launch 2021-12-01). Press kit gives Artemis I closest approach as about 80 miles - [history paper](https://ntrs.nasa.gov/api/citations/20230010149/downloads/Artemis1-History%20Rev%201.pdf); [press kit](https://www.nasa.gov/wp-content/uploads/2026/01/artemis-ii-press-kit.pdf)

Chandrayaan-3:
- Translunar orbit 288 x 369,328 km; lunar orbit insertion to 164 x 18,074 km - [PIB document](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2023/aug/doc2023825244401.pdf)
- LOI burn lasted 1835 s on 5 August 2023 - [ISRO update](https://www.isro.gov.in/Ch3_Lunar_Orbit_Insertion_Press_Release.html)

Tools:
- poliastro was archived on 14 October 2023 and will not be developed further; its listed features do not mention three-body or lunar transfer work - [GitHub](https://github.com/poliastro/poliastro)
- GMAT's documented B-plane tutorial with a differential corrector is for Mars - [GMAT tutorial](https://documentation.help/GMAT/Mars_B_Plane_Targeting.html)

### Inferences
[Prototype] Artemis II free-return check. Inputs: TLI 2026-04-02 23:49 UTC (impulsive, from a 185 km, 28.5 deg circular orbit, a simplification of the real high-orbit departure), perilune 6545 km at +95.18 h, vacuum return perigee 40 km (assumed). Solved with a 3x3 damped Newton (5 iterations, about 23 s including seed searches):

| Output | Prototype | Reported |
|---|---|---|
| Time from TLI to Earth return | 192.15 h (perigee) | 192.3 h (splashdown) |
| Maximum geocentric distance | 413,161 km; minus 6378 km = 406,783 km | 406,771 km |

The distance match assumes NASA's figure is measured from Earth's surface (or equivalent radius offset); I did not find that convention stated. The solved TLI delta-v (3150 m/s from 185 km circular) is not comparable with the flown burn. Seeding needs care: aim the first stage ahead of the Moon's leading edge; a pure far-side aim point did not converge.

Suggested validation table for tests:
1. Free return: return time within +/-3 h and max distance within 1% of Artemis II.
2. South-pole targeter: residuals < 1 km, < 0.01 deg.
3. LP guidance: Mars case tf within 78 +/- 3 s.
4. Apollo approach phase: delta-v within 5% of 801 ft/s.
5. Full Apollo-11-like descent: total delta-v near 6775 ft/s (2065 m/s), duration about 12 min premission nominal (not prototyped).
6. Chandrayaan-3-like braking: initial 1.68 km/s from 30 km; delta-v about 1.9 km/s (this one is a model result, not flight truth).

- For poliastro-like convenience, a few dozen lines of own element/Lambert utilities plus SciPy is enough. Forks of poliastro exist, but their status was not checked here.

### Gaps
- No TLI delta-v for Artemis II or for Chandrayaan-3 was found; Chandrayaan-3 per-burn delta-v values were not found.
- No official GMAT lunar-transfer sample with perilune/inclination targeting was confirmed; GMAT was not run.

## Supplementary: launch ascent upgrade (not one of the four key questions; lightly researched)

### Takeaway
Replace the planar ascent's terminal steering with 3D Powered Explicit Guidance (or linear-tangent steering) for the exo-atmospheric stage, with Earth rotation and a launch azimuth tied to the targeter's RAAN.

### Cited Findings
- PEG is an explicit, fuel-optimal 3-DOF algorithm generating thrust pointing, descended from linear tangent guidance, used by Shuttle and (modified) by SLS for exo-atmospheric flight - [NTRS 20180002035](https://ntrs.nasa.gov/api/citations/20180002035/downloads/20180002035.pdf); [AAS 25 paper, NTRS 20250011251](https://ntrs.nasa.gov/api/citations/20250011251/downloads/PEG_ASC25_Mahajan.pdf) (from search summary)

### Inferences
- Keep the US76 atmosphere and gravity turn for the atmospheric stage; add an ECI 3D state, rotating-atmosphere relative velocity, `cos(i) = cos(lat)*sin(azimuth)`, J2, and linear-tangent/PEG for the upper stage; hand the insertion state to the Q1 targeter. Launch time then follows from the required RAAN. Not prototyped.

### Gaps
- No ascent validation numbers (loss budget, insertion accuracy) were researched.
