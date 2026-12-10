# Lunar south-pole communication and navigation relay constellations (research notes, December 2026)

Conventions in these notes: "(excerpt)" means the figure came from a search-result excerpt and the document was not opened and checked. Everything under "Inferences" is the researcher's reasoning or own calculation, not a published claim.

## Objective: what would most raise fidelity and research value

### Takeaway
The biggest physics error is the dynamics: Earth third-body gravity is missing, and the frozen orbit is referenced to the lunar equator instead of the Earth-Moon orbit plane. The biggest research-value gains are then (a) requirement scoring against NASA LCRNS, (b) DOP and navigation error, (c) a link budget, and (d) Earth visibility with libration and terrain.

### Cited Findings
- The simulator's own source states it does not model Earth third-body, solar gravity, radiation pressure, C22 or mascons, and ignores libration and the 1.54 deg equator tilt. Local files (read only): `/home/hw/ResearchLab/LUNA-OPS/src/lunar_orbit/constellation.py`, `/home/hw/ResearchLab/LUNA-OPS/src/common/lunar_frame.py`. The configured set is 3 satellites, 500 x 8000 km, i = 52.85 deg, argp = 90 deg, RAAN 0/0/90, 10 deg mask (`/home/hw/ResearchLab/LUNA-OPS/configs/mission.json`).
- Frozen-constellation studies define inclination in the Earth Orbit Plane (OP) frame, with frozen condition e^2 + (5/3) cos^2(i_OP) = 1 and argp = 90 deg for southern apolune — [Iiyama and Gao, arXiv 2510.16030](https://arxiv.org/pdf/2510.16030)

### Inferences
Suggested priority order (effort is a rough judgement):
1. Add Earth third-body (plus J2 and C22) numerical propagation and define frozen elements in the OP frame. Low effort, high fidelity gain.
2. Add an "LCRNS scorecard": 2 links for >= 90% of a day, 4 links with GDOP < 6 for >= 40% of a day, evaluated at the worst grid point south of -75 deg. Low effort.
3. GDOP/PDOP/HDOP/VDOP and position error = DOP x ranging error. Low effort. With 3 satellites a 3-D snapshot fix is impossible, so also offer 5/6/8/12-satellite presets and a terrain-aided (height-constrained) 2-D solution.
4. Link budget (rover to relay, relay to Earth) using LCRNS reference-user values. Low effort.
5. Direct-to-Earth (DTE) and relay-to-Earth visibility using DE421 positions and orientation, then terrain horizon masks. Medium effort.
6. Reproduction presets for published constellations (see trade-study section). Medium effort, high research value.

### Gaps
- Only relay-related files were read; the rest of the simulator was not audited.

## Status of LunaNet, Moonlight, LCRNS, Queqiao-2, JAXA and others (orbits, service volumes, frequencies, availability)

### Takeaway
As of December 2026, none of the Western south-pole relay constellations appears to be operating: Altus-1 (IM-3) has slipped to 2027, Lunar Pathfinder is no earlier than 2027, Moonlight initial service targets end-2028, and Queqiao-2 is on orbit. The LCRNS Services Requirements Document gives concrete, scoreable numbers.

### Cited Findings
LunaNet / LANS signal standard
- LSIS Augmented Forward Signal (AFS) Vol. A, Version 1, 29 January 2025 (applicable document of LNIS V5): carrier 2492.028 MHz, RHCP; I channel 1.023 Mchip/s at 500 sym/s; Q (pilot) 5.115 Mchip/s; receiver reference bandwidth 15.944 MHz (TBC) — [LSIS-AFS Vol. A](https://www.nasa.gov/wp-content/uploads/2025/02/lunanet-signal-in-space-recommended-standard-augmented-forward-signal-vol-a.pdf)
- Same document: received power on surface -160 to -147 dBW (TBC), for a 0 dBi RHCP antenna and 5 deg mask; SISE position <= 40 m (95%, over 24 h, TBC); SISE velocity <= 1 cm/s (95%, TBC). SISE = root-sum-square of broadcast-versus-true position and c x time errors — [LSIS-AFS Vol. A](https://www.nasa.gov/wp-content/uploads/2025/02/lunanet-signal-in-space-recommended-standard-augmented-forward-signal-vol-a.pdf)

NASA LCRNS (document ESC-LCRNS-REQ-0090, Revision B with DCN 001, 2022-2023; hosted by NASA in 2025). Source for all bullets in this block: [LCRNS SRD](https://www.nasa.gov/wp-content/uploads/2025/08/lunar-relay-services-requirements-document-srd.pdf)
- Service volumes: SV1 = surface south of -80 deg up to 125 km altitude; SV2 = south of -75 deg up to 200 km; SV3 = all latitudes.
- Increment dates as written then: IOC-A 2025, IOC-B 2027, IOC-C 2028 (planning dates from 2022, not current status).
- Operational service availability, averaged over one Earth month (all TBR): nominal 75/85/95% for IOC-A/B/C; critical n/a, 85, 98%; EOC 98% nominal, 99.5% critical. This is (T_expected - T_down)/T_expected, distinct from geometric coverage.
- Constellation sizing table (min % coverage of an Earth day):
  - IOC-A, SV1: Ka 1 link (return only), S 1 link, AFS 1 link; 70% (TBR).
  - IOC-B, SV1: Ka 1 link 75%; S 1 link 90%; AFS 2 links 70%; AFS 3 links 40%.
  - IOC-C, SV2: Ka 2 links 75%; S 2 links 90%; AFS/LANS 4 links 40% with max spatial GDOP < 6.
  - EOC, SV3: Ka 2 links 75%; S 2 links 95%; LANS 5 links 99%.
- GDOP < 6 is TBR (LCRNS.3.0130).
- Frequencies (forward / return): proximity S 2025-2110 / 2200-2290 MHz; proximity Ka 23.15-23.55 / 27.0-27.5 GHz; Earth link X 7190-7235 / 8450-8500 MHz and Ka 22.55-23.15 / 25.5-27.0 GHz; AFS 2492.028 MHz.
- PNT: SISE position 13.43 m (3-sigma), SISE velocity 1.2 mm/s (3-sigma, 10 s); two-way measurement error: range 0.93 m, Doppler 0.33 mm/s (3-sigma, 10 s).
- Artemis data volume (TBR): return 3.1 / 3.3 / 6.5 Tbit/day for IOC-A/B/C; EOC links of 60 Mbps return, 10 Mbps forward, 36 kbps low-rate, three of each.

Intuitive Machines (LCRNS-contracted provider)
- IM-3 with Altus-1, the first of five planned Lunar Data Network satellites, is listed for Q1 2027; NASA announced in September 2026 a slip to the "first part" of 2027 — [Wikipedia: IM-3](https://en.wikipedia.org/wiki/IM-3) (secondary source)

ESA Moonlight and Lunar Pathfinder
- Moonlight: five satellites (four navigation, one communications), three ground stations, south-pole priority; initial operations by end-2028, full operations 2030. The press release (which predates the Pathfinder slip) gives no orbit elements, rates or accuracy — [ESA press release](https://www.esa.int/Newsroom/Press_Releases/ESA_launches_Moonlight_to_establish_lunar_communications_and_navigation_infrastructure)
- Lunar Pathfinder flies on Firefly Blue Ghost Mission 2, "no earlier than 2027" — [Firefly mission page](https://fireflyspace.com/missions/blue-ghost-mission-2/)
- Pathfinder indicative ELFO (service guide V004, August 2022): a = 5740 km, periselene 673 km, aposelene 7331 km, e = 0.58, i = 54.856 deg, RAAN 0, argp 86.322 deg; design life > 8 years — [SSTL Service Guide V004](https://www.sstl.co.uk/getmedia/9efe3cc5-6b5b-4fd1-bbd7-443bc2d21848/Lunar-Pathfinder-Service-Guide-V004.pdf)

China Queqiao
- Queqiao-2 (launched March 2024): reported frozen orbit 254.3 x 16,941.1 km, i = 119.249 deg, period 26.18 h, though a tracker reported a different orbit (1992 x 18,679 km); planned orbit was 200 x 16,000 km, 62.4 deg, 24 h. 4.2 m X-band dish (about 44 dBi) to the surface; 0.6 m Ka-band to Earth (about 100 Mbit/s average); surface return 50 kbit/s via omni, 5 Mbit/s via dish — [Wikipedia: Queqiao-2](https://en.wikipedia.org/wiki/Queqiao-2) (secondary)
- Broader Queqiao constellation: pilot around 2030, basic constellation around 2040, per 2023 announcements (excerpt) — [SpaceDaily](https://www.spacedaily.com/reports/China_to_develop_satellite_constellation_for_deep_space_exploration_999.html)

Japan
- JAXA LNSS: a demonstration satellite in a stable ELFO, an eight-satellite baseline in two ELFO planes, SISE target about 20 m RMS after filter convergence; interoperability demonstration targeted 2028 (excerpt; direct download timed out) — [JAXA slides](https://bsgn.esa.int/wp-content/uploads/2024/02/06-Masaya_Murata_JAXA_presentation.pdf). A later NASA paper proposes the LANS interoperability demonstration in 2029 (excerpt) — [NTRS 20250009447](https://ntrs.nasa.gov/api/citations/20250009447/downloads/LANS_Demo_ION_Paper_v1_3.pdf?attachment=true)

### Inferences
- Label simulator presets with their source and date: "Lunar Pathfinder indicative orbit (2022)" is the only provider orbit found with a full element set from the operator.
- The simulator's 500 x 8000 km orbit (a about 5987 km, e 0.626, period 11.55 h) is close to Pathfinder's class, so it is a plausible hypothetical.
- Three separate quantities should not be conflated in the UI: geometric coverage (% of Earth day with k links), operational availability (uptime over a month), and PNT availability (4 links with GDOP < 6).

### Gaps
- The LNIS v5 main document and any newer LCRNS SRD revision were not checked; the SRD values may be superseded.
- Altus orbit elements: not found. (The tulip paper below uses an "LDN-inspired" ELFO; it is not an official Altus orbit.)
- Moonlight orbit elements and data rates: not found.
- No 2025-2026 official update on the Queqiao constellation; no China frequency allocation document checked.
- Korea, India and other providers were not researched.

## Link budget parameters for rover-to-relay and relay-to-Earth

### Takeaway
A complete, citable budget can be built from the LCRNS reference-user table (user EIRP, G/T, rates, losses, Eb/N0 thresholds), Lunar Pathfinder's relay-side EIRP and G/T, and LEGS ground-station G/T. Relay-side values for a LCRNS-class relay's Earth link were not found.

### Cited Findings
LCRNS reference users, S-band and Ka-band (return rate / user EIRP / forward rate / user G/T) — [LCRNS SRD, Table 3-6](https://www.nasa.gov/wp-content/uploads/2025/08/lunar-relay-services-requirements-document-srd.pdf)

| User | S-band | Ka-band |
|---|---|---|
| Crewed lander | 36 kbps / 34 dBW / 36 kbps / -5 dB/K | 50 Mbps / 53 dBW / 10 Mbps / 15 dB/K |
| Crewed surface vehicle | 10 kbps / 28 dBW / 10 kbps / -12 dB/K | 5 Mbps / 44 dBW / 1 Mbps / 6 dB/K |
| Robotic orbiter/lander | 5 kbps / 25 dBW / 5 kbps / -15 dB/K | 5 Mbps / 44 dBW / 1 Mbps / 6 dB/K |
| CubeSat / small payload | 1 kbps / 18 dBW / 1 kbps / -22 dB/K | 1 Mbps / 35 dBW / n/a |
| Quiescent telemetry | 0.25 kbps / 11 dBW / 0.25 kbps / -29 dB/K | n/a |

- Same table's notes: 8 dB multipath fading for surface users; 3 dB implementation loss; user antenna axial ratio 3 dB with worst-case polarization angle; Eb/N0 4.1 dB (rate-7/8 LDPC, BER 1e-8; S > 30 kbps, Ka > 2 Mbps), 2.8 dB (rate-1/2 LDPC, lower rates), 1.7 dB (BER 1e-5, quiescent). Rates are framed rates before FEC — [LCRNS SRD](https://www.nasa.gov/wp-content/uploads/2025/08/lunar-relay-services-requirements-document-srd.pdf)

Lunar Pathfinder relay side — [SSTL Service Guide V004](https://www.sstl.co.uk/getmedia/9efe3cc5-6b5b-4fd1-bbd7-443bc2d21848/Lunar-Pathfinder-Service-Guide-V004.pdf)
- S-band: forward 2066-2091 MHz, EIRP > 20.14 dBW at 7.1 deg off-axis (half-power beamwidth edge); return 2243-2270 MHz, G/T > -10.13 dB/K at 6.1 deg.
- UHF: forward 390-405 MHz, EIRP > 7.85 dBW at 38.7 deg; return 435-450 MHz, G/T > -22.47 dB/K at 36.8 deg.
- Proximity rates 0.5 kbps to 2 Mbps; Earth link X-band, return <= 5 Mbps, forward up to 30 kbps.
- Example user cases: surface lander EIRP 21.5 dBW, G/T -19.2 dB/K at the pole; low-gain orbital phase EIRP 9 dBW, G/T -23.4 dB/K.

Earth ground stations
- LEGS (20 m in this brochure revision; White Sands, Matjiesfontein, Geraldton TBC): forward EIRP min 86 dBW (X), 89 dBW (Ka); return G/T min 39 dB/K (X), 47.5 dB/K (Ka); max return symbol rate 20 Msps (X), 200 Msps (Ka); values preliminary — [LEGS brochure r25](https://explorers.larc.nasa.gov/2023APPROBE/pdf_files/LEGS%20Brochure%20r25%201.pdf)
- Parametric study (Booth and Marsden, NASA/TM-2019-220203) G/T at 2.203 / 8.475 / 26.25 GHz: 11 m: 17.50 / 29.20 / 39.02; 18 m: 21.78 / 33.48 / 43.30; 34 m: 27.30 / 39.02 / 48.82 dB/K. Assumptions: 450,000 km, 10 deg elevation, 55% efficiency, 316.23 K system temperature, -3 dB each for implementation, pre-antenna and pointing losses, 3 dB margin — [NTRS 20190033430](https://ntrs.nasa.gov/api/citations/20190033430/downloads/20190033430.pdf)
- DSN 34 m authoritative values are in the 810-005 handbook, module 104 (not opened) — [DSN 810-005 module 104](https://deepspace.jpl.nasa.gov/dsndocs/810-005/104/104P.pdf)

### Inferences
Formula: C/N0 [dBHz] = EIRP - FSPL - losses + G/T + 228.6; FSPL = 92.45 + 20 log10(f_GHz) + 20 log10(d_km); margin = C/N0 - 10 log10(R_bps) - required Eb/N0.

Worked checks (own arithmetic; usable as unit tests):
- FSPL: 178.6 dB (2.25 GHz, 9000 km); 179.5 dB (2492.028 MHz, 9000 km); 200.2 dB (27.25 GHz, 9000 km); 223.2 dB (8.475 GHz, 405,000 km); 232.9 dB (26 GHz, 405,000 km).
- Crewed surface vehicle S return into a Pathfinder-like relay: 28 - 178.6 - (8 + 3) - 10.13 + 228.6 = 56.9 dBHz; 10 kbps needs 40 + 2.8 = 42.8 dBHz; margin about 14 dB (polarization loss not included).
- Relay Ka downlink at 100 Mbps into LEGS (47.5 dB/K), 405,000 km, Eb/N0 4.1 dB, 3 dB implementation, 3 dB margin, no atmosphere: required relay EIRP about 80 + 4.1 + 6 + 232.9 - 228.6 - 47.5 = 46.9 dBW.
- Range varies a lot over an elliptical orbit, so data rate should be computed per time step and integrated into Gbit/day, then compared with demand.
- The 8 dB multipath figure is a requirements-sizing assumption; apply it as a toggle for surface users, not as a terrain model.

### Gaps
- No published LCRNS/Altus/Moonlight relay antenna sizes, transmit powers or G/T were found; the SRD specifies the user side, not the relay design.
- Pathfinder numbers are from a 2022 guide; later versions may differ.
- Rain/atmospheric attenuation at Ka (DSN module 105) and Moon thermal noise in the relay antenna beam were not researched.

## Navigation: PDOP and ranging accuracy

### Takeaway
Lunar PNT studies use the standard GNSS geometry matrix; position error is DOP times user range error, with range error dominated by relay orbit and clock knowledge (SISE). South-pole geometry is weak for small constellations because visible satellites cluster overhead.

### Cited Findings
- H row = [u_i^T, 1] with u_i the user-satellite unit vector; GDOP = sqrt(tr((H^T H)^-1)); sigma_pos+clk = GDOP x sigma_p; needs >= 4 visible satellites and full rank — [Koblick and Casey, arXiv 2607.10482](https://arxiv.org/pdf/2607.10482)
- User navigation error under cold start can be estimated as GDOP x UERE; without an atmosphere, UERE is likely driven by satellite clock and ephemeris error — [Pereira and Selva, arXiv 2010.08706](https://arxiv.org/pdf/2010.08706)
- SISE specifications: 13.43 m 3-sigma ([LCRNS SRD](https://www.nasa.gov/wp-content/uploads/2025/08/lunar-relay-services-requirements-document-srd.pdf)); <= 40 m 95% interoperability ceiling ([LSIS-AFS](https://www.nasa.gov/wp-content/uploads/2025/02/lunanet-signal-in-space-recommended-standard-augmented-forward-signal-vol-a.pdf))
- Relay orbit determination model used in one study: two-way X-band from three LEGS sites, noise 1 m range and 0.1 mm/s range-rate (1-sigma), 10 deg station mask, 60 s sampling; dynamics 20x20 lunar gravity plus Earth and Sun; EKF covariance with initial 100 m position, 1 m/s velocity sigma and process acceleration noise 1e-7 km/s^1.5; epoch 1 Jan 2030. OD error grows with semi-major axis — [Iiyama and Gao](https://arxiv.org/pdf/2510.16030)

### Inferences
- PDOP = sqrt(Q11+Q22+Q33) with Q = (H^T H)^-1; express H in local East-North-Up to get HDOP = sqrt(Qee+Qnn), VDOP = sqrt(Quu), TDOP = sqrt(Qtt) (standard GNSS algebra).
- If SISE errors are treated as Gaussian, 13.43 m 3-sigma is about 4.5 m 1-sigma. State this as an assumption: SISE is a 3-D-plus-clock norm, not strictly a per-line-of-sight range error. Add receiver noise in root-sum-square.
- With a known terrain height (DEM-aided), add a pseudo-measurement along local up; then 3 satellites can give a horizontal-plus-clock fix. This is the most useful way to show navigation with the current 3-satellite set.
- Cheap extensions: weighted DOP with elevation- or range-dependent sigma; Doppler/pseudorange accumulation over time (batch least squares) for 1-2 satellite navigation.

### Gaps
- No published receiver-noise (code tracking jitter) model for AFS was extracted; NASA's April 2026 AFS performance assessment is the place to look (not opened) — [NTRS 20260003089](https://ntrs.nasa.gov/api/citations/20260003089/downloads/AFS_Performance_Assessment_April2026_v3.pdf)
- No ION paper on lunar user-error budgets was opened.

## Perturbations for ELFOs and cheap SciPy propagation

### Takeaway
Earth third-body gravity is by far the most important missing term for this orbit class; J2 and C22 are small and similar in order, and a degree-2 + Earth model runs in seconds to tens of seconds per satellite-year with SciPy. Enabling J2 alone does not make the current model meaningfully better.

### Cited Findings
- Constants (DE421): GM_moon = 4902.80008 km^3/s^2, GM_earth = 398600.4362, reference radius 1738.0 km, J2 = 203.27326e-6, C22 = 22.38977e-6 — [Williams, Boggs and Folkner, DE421 lunar memo](https://ssd.jpl.nasa.gov/ftp/eph/planets/ioms/de421_moon_coord_iom.pdf)
- The Earth is the largest perturbation above about 1500 km altitude (cited from earlier work); analytical frozen conditions assume Earth in a circular orbit, so high-fidelity runs drift and need station-keeping — [Pereira and Selva](https://arxiv.org/pdf/2010.08706)
- Their reference high-fidelity setup: GMAT, LP165P 10x10, DE405, Earth + Sun third body, solar radiation pressure (Cr 1.8, 3 m^2) — [Pereira and Selva](https://arxiv.org/pdf/2010.08706)
- Frozen condition in the OP frame: e^2 + (5/3) cos^2 i_OP = 1 — [Iiyama and Gao](https://arxiv.org/pdf/2510.16030). The underlying reference is T. Ely, "Stable Constellations of Frozen Elliptical Inclined Lunar Orbits", J. Astronaut. Sci. 53, 301-316, 2005 (not opened) — [DOI](https://doi.org/10.1007%2FBF03546355)

### Inferences
Own SciPy experiment (December 2026). Setup: DOP853, rtol 1e-10; state = point mass + J2 + C22 (Moon rotating uniformly) + Earth third body a = mu_E [(r_E - r)/|r_E - r|^3 - r_E/|r_E|^3]; Earth on a fixed Keplerian ellipse (a 384,400 km, e 0.0549) inclined 6.68 deg to the lunar equator about the x axis. No Sun, SRP, higher gravity, libration or lunar-orbit precession, so treat numbers as indicative. Scripts (temporary): `/tmp/claude-1000/s/165364505930/scratchpad/work/pert.py` and `/tmp/claude-1000/s/165364505930/scratchpad/work/pert_op.py`.

Current orbit, elements referred to the lunar equator (as configured):

| Case | after 30 d (e, i, argp) | after 365 d (e, i, argp) |
|---|---|---|
| J2 only, RAAN 0 | 0.6264, 52.85, 90.6 | 0.6264, 52.85, 97.8 |
| J2+C22+Earth, RAAN 0 | 0.634, 52.7, 92.1 | 0.397, 53.6, 77.2 (periselene alt 1872 km) |
| J2+C22+Earth, RAAN 90 | 0.633, 53.5, 91.9 | 0.537, 60.9, 86.9 (periselene alt 1038 km) |

Same element values referred to the Earth orbit plane instead (full model, 1 year):
- RAAN 0: e stays 0.589-0.647, i 52.3-55.1 deg, argp 86.2-94.0 deg.
- RAAN 90: e stays 0.590-0.626, i 52.7-53.7 deg, argp 87.8-92.4 deg.

So the configured set is not actually frozen under Earth gravity; changing the reference plane largely fixes it.

Maximum position difference of pure Kepler from the J2+C22+Earth model: RAAN 0: 121 km (1 d), 269 km (3 d), 472 km (7 d), 941 km (30 d); RAAN 90: 56, 185, 553, 1444 km. Including Earth only (no J2/C22) differs from the full model by 3-63 km over 1-30 d for RAAN 90, but by 88-2583 km for RAAN 0 (along-track phase accumulation), so keep J2 and C22.

Cost: about 10-35 s CPU per satellite-year per case in unoptimised Python.

Implementation advice:
- Use `solve_ivp(method="DOP853", dense_output=True)` once per satellite and cache; or stack all satellites into one state vector.
- Take Earth (and Sun) position from de421.bsp, pre-sampled and spline-interpolated; rotate to the body-fixed frame with DE421 libration angles for C22.
- Validation tests: Jacobi/energy conservation with perturbations off; J2 secular rates against the existing analytic formula; element history against GMAT-class published behaviour; frozen-orbit boundedness over 1 year.

### Gaps
- No lunar publication was found that tabulates Keplerian-versus-perturbed position error for this orbit class, so the table above is not independently validated.
- Higher-degree gravity (mascons) and SRP effects were not quantified; one study uses 20x20 and another 10x10.

## Direct-to-Earth visibility with terrain and libration (DE421)

### Takeaway
At the south pole the Earth sits within a few degrees of the horizon and moves with libration, so DTE is roughly half-time and strongly site-dependent. It is computable offline with DE421 positions, the DE421 lunar orientation kernel and a DEM horizon mask.

### Cited Findings
- Earth's centre moves within +/-8.16 deg longitude and +/-6.87 deg latitude (maximum libration) and subtends 1.9 deg; polar DTE is possible about half of each sidereal month — [Bryant, IPN Progress Report 42-176C](https://ipnpr.jpl.nasa.gov/progress_report/42-176/176C.pdf)
- Method there: horizon mask at 1 deg azimuth spacing from a composite of two DEM resolutions; DTE reported for any part, 50% and 100% of the Earth disk visible; radar-derived (GSSR) DEM — [Bryant](https://ipnpr.jpl.nasa.gov/progress_report/42-176/176C.pdf)
- Site B1, 2 m height, uniform-libration assumption: 65.16 / 58.24 / 51.33% (0/50/100% disk); using actual 2009-2028 motion: 63.47 / 58.61 / 53.95%. Raising to 128 m changes the 0% figure only from 65.16 to 65.56%. Other sites in the same table range about 62-71% (0% metric) — [Bryant, Tables 4 and 6](https://ipnpr.jpl.nasa.gov/progress_report/42-176/176C.pdf)
- LOLA-based polar illumination and Earth visibility at 240 m/pixel: Mazarico et al. 2011, Icarus, "Illumination conditions of the lunar polar regions using LOLA topography" (abstract record only; its numbers were not verified) — [ADS](https://ui.adsabs.harvard.edu/abs/2011Icar..211.1066M)
- Orientation files: `moon_pa_de421_1900-2050.bpc` must be loaded with `moon_080317.tf` — [NAIF kernel comments](https://naif.jpl.nasa.gov/pub/naif/generic_kernels/pck/moon_pa_de421_1900-2050.cmt)
- Mean-Earth frame from principal-axis: M = Rx(-0.30") Ry(-78.56") Rz(-67.92") P — [DE421 lunar memo](https://ssd.jpl.nasa.gov/ftp/eph/planets/ioms/de421_moon_coord_iom.pdf); the same angles appear in [moon_080317.tf](https://naif.jpl.nasa.gov/pub/naif/generic_kernels/fk/satellites/moon_080317.tf)

### Inferences
Algorithm: (1) site vector in MOON_ME (LOLA map frame); (2) Earth-centre vector relative to the Moon from de421.bsp at each epoch; (3) rotate ICRF to MOON_PA with the binary PCK, then to MOON_ME; (4) topocentric vector (Earth minus site) to azimuth/elevation in local ENU; (5) compare with horizon(azimuth) from the DEM, including lunar curvature, at elevation minus, zero and plus 0.95 deg for disk limb/centre; (6) repeat per ground station for Earth rotation (station elevation >= 5-10 deg), and for relay-to-Earth add lunar occultation of the relay.
- At the exact pole on a smooth sphere the Earth's elevation oscillates by roughly +/-6.9 deg around zero, so terrain of a few degrees changes availability strongly.
- Statistics depend on the window (18.6-year nodal cycle), so report the date range.
- A 72 h surface mission can fall entirely in an Earth-visible or Earth-hidden stretch; show a calendar, not just a percentage.
- No de421.bsp or lunar PCK was found under /home/hw (searched to depth 6). For offline use these three files must be downloaded once and recorded in the data manifest. `skyfield` is already in requirements.txt; its lunar-frame API was not verified here.

### Gaps
- No verified LOLA-based DTE percentage for a named Artemis candidate site was obtained.

## Constellation trade studies worth reproducing, with validation numbers

### Takeaway
Three recent studies give reproducible targets: Iiyama and Gao (Walker ELFO families, 5 deg mask), Koblick and Casey (LCRNS IOC-C scorecard, 0 deg mask, full elements for the ELFO cases), and a smaller single-author DOP sweep.

### Cited Findings
Study A, [Iiyama and Gao, arXiv 2510.16030](https://arxiv.org/pdf/2510.16030)
- Setup: 5000 Fibonacci-sphere users, one orbital period at 1 min, 5 deg mask; "South Pole" is latitude poleward of 70 deg; a swept 4000-16000 km, i_OP 40-65 deg; e from frozen condition; argp 90; mean anomaly M = 2 pi (i-1)/N_per_plane + 2 pi p f / N_s; a <= 15,478 km (48 h).
- Minimum satellites, South ELFO, south pole: 12 for 99% four-fold coverage, 16 for PDOP <= 6 at 99%. North+South ELFO: 16 / 24. Circular frozen: 12 / 18.
- South-ELFO table (planes/satellites: 4-fold coverage %, PDOP<=6 %, PDOP<=3 %): 2/6: 53.43, 28.37, 4.90; 3/6: 84.36, 44.69, 13.56; 2/8: 88.60, 72.77, 22.32; 4/8: 90.28, 69.35, 28.74; 3/9: 95.01, 80.07, 38.80; 2/10: 98.51, 85.72, 45.26; 3/12: 100, 96.67, 69.65; 4/12: 100, 95.20, 68.62; 2/16: 100, 99.92, 84.86.
- With one failed satellite, 2/6 drops to 20.13% four-fold coverage versus 81.95% for 3/6.

Study B, [Koblick and Casey, arXiv 2607.10482](https://arxiv.org/pdf/2607.10482) (preprint, industry authors)
- ELFO: a = 12,000 km, e = 0.69, i = 56.5 deg, argp = 90 deg. 5 satellites, 3 planes: RAAN 108.60, 165.21, 269.50 with true anomalies (173.84, 271.87, 80.71, 166.98, 198.56) in a 1-1-3 distribution. 6 satellites, 6 planes: RAAN 340.94, 344.67, 106.31, 212.22, 172.15, 91.63; true anomaly 165.00, 6.64, 164.21, 195.82, 312.13, 61.50.
- Setup: SV2 grid, 6 altitude layers 0-200 km, 64 points per layer, 5 min steps, 23 days, 0 deg spherical mask, no terrain; worst grid point, sliding 24 h windows.
- Results, worst point: two-link availability 100% for all; GDOP<6 fraction 55.90% (6-sat ELFO) and 46.87% (5-sat ELFO), versus 75.35% and 43.61% for 6- and 5-satellite "tulip" three-body orbits; Earth occultation total about 18 h for ELFO, 0 for tulip.

Study C, [Baweja, arXiv 2607.06212](https://arxiv.org/pdf/2607.06212) (single-author preprint)
- a = 6142 km, e = 0.6, i = 57.7 deg, argp 90, 5 deg mask, spherical Moon, Keplerian; pole user.
- (satellites: % time >= 4 visible, median GDOP, % time GDOP<6): 5: 72, 9.6, 21; 6: 99, 21.5, 16; 8: 100, 7.3, 40; 12: 100, 5.2, 80; 16: 100, 4.3, 96; 24: 100, 3.4, 100.
- Three surface beacons (2 km high, about 50 km from a -80 deg user) reduce median GDOP from 16.2 to 1.6.

Other
- DEM-constrained ITU study: eight-satellite, two-plane ELFO gives 100% PDOP <= 6 availability, mean PDOP 1.70 (excerpt) — [ITU record](https://research.itu.edu.tr/en/publications/dem-constrained-constellation-optimization-for-lunar-south-pole-n/)
- Terrain raises average PDOP for LNSS-type constellations (excerpt) — [Scientific Reports](https://www.nature.com/articles/s41598-025-19786-x)

### Inferences
- Best first validation: Study A 2/8, 3/6 and 3/12 rows, or Study B's two ELFO cases (explicit elements, spherical Moon, no terrain, so the current propagator can attempt them). Study A's a for the fault table and the exact RAAN spacing should be confirmed in the paper before asserting tolerances. Study B does not state in the text read which frame or epoch its elements use; expect a few percent of mismatch.
- Study C does not fully specify planes and phasing, so use it for trends only. Its numbers differ markedly from Study A and the ITU result, which is itself a lesson: DOP depends strongly on phasing, mask and metric.
- Student experiments: mask-angle sweep; one-satellite failure; 3 to 12 satellites; equator- versus OP-referenced frozen elements over a year; surface beacon on a crater rim.

### Gaps
- The research was bounded; no peer-reviewed ION paper was opened, and none of the validation numbers has been reproduced here.
