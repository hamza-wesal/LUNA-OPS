# Fix the truth first, then couple LUNA-OPS

LUNA-OPS gains most from correcting what it already says, then from connecting its parts, and only then from adding physics or polish. Two headline items fail today: **the "frozen" relay orbits are referenced to the wrong plane and do not stay frozen under Earth gravity**, and **the mission reports landing and completion although its delta-v budget is 183 m/s short at lunar orbit insertion, with about 2.1 km/s unfunded by touchdown**. A set of smaller defects makes screens contradict each other, and playing animations saturate the browser's main thread. After those fixes, the largest research gain is a direct-to-Earth link tested against an upper bound, because the current relay experiment had almost nothing to optimise. The largest usability gain is one mission clock and one shared scenario that every page obeys. The order is a short serial correction step, five parallel repair packages, two research packages, and a final documentation pass. All 80 existing tests pass today, so none of the problems below is caught by the current suite.

## Two headline claims fail before any upgrade begins

### The relay orbits are not frozen

The configuration pairs e = 0.626 with i = 52.85 degrees, which satisfies e² + (5/3)cos²i = 1, and measures that inclination from the lunar equator ([Source](../configs/mission.json), [Source](../src/common/lunar_frame.py)). Frozen-constellation work applies the condition to inclination measured from **the Earth's orbit plane** ([Iiyama and Gao](https://arxiv.org/pdf/2510.16030)), which is tilted 6.5 to 6.8 degrees to the lunar equator.

I checked this independently on 11 December 2026 with the project's DE421 kernels: Moon point mass, J2, C22 and Earth third-body gravity, for one year from the surface epoch. In the second case the same element values are measured from the Earth orbit plane, with RAAN counted from its node on the lunar equator.

| Satellite | Plane used | Eccentricity over 365 days | Periselene altitude (km) |
|---|---|---|---|
| LR-1 | lunar equator (as shipped) | 0.62 to 0.73 | **-95** to 532 |
| LR-1 | Earth orbit plane | 0.59 to 0.65 | 391 to 706 |
| LR-2 | lunar equator (as shipped) | 0.62 to 0.73 | **-94** to 540 |
| LR-2 | Earth orbit plane | 0.59 to 0.64 | 398 to 707 |
| LR-3 | lunar equator (as shipped) | 0.49 to 0.63 | 497 to 1,333 |
| LR-3 | Earth orbit plane | 0.60 to 0.63 | 481 to 667 |

**Two of the three shipped satellites reach the surface within a year.** The corrected reference keeps all three bounded. An earlier prototype with a simplified Keplerian Earth drifted in a different direction (eccentricity falling to 0.40) but reached the same verdict and the same remedy, so the direction of drift depends on node geometry while the failure does not ([relay research note](../research_notes/LUNA%20OPS%20improvement%20research/relay_systems.md)).

The short-term headline survives. **Three-relay site availability stays at 100% over both 3 and 30 days** with either reference plane and a 10 degree mask. Position error is not small, though: the shipped Kepler model departs from the perturbed one by 130 to 220 km within 3 days and 1,100 to 1,700 km within 30. My check omits the Sun, radiation pressure and higher lunar harmonics, and has not been compared with GMAT. The checking scripts are temporary, in `/tmp/claude-1000/s/165364505930/scratchpad/verify/`.

The project's own safeguard could not catch this. Its 90-day tide study **places the Earth in the lunar equatorial plane**, which builds the wrong assumption into the test ([Source](../experiments/run_mission.py)). It also labels the 90 degree case "(config)" although the configuration is 52.85 degrees, and that label is published in the results table ([Source](../outputs/mission/SUMMARY.md)). The frozen claim appears in the configuration name, the Lunar Lab text, the limitations file, the technical report, executive summary, handover, demo script, poster and presentation builder ([Source](../frontend/src/pages/LunarLab.tsx), [Source](../docs/limitations.md)).

### The mission does not close on delta-v

The timeline checks only the trans-lunar injection margin, then declares lunar orbit insertion, relay deployment, landing and completion ([Source](../src/mission/timeline.py)).

| Step | Delta-v (m/s) | Balance on the modelled vehicle (m/s) |
|---|---|---|
| Upper-stage ideal delta-v left after parking orbit | | +3,856 |
| Trans-lunar injection | 3,150 | +706 |
| Lunar orbit insertion to 100 km circular | 889 | **-183** |
| Descent orbit insertion (prototype estimate) | about 16 | about -200 |
| Powered descent (prototype estimate) | about 1,930 | **about -2,130** |
| Relay deployment | not modelled | unknown |

