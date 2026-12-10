# Lunar south pole rover traverse planning: terrain, illumination, thermal and energy modelling (research as of December 2026)

## What do recent (2020-2026) papers and tools do, and what metrics do they report?

### Takeaway
Operational practice (VIPER) is time-windowed planning over sun and Earth-visibility time series with 15 deg slopes, 50 h safe havens and stochastic stress-testing. The recent literature adds a wait action in (x, y, t) search, chance constraints for faults, and slip/terramechanics energy, but usually only one or two of these at once.

### Cited Findings

**VIPER planning (NASA Ames)**
- Shirley and Balaban (June 2022): shadow moves at speeds similar to the rover's average speed, so traverses must be timed to avoid it; comm shadow is avoided completely except during sleep between Earth-view periods (about half of each month) — [NTRS 20220008301](https://ntrs.nasa.gov/api/citations/20220008301/downloads/2022-06-02-spaceops-viper-planning.pdf)
- Same deck, Safe Haven method: horizons for every pixel of a 20 m DEM, lighting and Earth visibility over 6 months, then a search for places where darkness while Earth is below the horizon is at most 50 h — [NTRS 20220008301](https://ntrs.nasa.gov/api/citations/20220008301/downloads/2022-06-02-spaceops-viper-planning.pdf)
- Same deck, first planning algorithm: a cost-constrained travelling salesman problem with time windows over candidate science stations (maximise score; stay within Earth-up time; drives in sun), brute force, 3-6 h runtime. A science station needs 224-335 m of driving and three 1 m drill holes; full success is 6 stations — [NTRS 20220008301](https://ntrs.nasa.gov/api/citations/20220008301/downloads/2022-06-02-spaceops-viper-planning.pdf)
- SHERPA (Balaban et al., SpaceOps 2025, paper 559) is VIPER's primary strategic planner, based on MDP/POMDP methods (Monte Carlo tree search for VIPER) — [SpaceOps 2025](https://publications.spaceops.org/2025/download.php?doc=559__4nupk3n2.pdf)
- SHERPA inputs: sun and comm shadow time series (typically 2 h step), time-to-shadow series, slope maps, PSR boundaries, safe-haven maps by lunar day, ice-stability-depth models; routing at 20 m/pixel — [SpaceOps 2025](https://publications.spaceops.org/2025/download.php?doc=559__4nupk3n2.pdf)
- SHERPA stress-tests plans with stochastic mission simulations that vary vehicle speed, activity durations and power consumption and add events such as comm dropouts, producing robustness and science-productivity metrics. 88 candidate landing sites were compared — [SpaceOps 2025](https://publications.spaceops.org/2025/download.php?doc=559__4nupk3n2.pdf)
- Driving within about 45 deg of the Sun azimuth causes camera glare and forces zigzag driving; SHERPA studied this as a speed penalty — [SpaceOps 2025](https://publications.spaceops.org/2025/download.php?doc=559__4nupk3n2.pdf)

**Time-dependent / illumination-aware search**
- DIC3D-A* (Remote Sensing 18(2):310): A* over (x, y, t) with 8 moves plus wait; hard constraints slope <= 15 deg and visible solar-disk fraction >= 0.6; 1300 m x 1300 m at 5 m near the Shackleton-de Gerlache ridge; hourly DE440 illumination 1 Nov-31 Dec 2026 (1464 snapshots) — [MDPI](https://www.mdpi.com/2072-4292/18/2/310)
- Its metrics: path length, a cumulative illumination score ("CSDV"), a terrain index, runtime. DIC3D-A*: 1072 m, CSDV 173.18, 1.96 s versus distance-only A* 825 m, 80.51. Start-time sensitivity: feasible at 0 h and 90 h, no path found at 180 h (60 s limit) or 360 h. Stated limitation: no incidence angle, battery or thermal model — [MDPI](https://www.mdpi.com/2072-4292/18/2/310)
- CIRsE-Net (Remote Sensing 18(17):2950, 2026): a neural net predicts 72 h continuously lit masks (sun visibility > 0.75), then static A*; 20 deg slope limit, 2 m panel height variant, about 200 m/h reference speed; Dice 0.875 at 5 m and 0.97-0.98 at 20 m. Labels need future data, so the authors treat it as an offline upper bound — [MDPI](https://www.mdpi.com/2072-4292/18/17/2950)
- Otten's CMU thesis on sun-synchronous lunar polar route planning is the standard older reference (2018) — [CMU-RI-TR-18-21](https://publications.ri.cmu.edu/storage/publications/2018/01/thesis_otten.pdf) (title seen in search; not opened)

**Risk-aware planning**
- Lamarre, Malhotra and Kelly (IEEE Aerospace 2024): chance-constrained mission-level planning for a solar rover with random faults (known rate, fixed recovery time); maximise waypoints visited subject to a bound on failure probability, combining offline planning with stochastic reachability; tested on Cabeus orbital maps — [arXiv 2401.08558](https://arxiv.org/abs/2401.08558)
- Earlier companion work on recovery policies argues the fixed safe-haven definition is too restrictive and treats safety as a stochastic reach-avoid problem — [arXiv 2307.16786](https://arxiv.org/pdf/2307.16786) (search summary only)

**Energy, slip and accessibility**
- Chen, Ye, Qiu and Li (Frontiers in Astronomy and Space Sciences, 30 March 2026): slope-penalised Dijkstra on 8-connected 5/10/20 m LOLA DEMs to 31 priority PSRs, 600 traverses per target; terramechanics energy (compaction, bulldozing, gravity) plus a slip sensitivity test. Median path length about 12-50 km; minimum round-trip energy about 0.4-4.4 kWh for the easiest tier — [Frontiers 10.3389/fspas.2026.1764826](https://www.frontiersin.org/journals/astronomy-and-space-sciences/articles/10.3389/fspas.2026.1764826/full)
- Its parameters: rover 500 kg, 4 wheels, radius 40 cm, width 25 cm; soil cohesion 170 N/m^2, friction angle 35 deg, kc 1400 N/m^2, kphi 820,000 N/m^3 — [Frontiers](https://www.frontiersin.org/journals/astronomy-and-space-sciences/articles/10.3389/fspas.2026.1764826/full)
- Its DEM-noise Monte Carlo: 100% traversal success; on one target maximum slope rose 14.68% but energy changed under 1.1%. Stated future work: time-dependent illumination (space plus time), porous PSR regolith, sub-pixel hazards — [Frontiers](https://www.frontiersin.org/journals/astronomy-and-space-sciences/articles/10.3389/fspas.2026.1764826/full)

**Crew traverse tools**
- SEXTANT is a MATLAB planner on LOLA topography with metabolic cost and shadow computation — [paper listing](https://www.researchgate.net/publication/268568423_An_Integrated_Traverse_Planner_and_Analysis_Tool_for_Planetary_Exploration) (search summary only)
- Minimum-metabolic-workload traverses to PSRs near the south pole (Acta Astronautica) combine Monte Carlo and Dijkstra on 5 m LOLA — [ScienceDirect S0094576523005179](https://www.sciencedirect.com/science/article/pii/S0094576523005179) (search summary only)

**SPOC**
- SPOC is a JPL convolutional-network terrain classifier (Mars) used with slip prediction; it is an image-based perception tool, not a polar traverse planner — [JPL poster](https://www.jpl.nasa.gov/site/research/media/posters/2019/R18014p.pdf) (search summary only)

### Inferences
- The described tool (time-dependent single-label A*, no true waiting) lags DIC3D-A* on state space and VIPER on safe havens, DTE windows and stress-testing.
- A single label per cell is not complete or optimal once both arrival time and battery state matter: an earlier, emptier arrival can block a later, fuller one. Fix with (cell, time) states, Pareto labels on (time, charge), or safe-interval planning.
- SPOC adds little here: there is no rover imagery to classify.
- DIC3D-A*'s "no path" at some start times suggests a departure-time sweep (feasibility window per start epoch) is a cheap, informative output.

### Gaps
- No MoonPlanner publication was found or verified.
- Rothrock et al. (2016) SPOC paper was not retrieved; do not cite it from these notes.
- No public SHERPA code was identified; numerical robustness metrics for VIPER plans were not found in the text read.

## Rover parameters from published missions

### Takeaway
VIPER is the best-documented parameter set (about 450 kg, 15 deg, 10 cm/s while driving but about 1 cm/s average, 50 h hibernation, about 9-10 h working in shadow). Pragyan, Yutu-2 and LUPEX figures are sparse, and no verified battery capacity (Wh) was found for any of them.

### Cited Findings
- VIPER: dark survival 50 h in minimal power; about 9 h working in shadow with drill; direct-to-Earth line of sight, teleoperated; 100+ day mission; 20 km distance goal; 1 cm/s average, 10 cm/s when moving (waiting 90% of the time); 15 deg slope limit; 10 cm obstacles — [NTRS 20220008301 (2022)](https://ntrs.nasa.gov/api/citations/20220008301/downloads/2022-06-02-spaceops-viper-planning.pdf)
- VIPER 2024: 15 deg slopes and 20 cm step obstacles (design limit); 10 cm/s while prospecting (instrument limit); moving shadows 0.1-1.8 cm/s. This differs from the 2022 deck's 10 cm obstacle figure — [NTRS 20240007332](https://ntrs.nasa.gov/api/citations/20240007332/downloads/viper-2024-06-07.pdf)
- VIPER: about 10 h operation in shadow on a Li-ion battery; 15 deg planning slope; 50 h maximum hibernation shadow; 5-6 month mission on the Mons Mouton plateau — [SpaceOps 2025](https://publications.spaceops.org/2025/download.php?doc=559__4nupk3n2.pdf)
- VIPER mass: 490 +/- 10 kg total including interface hardware; surface segment 455 +/- 9 kg (draft document) — [NASA VIPER Technical Information](https://assets.science.nasa.gov/content/dam/science/psd/lunar-science/documents/VIPER_Technical_Information_AFPP.pdf)
- VIPER solar power: about 450 W peak — [science.nasa.gov VIPER](https://science.nasa.gov/mission/viper/in-depth) (search summary only)
- VIPER status: in September 2025 NASA selected Blue Origin to deliver it — [NTRS 20260002876](https://ntrs.nasa.gov/api/citations/20260002876/downloads/viper-2026-04-29_v2.pdf) (search summary only)
- Pragyan: 26 kg, 50 W, one lunar day design life — [ISRO CH3 brochure](https://www.isro.gov.in/NSPD2024/assets/pdf/CH3%20Landing%20Brochure-Pagewise.pdf) (search summary only; direct download did not yield a readable PDF)
- Pragyan about 1 cm/s and a 500 m range from the lander (press, not ISRO) — [Autocar India](https://autocarindia.com/auto-features/chandrayaan-3-five-key-facts-about-the-pragyan%20moon%20rover-429142) (search summary only)
- Yutu-2: 140 kg, six wheels, about 1.6 km total — [Wikipedia](https://en.wikipedia.org/wiki/Yutu-2) (secondary; search summary). About 200 m/h is cited as its reference speed in a 2026 paper — [MDPI](https://www.mdpi.com/2072-4292/18/17/2950)
- Yutu-2 locomotion (Ding et al., Science Robotics 7(62), 2022, DOI 10.1126/scirobotics.abj6660) reports mostly mild slip and skid on gentle terrain — [Leonard David summary](https://www.leonarddavid.com/chinas-far-side-moon-rover-slip-skid-and-sticky-soil/) (secondary; paper not opened)
- LUPEX: rover 350 kg including instruments, 2.0 x 1.8 x 3.3 m, flat unfolding solar array, lithium batteries (page says "Li-OH"), four-wheel independent steering with 4 crawlers, 1.5 m auger — [JAXA](https://humans-in-space.jaxa.jp/en/biz-lab/tech/lupex/)
- Newer press reports give 420 kg for LUPEX — [New Atlas](https://newatlas.com/space-systems/jaxa-lupex-moon-rover-water-ice-rocket-fuel); conflicts with the JAXA page above (search summary)

### Inferences
- Ship named presets (VIPER-like, LUPEX-like, micro-rover) with every unverified value flagged as an assumption in the UI or config.
- Planning with instantaneous speed (10 cm/s) instead of average speed made good (about 1 cm/s) would be optimistic by roughly an order of magnitude; model drive time, instrument stops, comm waits and recharge separately.

### Gaps
- Battery capacity in Wh, drive power and hibernation power: not verified for any rover.
- Official slope limits for Pragyan, Yutu-2 and LUPEX: not found.
- Yutu-2 slip-versus-slope data: not retrieved.

## Which public data products would add the most?

### Takeaway
The highest-value additions are Site01's own uncertainty and slope-uncertainty layers and 100 error clones, a finer far-field horizon DEM (20 m or 80 m instead of 240 m), and the 60 m LOLA average Sun/Earth visibility and PSR maps as independent validation of the tool's ray-marched results. All are small enough for a laptop except the 5 m mosaics.

### Cited Findings

Sizes marked "HEAD" are Content-Length values returned by the server on 11 Dec 2026.

**Site01 (Connecting Ridge), 5 m GeoTIFFs** — [file index](https://pgda.gsfc.nasa.gov/data/LOLA_5mpp/), [product 78](https://pgda.gsfc.nasa.gov/products/78)
- https://pgda.gsfc.nasa.gov/data/LOLA_5mpp/Site01/Site01_final_adj_5mpp_surf.tif — 40,980,810 B (HEAD)
- https://pgda.gsfc.nasa.gov/data/LOLA_5mpp/Site01/Site01_final_adj_5mpp_toterr.tif (height RMS error, m) — 40,980,810 B
- https://pgda.gsfc.nasa.gov/data/LOLA_5mpp/Site01/Site01_final_adj_5mpp_slp.tif — 40,980,776 B
- https://pgda.gsfc.nasa.gov/data/LOLA_5mpp/Site01/Site01_final_adj_5mpp_slperr.tif (slope RMS error, deg) — 40,980,810 B
- https://pgda.gsfc.nasa.gov/data/LOLA_5mpp/Site01/Site01_final_adj_5mpp_ldec.tif (return counts) — 40,980,744 B
- Clones: https://pgda.gsfc.nasa.gov/data/LOLA_5mpp/Site01/Clones/Site01_final_adj_5mpp_0001_err.tif through _0100_err.tif — 40,987,165 B for the first (about 4.1 GB for all 100)
- Other sites: Site04 Shackleton rim (surf 40,980,806 B), Site07 peak near Shackleton, Site11 de Gerlache rim, Site20 Leibnitz beta plateau, Site23 Malapert massif (surf 70,586,804 B); same naming pattern — [file index](https://pgda.gsfc.nasa.gov/data/LOLA_5mpp/)
- Error magnitudes: median height RMS error about 0.30-0.50 m, median slope RMS error about 1.5-2.5 deg; the clones use the fractal nature of lunar topography to mimic error statistics without a full covariance matrix — [product 78](https://pgda.gsfc.nasa.gov/products/78)
- Reference paper: Barker et al., "Improved LOLA elevation maps for south pole landing sites: Error estimates and their impact on illumination conditions", Planetary and Space Science (2021); effects of DEM uncertainty on illumination are significantly reduced at 5 m above the surface — [NTRS 20205009660](https://ntrs.nasa.gov/api/citations/20205009660/downloads/Mike%20Barker_%20Paper_%20Improved%20Lola.pdf) (search summary)

**LOLA polar illumination (Mazarico et al. 2011, Icarus 211:1066-1081, doi:10.1016/j.icarus.2010.10.030)** — [PGDA product 69](https://pgda.gsfc.nasa.gov/products/69)
- Average Sun visibility, 85-90S, 60 m: https://pgda.gsfc.nasa.gov/data/MoonIllumination/AVGVISIB_85S_060M_201608.TIF — 33,994,464 B
- Average Earth visibility, 85-90S, 60 m: https://pgda.gsfc.nasa.gov/data/MoonIllumination/AVGVISIB_85S_060M_201608_EARTH.TIF — 24,862,958 B
- Permanent shadow, 85-90S, 60 m: https://pgda.gsfc.nasa.gov/data/MoonIllumination/LPSR_85S_060M_201608.TIF — 656,183 B
- Sky visibility, 65-90S, 240 m: https://pgda.gsfc.nasa.gov/data/MoonIllumination/SKYV_65S_240M.TIF — 62,718,743 B

**Far-field and wide-area DEMs**
- LDEM 80-90S 20 m: https://pds-geosciences.wustl.edu/lro/lro-l-lola-3-rdr-v1/lrolol_1xxx/data/lola_gdr/polar/img/ldem_80s_20m.img — 1,848,320,000 B (HEAD)
- LDEM 80-90S 80 m: https://pds-geosciences.wustl.edu/lro/lro-l-lola-3-rdr-v1/lrolol_1xxx/data/lola_gdr/polar/img/ldem_80s_80m.img — 115,520,000 B (HEAD)
- 87-90S 5 m mosaic: https://pgda.gsfc.nasa.gov/data/LOLA_5mpp/87S/ldem_87s_5mpp.tif — 3,465,285,714 B (HEAD); the page also lists slope (4.9 GB), hillshade (820 MB), counts (140 MB) — [product 81](https://pgda.gsfc.nasa.gov/products/81)
- Shape-from-shading 5 m DEMs for selected south pole regions — [PGDA product 104](https://pgda.gsfc.nasa.gov/products/104) (not opened)

**Diviner temperature**
- UCLA directory of south-polar Diviner maps (tif/grd/png), including seasonal min/max — [index](https://luna1.diviner.ucla.edu/~jpierre/diviner/level4_polar/additional_maps/) (search summary only; fetching failed with a certificate error, so file names and sizes are unverified)
- Diviner data portal — [diviner.ucla.edu/data](https://www.diviner.ucla.edu/data)

**Artemis III regions**
- NASA's October 2024 update names nine regions (including Peak near Cabeus B, Haworth, Malapert Massif, Mons Mouton Plateau, Mons Mouton, Nobile Rim 1 and 2, de Gerlache Rim 2, Slater Plain) — [NASA](https://www.nasa.gov/?p=748006) (search summary)
- USGS shapefile grids for those regions (DOI 10.5066/P1MEQ6UK) — [USGS](https://www.usgs.gov/data/down-selected-artemis-iii-candidate-landing-site-navigational-grids) (search summary)

**Why resolution matters**
- Zhong, Shi, Yang and Yan (Astronomical Journal 171:369, 2026), near Shackleton: relative to a 1 m DEM, mean illumination ratio is +27.5% at 5 m and +65.1% at 20 m; RMS deviation 0.062 and 0.137; fraction of pixels above 0.7 goes 0.07% (1 m), 0.26% (5 m), 0.95% (20 m). Their 1 m model agreed with two LROC images at 86.6% and 89.9% of pixels (IoU 0.63, 0.53) — [IOP 10.3847/1538-3881/ae6918](https://iopscience.iop.org/article/10.3847/1538-3881/ae6918)

### Inferences
- Coarse grids overstate sunlight, so illumination computed at 50 m with 240 m horizons is likely optimistic; the size and sign of the error for this specific tool must be measured, not assumed.
- Site01 files at 41 MB correspond to about 3200 x 3200 float32 pixels (about 16 km square), i.e. about 320 x 320 cells at 50 m. Check against the GeoTIFF header.
- The average-visibility maps are long-term means, not time series: use them to validate time-averaged output, not instantaneous shadow.
- LROC low-Sun images are the natural independent check for specific epochs.

### Gaps
- Specific LROC NAC image IDs, URLs and sizes for validation were not researched.
- The clone files are named "_err"; whether they are perturbations to add to the surface or full surfaces must be checked from the README or the values (a guessed README.txt URL returned 404).

## Which upgrades are feasible in a few hours in Python, and which open question could the tool answer?

### Takeaway
Best value: (1) true time-aware search with waiting and battery state, (2) safe-haven and DTE-window layers, (3) Monte Carlo over the PGDA clones. Together they could answer how robust time-dependent traverse plans are to DEM error and resolution, which I did not find answered in the sources searched.

### Cited Findings
- Safe Interval Path Planning (Phillips and Likhachev, ICRA 2011) searches (configuration, safe time interval) states instead of every time step, with the same optimality and completeness guarantees as time-augmented planning and much lower runtime — [CMU RI](https://www.ri.cmu.edu/publications/sipp-safe-interval-path-planning-for-dynamic-environments) (search summary)
- (x, y, t) A* with a wait action runs in about 2 s on a 260 x 260 grid over hourly layers in a published example — [MDPI](https://www.mdpi.com/2072-4292/18/2/310)
- A ready definition of safe haven exists: continuous shadow no longer than 50 h while Earth is down — [NTRS 20220008301](https://ntrs.nasa.gov/api/citations/20220008301/downloads/2022-06-02-spaceops-viper-planning.pdf)
- A template for stress-testing: vary speed, activity duration and power draw, add comm dropouts, report robustness and science metrics — [SpaceOps 2025](https://publications.spaceops.org/2025/download.php?doc=559__4nupk3n2.pdf)
- Fault model template: random faults at a known rate with fixed resolution time, with a failure-probability bound — [arXiv 2401.08558](https://arxiv.org/abs/2401.08558)
- Published DEM-noise Monte Carlo found small effects on static energy and connectivity, and left time-dependent illumination as future work — [Frontiers 2026](https://www.frontiersin.org/journals/astronomy-and-space-sciences/articles/10.3389/fspas.2026.1764826/full)
- An unreviewed hackathon repository already combines PGDA clones with Monte Carlo and CVaR route risk, so the technique alone is not novel — [LunaPath/ASTROHackathon](https://github.com/ahmetkrkyn0/ASTROHackathon) (search summary)

### Inferences
Suggested order (effort figures are my estimates, not sourced):

1. Time-aware search with waiting and battery (2-4 h). SIPP intervals from per-cell lit and DTE time series, or (cell, time) A* in numba. Keep Pareto labels on (arrival time, charge). At 50 m and 1 cm/s average one cell takes about 1.4 h, so 1-2 h time steps are consistent; 102k cells x 360 two-hour steps (30 days) is about 37 million states, which favours SIPP.
2. Safe havens and DTE windows (1-2 h). From existing horizons and DE421: longest dark-while-Earth-down interval per cell; require every plan to reach a haven before Earthset; report time margin to nearest haven along the route.
3. Validation against LOLA 60 m Sun/Earth/PSR maps (1-2 h). Report bias, RMSE and PSR IoU. This is probably the largest gain in credibility per hour. Include a panel/antenna height parameter (0 m versus about 2 m).
4. Monte Carlo over clones (2-4 h plus compute). Replan and also replay the nominal plan on 20-100 clones. Report probability of feasibility, slope-limit violations, minimum charge percentiles, safe-haven persistence per cell, departure-window width. Perturb the near field with clones; keep the far horizon fixed and state that this understates far-field uncertainty.
5. Slip and energy sensitivity (1-2 h). No verified lunar slip-versus-slope curve was retrieved, so implement slip as a configurable monotonic function (effective speed = v(1 - s), energy per metre scaled by 1/(1 - s)) plus gravity and rolling resistance, and sweep it. Label it an assumption.
6. Multi-waypoint science traverse (2-3 h). Orienteering with time windows over waypoints scored by PSR proximity or temperature; brute force or beam search is adequate for about 10 waypoints.
7. Departure-time sweep (under 1 h once step 1 exists): feasibility, duration and margin versus start epoch.

Metrics worth reporting, matching the literature: path length, traverse duration and speed made good, wait time, maximum slope, energy, minimum state of charge, longest shadow interval, DTE outage, safe-haven margin, success probability, runtime.

Candidate research question: "How do DEM uncertainty, horizon-DEM resolution and planning grid size change the feasibility, safe-haven set and departure window of time-dependent traverses at Connecting Ridge?" Experiment: planning grid 5/20/50 m x horizon DEM 20/80/240 m x clones x start epochs, with outputs as flip rates (plans feasible on nominal but infeasible on a clone or finer model) and the safety margin (for example a shadow-time buffer or slope derating) needed to reach 95% replay success. The last item gives a usable design rule.

Limits to state in any write-up: LOLA-only terrain has interpolation artefacts and cannot resolve boulders; no thermal model of the rover; slip and power values are assumed; results are simulation-only and should be framed as sensitivity analysis, not mission-grade prediction.

Thermal, if wanted: use Diviner seasonal maps as a static survival or science-value layer rather than building a heat-conduction model; the latter (1D conduction driven by illumination, as in Zhong et al. 2026) takes longer than a few hours to validate.

### Gaps
- Novelty of the candidate question is not established: I did not do a systematic review. "Not found in these searches" is the honest claim.
- No benchmark for the compute cost of horizon recomputation across 100 clones; test with 5 first.
- Full texts of Barker et al. 2021 and Lamarre et al. 2024 were not read for numerical results.