The first three rows are the project's own outputs ([Source](../outputs/mission/SUMMARY.md)). The last two estimates come from a research prototype of a Chandrayaan-3-like braking profile, not flight data ([trajectory note](../research_notes/LUNA%20OPS%20improvement%20research/trajectory_descent.md)); Apollo 11's premission descent total of 6,775 ft/s (2,065 m/s) is a consistent yardstick ([NASA TN D-6846](https://ntrs.nasa.gov/api/citations/19720018205/downloads/19720018205.pdf)).

The gap is fixable without a new launcher. **Declare the 4 t payload a lander with its own engine.** At an assumed specific impulse of 310 s, flying all of insertion and descent takes about 2.4 t of propellant and leaves about 1.6 t for structure and rover. The documentation says insertion and landing are unbudgeted, but the interface presents success. The reported "closure error 0.0" is a separate matter: it confirms that the ascent integrator's loss bookkeeping is self-consistent, not that the mission has enough propellant.

## The screens contradict themselves in fourteen places

These defects come from the code and a headless-browser audit ([product audit](../research_notes/LUNA%20OPS%20improvement%20research/product_audit.md)). I confirmed the main code paths by reading them; the visual symptoms and timings are the audit's.

| # | Defect | Where | Package |
|---|---|---|---|
| 1 | Earth time slider moves the dots, but inspector, track and passes stay at the present | `EarthIntel.tsx` | P5 |
| 2 | Relays and live links appear in "Lunar arrival", before deployment | `MissionControl.tsx` | P3 |
| 3 | Rover animation loops freely, so "Mission completion" can show it back near the start | `MissionControl.tsx` | P3 |
| 4 | Surface and rover events use two handover rules and name different active relays | `lunar_orbit/service.py`, `rover/mission.py` | P2, P4 |
| 5 | A vehicle that fails to reach orbit still shows a successful lunar transfer | `RocketLab.tsx` | P3 |
| 6 | Changing parking altitude updates the transfer but not the ascent, mixing runs in one margin | `RocketLab.tsx` | P3 |
| 7 | Terrain is striped: a 320 grid is reduced to 256 by dropping rows and columns | `terrain/service.py` | P4 |
| 8 | Start and goal snap to reachable ground while the pins stay where clicked | `RoverLab.tsx` | P4 |
| 9 | At a 3 degree slope limit, an 8 km request becomes a 250 m route reported as found | `rover/mission.py` | P4 |
| 10 | Battery goes negative and is still plotted | `rover/mission.py` | P4 |
| 11 | Hazard overlay stays at 15 degrees whatever limit the user sets | `terrain/service.py` | P4 |
| 12 | The "3 sat" preset is not the mission's three-satellite set | `LunarLab.tsx` | P2 |
| 13 | The tide-study table labels the wrong orbit as the configured one | `run_mission.py` | Step 0 |
| 14 | A raw Python dictionary is printed among the rover assumptions | `rover/service.py` | P4 |

Performance belongs on the same list. **Playing the Lunar or Rover Lab held the main thread at 100%, against 6% paused**, because 50 to 90 ms timers rebuild 3D objects and redraw static Plotly charts. The test used software WebGL, so real hardware will do better, but the cause is in the code ([Source](../frontend/src/components/ui.tsx)). First mission load took 15.9 s cold, and a slow-rover plan took 26.7 s while holding the one lock that other heavy endpoints share ([Source](../src/api/main.py)).

## Research value comes from coupling, with a bound on the answer

### The null result was built into the experiment

Relay-aware routing gained at most 0.64 points of linked time ([Source](../outputs/rover/SUMMARY.md)). The site is only 16 km across, so relay elevation is nearly the same everywhere. The audit computed an upper bound, letting an imaginary rover occupy the best sampled cell at every instant ([product audit](../research_notes/LUNA%20OPS%20improvement%20research/product_audit.md)):

| Link case | Mean availability | Best possible by choosing location |
|---|---|---|
| 1 relay, 10 degree mask | 71.5% | 71.9% |
| 2 relays, 10 degree mask | 97.5% | 97.6% |
| Direct to Earth, one month | 23.1% | 51.2% |
| Direct to Earth, first 72 h of the scenario | 41.7% | 100% |

These are geometric ceilings that ignore driving time, slopes and power, so no planner will reach all of them. They still show **where location matters: the Earth link**. At the pole the Earth hovers near the horizon and libration moves it by up to 6.87 degrees in latitude, so terrain decides visibility ([JPL IPN 42-176C](https://ipnpr.jpl.nasa.gov/progress_report/42-176/176C.pdf)). The project already holds the DE421 kernels and terrain horizons this needs.

The new experiment should fix its design before running. Measure each case's controllability (the bound minus the average) first, then ask whether planner gain scales with it. Cross relay, Earth and either-link cases with departures spread over a full lunar month, random relay phasing and several south-polar sites. State a minimum meaningful effect in advance and report every cell. Waiting must earn solar charge as well as pay hotel load; the current timing arm charges the load without the credit ([Source](../experiments/run_rover.py)).

The planner has to change with it. It keeps one label per cell and cannot wait, so an early arrival with an empty battery can block a later, fuller one. Published lunar work already searches position and time with a wait move ([DIC3D-A*](https://www.mdpi.com/2072-4292/18/2/310)). VIPER planning adds safe havens, where darkness without Earth contact lasts at most 50 hours, and quotes an average of 1 cm/s against 10 cm/s while moving ([NASA Ames](https://ntrs.nasa.gov/api/citations/20220008301/downloads/2022-06-02-spaceops-viper-planning.pdf)). The simulator drives continuously at an assumed 0.15 m/s, which makes its traverse times optimistic next to that practice.

A second question suits the same machinery: **how do terrain error and resolution change which time-dependent routes remain feasible?** NASA publishes error layers and 100 clones for this exact site ([PGDA product 78](https://pgda.gsfc.nasa.gov/products/78)), and one 2026 study found coarse grids overstate sunlight near Shackleton ([Zhong et al.](https://iopscience.iop.org/article/10.3847/1538-3881/ae6918)). The research searches did not find this question answered, which is weaker than proving it novel.

### Relays need a scorecard, and the trajectory needs three dimensions

Coverage is saturated at 100% for most constellations, so it cannot rank designs. NASA's lunar relay requirements give sharper tests. For its third increment, south of 75 degrees south, they ask for two S-band links 90% of an Earth day and four navigation links with GDOP below 6 for 40% of it, several values still marked provisional ([LCRNS requirements](https://www.nasa.gov/wp-content/uploads/2025/08/lunar-relay-services-requirements-document-srd.pdf)). Three satellites cannot supply a four-satellite fix, which is itself a useful result. Adding 5 to 12 satellite presets, dilution of precision and a link budget from the same document turns the Lunar Lab into a design tool. The present radio budget never limits the default orbit, so "link" currently means geometry alone.

The planar, circular-Moon transfer is the next fidelity gap. A research prototype built a three-dimensional DE421 targeter that reached a 100 km polar perilune in about 9 s; dropping Earth J2 moved that perilune to 747 km and dropping the Sun to 227 km ([trajectory note](../research_notes/LUNA%20OPS%20improvement%20research/trajectory_descent.md)). The one-hour descent placeholder can become a convex fuel-optimal braking solve followed by Apollo-style polynomial guidance ([Klumpp](https://www.ibiblio.org/apollo/Documents/Apollo%20Lunar%20Descent%20Guidance.pdf)). Artemis II gives a public check: closest approach 6,545 km and maximum Earth distance 406,771 km ([NASA](https://www.nasa.gov/blogs/missions/2026/04/06/artemis-ii-flight-day-6-crew-wraps-historic-lunar-flyby/)). This work ranks below the Earth link because it improves realism without changing the research answer, although a reviewer will notice that the planar transfer never connects to a polar landing.

## One clock does more for quality than any shader

Each page keeps its own idea of time, Mission Control plays ten still slides, and designs made in one lab never reach another. **A single time context and a single scenario store are what make six dashboards one mission.** NASA's Open MCT offers the pattern: one time control drives many views, its state lives in the URL, and any view away from live data is visibly flagged ([Open MCT guide](https://nasa.github.io/openmct/docs/static/files/Open_MCT_Users_Guide.pdf)). Building it also forces the render-loop repair, since animation must move existing objects instead of rebuilding them.

Visual work should then follow what a first viewer sees. Fix the terrain stripes and light it from the real Sun, with a scale bar, north arrow and stated 1.6x vertical exaggeration. Frame the Moon on its south pole, which now occupies a few pixels. Give the Earth a day and night terminator, hover names and camera follow; the installed Three.js already carries what is needed. Replace Analytics' markdown dump and small white figures with captioned interactive charts.

Usability needs a short "what to notice" line on every page, a glossary, and assumption lists folded into drawers. At 1366×768 the timeline overflows and the Earth tabs fall below the fold. The REAL and SIMULATED tags reuse healthy-green and warning-amber, so provenance reads as status. Clickable rows need keyboard access, and graphics needed to read data need 3:1 contrast ([WCAG 1.4.11](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html)). Bloom, relief displacement and a guided tour come last.

One item has a date. NASA's Moon and star-map pages announced a URL redirect on **16 December 2026** ([SVS 4720](https://svs.gsfc.nasa.gov/4720/), [SVS 4851](https://svs.gsfc.nasa.gov/4851/)). Download and hash any wanted textures now, and record credits under [NASA's media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/).

## Eight packages follow one serial correction step

### Order and ownership

Step 0 runs alone. It removes false statements and creates the seams that let later packages work without sharing files. After it, **every file has exactly one owner**; other packages may import or read it but not edit it. A single implementer should go Step 0, P1, P3, P4, P2, P6, P5, P7, P8. A team can run P1 to P5 together, then P6 and P7, then P8. Sizes are judgement: S is under half a day, M one to three days, L longer.

| Order | Package | Exclusive files (paths from the project root) | Size |
|---|---|---|---|
| 0 | Corrections and seams (serial) | any file, while nothing else runs | M |
| Wave 1 | P1 Shell, clock, scenario | `frontend/src/{App,main}.tsx`, `api.ts`, `styles.css`, `components/{ui.tsx,scene.ts,time.tsx,scenario.ts}`, frontend build files, `src/api/main.py`, `src/common/{constants,paths}.py`, `scripts/{setup,run,stop,test,run_experiments}.sh`, `scripts/fetch_data.py`, `docs/interfaces.md`, `tests/api/`, `env.sh`, `pytest.ini`, requirements files, `.gitignore` | L |
| Wave 1 | P2 Relay dynamics and scorecard | `src/lunar_orbit/`, `src/common/lunar_frame.py`, `src/api/routes_lunar.py`, `configs/mission.json`, `pages/LunarLab.tsx`, `components/MoonGlobe.tsx`, Moon texture, `experiments/run_relay.py`, `outputs/relay/`, `tests/mission/test_lunar_orbit.py`, `tests/relay/` | L |
| Wave 1 | P3 Mission truth and delta-v | `src/mission/`, `src/rocket/`, `src/api/routes_mission.py`, `configs/lander.json`, `pages/{MissionControl,RocketLab}.tsx`, `experiments/run_mission.py`, `outputs/mission/`, `tests/mission/{test_rocket,test_transfer,test_budget}.py` | M |
| Wave 1 | P4 Rover and terrain correctness | `src/terrain/`, `src/rover/`, `src/api/routes_rover.py`, `pages/RoverLab.tsx`, `components/TerrainView.tsx`, `experiments/run_rover.py`, `outputs/rover/`, `tests/rover/` | M |
| Wave 1 | P5 Earth view | `src/{orbit,space_traffic,data_sources}/`, `src/api/routes_orbit.py`, `pages/EarthIntel.tsx`, `components/EarthGlobe.tsx`, Earth and star textures, `experiments/run_orbit.py`, `outputs/orbit/`, `tests/orbit/` | M |
| Wave 2 | P6 Earth link and planner research | new `src/research/`, `experiments/run_dte.py`, `outputs/dte/`, `tests/research/` | L |
| Wave 2 | P7 3D transfer and descent | new `src/trajectory/`, `experiments/run_trajectory.py`, `outputs/trajectory/`, `tests/trajectory/` | L |
| Wave 3 | P8 Analytics, onboarding text, claims | `pages/Analytics.tsx`, `docs/` except `interfaces.md`, `reports/`, `README.md`, `FINAL_HANDOVER.md`, `scripts/{build_presentation,build_poster,render_report,screenshots}.py` | M |

Page and component paths in the table sit under `frontend/src/`. Each package adds its own file under a new `configs/manifest.d/` for downloads.

### Step 0 and the five repair packages

**Step 0** withdraws the "frozen" wording everywhere it appears, corrects the tide-study label, and shows a red delta-v shortfall in the timeline until P3 closes it. It splits the API into one router file per domain, replaces the single download manifest with the manifest folder, and lets the experiments endpoint discover output folders. It also writes down the interfaces for the clock, scenario store and shared relay-selection function. **Accept when** the 80 existing tests and the UI build pass, a text search finds no unqualified frozen claim, and the default mission shows the 183 m/s insertion shortfall.

**P1** builds the shared clock (play, pause, rate, scrub, URL state), the scenario store, plot memoisation with a movable time cursor, and the accessibility fixes. Each page owner adopts the clock in their own file. **Accept when** repeating the audit's headless test gives under 30% main-thread use during Lunar and Rover playback (my target), static charts do not redraw on ticks, reload restores time and selection from the URL, and every clickable row works from the keyboard.

**P2** adds a numerical propagator with Earth, J2 and C22, redefines elements in the Earth orbit plane, adopts one handover rule, and fixes the preset. It then adds dilution of precision, the requirement scorecard, link budget and larger presets. **Accept when** with perturbations off it matches Kepler within 0.1 km over 3 days; the new default keeps eccentricity between 0.57 and 0.67 and periselene above 300 km for a year; and the six-satellite and five-satellite ELFO cases of [Koblick and Casey](https://arxiv.org/pdf/2607.10482) give worst-point GDOP<6 fractions within 5 points of 55.9% and 46.9%. That preprint's element frame is unclear, so a miss calls for investigation before any tuning.

**P3** adds a delta-v ledger covering injection, insertion, descent and relay deployment, with a declared lander stage. It stops the chain at the first failure and ties relays and rover position to mission time. **Accept when** every ledger row is non-negative for the default lander or the mission is marked failed; reducing lander propellant stops the timeline at the correct burn; a failed ascent shows no transfer; ascent and transfer always share one parking altitude; no relay is drawn before deployment; and the completion view places the rover at its final simulated point.

**P4** removes the stripes, makes pins draggable and shows snapped positions, rejects large snaps, stops a depleted rover, names invalid fields, and adds departure time, real-Sun shadows and labelled colour bars. **Accept when** the served 320 grid equals the source array; a snap beyond 250 m (a proposed limit) returns a visible error instead of a route; battery never plots below zero; hazards change with the slope limit; and surface and rover logs name the same active relay at the same time and cell.

**P5** passes the selected time to every Earth query, then adds the terminator, hover names, follow camera and a plain-language inspector. **Accept when** at +720 minutes the inspector, track and pass table report that epoch, the terminator's subsolar point agrees with Skyfield within 0.5 degrees, and the page works with the network disabled.

### Research packages and the final pass

**P6** computes Earth visibility against the terrain horizon, the controllability bound, a position-time planner with waiting and battery state, safe havens, and the pre-registered experiment. Terrain-clone sensitivity follows. **Accept when** the planner equals A* on static costs, solves a synthetic case where waiting is the only feasible choice, and never reports a gain above the bound. Long-run Earth visibility must be compared with the [LOLA 60 m average map](https://pgda.gsfc.nasa.gov/products/69), with bias and error reported; every experiment cell must appear in the output. P4 owns any later display of these layers.

**P7** builds the DE421 targeter, braking solve, terminal guidance and hazard-aware landing probability. **Accept when** perilune residuals are under 1 km and 0.01 degrees; an Artemis II free-return case matches return time within 3 hours and maximum distance within 1% (stating the radius convention, which the NASA source does not); and the [Blackmore Mars landing case](https://ece.uwaterloo.ca/~ece602/Projects/2016/Papers/paper9.pdf) solves with flight time 78 ± 3 s. P3 then switches the mission to these outputs. The 5 m terrain cannot resolve rocks, so any rock layer must be labelled synthetic.

**P8** rebuilds Analytics around one headline figure, writes the newcomer text, and regenerates report, poster and slides from corrected outputs. **Accept when** every quoted number traces to a file in `outputs/`, no developer column names or file-name captions remain, and a person new to the project can say what each page shows within a minute.

## Conclusion

The project's honesty labels protect individual panels but not the chain between them. The frozen orbit passed because its check shared the design's assumption, and the mission "succeeded" because no single module owned the whole propellant budget. The 80 passing tests are not evidence against either. The most durable improvement is therefore a habit built into the acceptance tests: check each claim with something that does not share its assumptions, whether a different force model, an external dataset or an upper bound.

That habit also changes what the null result means. It showed that relay routing on this small site had little room to help, not that communication-aware planning is worthless. The Earth link offers a case with room to succeed or fail, and either outcome is worth reporting if the bound is published beside it. Still unknown are how the plan holds up against an external propagator such as GMAT, how the interface performs on a real GPU, and which interactions its intended users want most.
