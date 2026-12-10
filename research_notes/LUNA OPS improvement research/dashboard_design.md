# Visual and interaction design for the mission dashboard and its 3D views

Research date: December 2026. Code observations come from reading `frontend/src` only; nothing was run in a browser and no project files were changed. Effort tags: S = under half a day, M = 0.5 to 2 days, L = more than 2 days (all effort tags are estimates).

## What do NASA Eyes, KeepTrack, satellite.js, CesiumJS apps, Moon Trek, Open MCT, Cosmographia and Artemis trackers do well?

### Takeaway
The pattern worth copying is one shared, URL-encoded time context (live or fixed, with rate, scrub and presets) that every 3D view and plot obeys, plus named camera views, follow mode and a visible "you are not looking at live data" state.

### Cited Findings
Time and playback
- Open MCT's Time Conductor sets the time bounds for many view types at once, its settings persist across navigation, and they are encoded in the URL so a timeframe can be bookmarked and shared. It has two mode types: fixed timespan (discrete start and end) and real-time (a moving window with negative start offset and an end offset that can pad into the future for predictions) — [Open MCT User's Guide, pp. 22-24](https://nasa.github.io/openmct/docs/static/files/Open_MCT_Users_Guide.pdf)
- Its History menu offers deployment-defined timespan presets and the last 10 bounds; in fixed mode the tick line can be dragged to pan the window at constant duration — [Open MCT User's Guide, p. 23](https://nasa.github.io/openmct/docs/static/files/Open_MCT_Users_Guide.pdf)
- When a plot is zoomed or panned away from current data it shows an orange border and alert icon, with a one-click reset to the live view; scrolling tables can be paused and show the same orange border. Plots also have toggleable cursor guides and a zoom-history back button — [Open MCT User's Guide, plotting and tables sections](https://nasa.github.io/openmct/docs/static/files/Open_MCT_Users_Guide.pdf)
- Open MCT's API models this as `realtime` or `fixed` mode, one active clock, and `boundsChanged` events with a `tick` flag so views append live data on ticks and re-query otherwise — [Open MCT API.md](https://raw.githubusercontent.com/nasa/openmct/master/API.md)
- Eyes on the Solar System lets users view in real time or travel through time (data from 1950, projected to 2050) and change playback rate — [JPL announcement](https://www.jpl.nasa.gov/news/explore-the-solar-system-with-nasas-new-and-improved-3d-eyes/) (seen through a search summary of several results; page not opened)
- Eyes deep links carry `rate=` and `time=` parameters, and its share/embed options can minimise or remove time controls — [NASA Eyes museum links PDF](https://science.nasa.gov/wp-content/uploads/2024/08/nasa-eyes-for-museums-relevant-links.pdf) (search summary)
- CesiumJS ships an Animation widget (play, pause, reverse, speed "shuttle ring", sync to system clock) and a separate Timeline widget bound to the same clock — [Cesium Animation reference](https://cesium.com/learn/cesiumjs/ref-doc/Animation.html)

Camera, orbit rendering, selection
- Eyes added (April 2026) a "Trajectory" camera view for missions such as Artemis II with two presets: "Draw Mission" (whole path with the Earth-Moon system) and "Draw Near Moon" (camera behind the Moon with Earth in view) — [Eyes blog](https://science.nasa.gov/blogs/eyes/2026/04/30/trajectory-view-feature-goes-live/)
- CesiumJS `camera.flyTo` takes duration (auto-estimated from distance if omitted), easing function, complete and cancel callbacks and a maximum height; `flyHome` returns to a default view — [Cesium Camera reference](https://cesium.com/learn/cesiumjs/ref-doc/Camera.html)
- KeepTrack offers orbit paths, ground tracks, search by name or NORAD ID, Earth, planetarium and solar-system views, and time display in UTC, local or sensor-site zone. Its README states that changing the simulation date does not retrieve a historical catalogue, and that offline use requires preparing data and assets in advance — [KeepTrack README](https://raw.githubusercontent.com/thkruz/keeptrack.space/main/README.md)
- KeepTrack is AGPL-3.0 and its name is trademarked — [KeepTrack README](https://raw.githubusercontent.com/thkruz/keeptrack.space/main/README.md)
- KeepTrack v10 expanded keyboard shortcuts, aligned with Kerbal Space Program — [KeepTrack v10 announcement](https://keeptrack.space/space/keeptrack-v10) (search summary)
- Cosmographia renders trajectories, spacecraft orientation and instrument fields of view and footprints, with user control of what is shown, the vantage point and animation speed — [NAIF Cosmographia](https://naif.jpl.nasa.gov/naif/cosmographia.html) (search summary)
- satellite.js is MIT-licensed and provides ECI to ECF/geodetic conversion, look angles, Doppler factor and shadow calculation — [satellite.js README](https://raw.githubusercontent.com/shashwatak/satellite-js/develop/README.md)

Moon tools and mission trackers
- Moon Trek offers 3D fly-overs, layered datasets, feature search, per-product source and metadata, distance measurement, elevation plots, lighting and slope analysis, and bounding-box export (including 3D print files) — [Moon Trek about page](https://trek.nasa.gov/moon/jpl/config/textAbout.html)
- NASA's Artemis II tracker (AROW) showed an orbit view with labelled Earth, Moon and Orion, lines for the current and projected path, readouts of distance from Earth and Moon, mission elapsed time and velocity, key milestones, and downloadable ephemeris — [NASA: Track Artemis II](https://www.nasa.gov/missions/artemis/artemis-ii/track-nasas-artemis-ii-mission-in-real-time/)

### Inferences
- Copy behaviour, not code, from KeepTrack: AGPL code in this app would bring AGPL obligations.
- The most transferable "storytelling" device is the Eyes pattern of named camera presets tied to mission phases, combined with the tracker pattern of a few large readouts (mission elapsed time, distance to Earth, distance to Moon, velocity) and milestone markers.
- Solid line for the past path and faint or dashed line for the predicted path conveys time direction more clearly than one uniform polyline.

### Gaps
- No usable source for what satellite.js demo applications do well; the README mentions no demos.
- No official documentation found for onboarding or guided tours in any of these products, or for Eyes' exact slider and LIVE button behaviour.
- Cosmographia time-control and trail details (cosmoguide.org) were not opened. No hands-on testing of any product was done.

## Which Three.js techniques raise quality cheaply?

### Takeaway
All the needed pieces ship with the installed `three` 0.187 (CSS2DRenderer, UnrealBloomPass, OutputPass, Line2), so no new dependency is required; the day/night plus atmosphere shader from the official Earth example gives the largest visual gain for the least code.

### Cited Findings
Day/night and atmosphere (formulas from the official example, which is written in TSL for WebGPU) — [webgpu_tsl_earth source](https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/webgpu_tsl_earth.html)
- `sunOrientation = dot(worldNormal, sunDir)`; `fresnel = 1 - abs(dot(viewDir, worldNormal))`
- Surface: `colour = mix(night, day, smoothstep(-0.25, 0.5, sunOrientation))`
- Atmosphere colour: `mix(#bc490b, #4db2ff, smoothstep(-0.25, 0.75, sunOrientation))` (twilight to day)
- Rim tint on globe: `mix(colour, atmosphere, clamp(smoothstep(-0.5, 1, sunOrientation) * fresnel^2, 0, 1))`
- Outer shell: same sphere scaled 1.04, `BackSide`, transparent; `alpha = pow(remap(fresnel, 0.73, 1, 1, 0), 3) * smoothstep(-0.5, 1, sunOrientation)`

Sun position (offline)
- With `D = JD - 2451545.0` (degrees): `g = 357.529 + 0.98560028 D`; `q = 280.459 + 0.98564736 D`; `L = q + 1.915 sin g + 0.020 sin 2g`; `e = 23.439 - 0.00000036 D`; `RA = atan2(cos e sin L, cos L)`; `dec = asin(sin e sin L)`. Accuracy about 1 arcminute within two centuries of 2000 — [USNO approximate solar coordinates](https://aa.usno.navy.mil/faq/sun_approx)
- `GMST (hours) = mod(18.697375 + 24.065709824279 * D_UT, 24)` — [USNO approximate sidereal time](https://aa.usno.navy.mil/faq/GAST) (the page frames it with D_UT from 0h UT and quotes about 0.1 s per century precision loss; check the day-count convention against that page when implementing)

Bloom, labels, instancing, camera
- The selective bloom example uses layers, a bloom composer (RenderPass + UnrealBloomPass, HalfFloat target, not drawn to screen) with non-bloom meshes temporarily swapped to black, then a final composer with `samples: 4`, an additive mix pass and `OutputPass` for tone mapping and colour space — [selective bloom example](https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/webgl_postprocessing_unreal_bloom_selective.html)
- `CSS2DRenderer` (addon `three/addons/renderers/CSS2DRenderer.js`) attaches HTML elements to 3D objects as `CSS2DObject`, sorts them by `renderOrder` then distance, and works best at 100% zoom — [CSS2DRenderer docs](https://threejs.org/docs/pages/CSS2DRenderer.html)
- `InstancedMesh` has no bounding sphere until computed; after changing instance matrices call `computeBoundingSphere()` or raycasting can fail — [InstancedMesh docs](https://threejs.org/docs/pages/InstancedMesh.html.md), [forum report](https://discourse.threejs.org/t/raycast-fails-after-modifying-the-instance-matrices/53791)
- `camera-controls` (MIT) is an OrbitControls alternative with smooth transitions: `setLookAt(..., enableTransition)`, `fitToSphere`, `smoothTime` default 0.25 s — [camera-controls](https://github.com/yomotsu/camera-controls)

### Inferences
- The app uses `WebGLRenderer`, so port the TSL formulas into a GLSL `ShaderMaterial` (about 40 lines) instead of switching to WebGPU. Remember `#include <colorspace_fragment>` and sRGB colour space on both textures.
- Frame alignment matters here: the Earth scene is Earth-fixed (`toScene` maps ECEF x,y,z to scene x,z,-y). The Sun direction is `lat = dec`, `lon = RA - GMST*15`, which `llToScene(lat, lon)` converts directly. A celestial star sphere in this scene must rotate by GMST about +y (verify sign visually).
- Bloom is the least cheap item: it adds a second scene render and blur passes per frame. Use it, if at all, only on the lunar and mission-control views; additive-blended sprite halos on selected satellites get most of the effect for almost nothing. Never bloom data colours that a legend must match.
- Satellite catalogue: the existing single `THREE.Points` is already the cheapest option; do not convert thousands of satellites to `InstancedMesh`. A small custom point shader (round soft sprite, size by selection) is the better upgrade. `InstancedMesh` fits terrain rocks/hazard markers and rover wheels.
- Labels: use CSS2D for a handful of items only (selected object, hovered object, ground station, relays, start/goal, rover, Earth/Moon). CSS2D elements are not depth-occluded by meshes, so hide labels behind the globe with the same ray-sphere test `EarthGlobe` already uses for picking.
- Camera transitions: OrbitControls plus a 0.8 s eased interpolation of `target` and of camera direction/radius (slerp direction, lerp radius so the path never crosses the globe) is about 30 lines in `Stage`; `camera-controls` is only worth adding if fit-to-object and follow become complex.
- Displacement: true lunar relief is under 1% of the radius, so a displaced globe shows little. A normal map baked from LOLA data at setup is more visible and cheaper; if displacing, label the exaggeration factor on screen.
- `TerrainView` already builds real vertex displacement from the DEM. The cheap gains there are physically correct Sun azimuth/elevation (the backend `src/terrain/sun.py` already computes the Sun vector), a draped hillshade or contour lines mixed into the overlay colours, and a scale bar and north arrow.

### Gaps
- No frame-time measurements on the target machine for bloom, 4k textures or CSS2D.
- The official `Line2`/dashed-line and `OrbitControls` doc pages were not opened; no source collected for an official starfield technique.

## Which free, redistributable assets exist?

### Takeaway
NASA's Blue Marble, Black Marble, CGI Moon Kit and Deep Star Maps cover every texture need at roughly 6 MB total for web-sized versions; NASA material is generally not copyrighted in the US, but credit it and never use the NASA insignia.

### Cited Findings
Licence
- NASA content is generally not subject to copyright in the US; educational and informational use including websites and simulations is permitted; NASA should be acknowledged as source; no implied endorsement; insignia and logotype are not public domain; some images on NASA sites are third-party copyrighted and marked as such — [NASA images and media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/)

Verified files (HTTP 200 and byte size checked by HEAD request in this research unless noted)

| Asset | URL | Pixels | Size |
|---|---|---|---|
| Moon colour (2025 version) | https://svs.gsfc.nasa.gov/vis/a000000/a004700/a004720/lroc_color_2k.jpg | 2048x1024 | 457,942 B |
| Moon colour, higher res (convert at setup) | https://svs.gsfc.nasa.gov/vis/a000000/a004700/a004720/lroc_color_poles_4k.tif | 4096x2048 | 13.1 MB |
| Moon displacement, preview grade | https://svs.gsfc.nasa.gov/vis/a000000/a004700/a004720/ldem_3_8bit.jpg | 1024x512 | 111,552 B |
| Moon displacement, 16-bit | https://svs.gsfc.nasa.gov/vis/a000000/a004700/a004720/ldem_4_uint.tif | 1440x720 | 2.08 MB |
| Earth day, Blue Marble NG, August | https://assets.science.nasa.gov/content/dam/science/esd/eo/images/bmng/bmng-topography-bathymetry/august/world.topo.bathy.200408.3x5400x2700.jpg | 5400x2700 | 2.31 MB |
| Earth night, Black Marble 2016 colour | https://assets.science.nasa.gov/content/dam/science/esd/eo/images/imagerecords/144000/144898/BlackMarble_2016_01deg.jpg | 3600x1800 | 779,638 B |
| Star map, JPEG (2012 Deep Star Maps) | https://svs.gsfc.nasa.gov/vis/a000000/a003800/a003895/starmap_4k.jpg | 4k (celestial) | 2.35 MB |
| Star map, 2020, HDR | https://svs.gsfc.nasa.gov/vis/a000000/a004800/a004851/starmap_2020_4k.exr | 4096x2048 | 36.0 MB |

Source pages and notes
- CGI Moon Kit: credit "NASA's Scientific Visualization Studio"; float displacement files are km relative to 1737.4 km; `_uint` files are half-metres with a +20,000 offset; the page says the colour map is optimised for aesthetics, not science — [SVS 4720](https://svs.gsfc.nasa.gov/4720/)
- Deep Star Maps 2020: credit "NASA/Goddard Space Flight Center Scientific Visualization Studio"; celestial and galactic versions, 4k to 64k, EXR; separate Milky Way, bright-star, grid and constellation layers — [SVS 4851](https://svs.gsfc.nasa.gov/4851/)
- 2012 star maps include JPEG and TIFF at 4k, 8k, 16k — [SVS 3895](https://svs.gsfc.nasa.gov/3895)
- Black Marble 2016 also comes as 13500x6750 JPEG and grayscale — [Earth at Night maps](https://science.nasa.gov/earth/earth-observatory/earth-at-night/maps)
- Blue Marble NG is monthly; 5400x2700 JPEG for each month — [Blue Marble base topography and bathymetry](https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-topography-bathymetry); the credit requested is "NASA Earth Observatory" per [NEO README](https://neo.gsfc.nasa.gov/archive/bluemarble/README.txt) (search summary)
- Both SVS pages carried a notice that their URLs will redirect to science.nasa.gov on December 16 — [SVS 4720](https://svs.gsfc.nasa.gov/4720/), [SVS 4851](https://svs.gsfc.nasa.gov/4851/)

### Inferences
- That redirect is days away from the research date: download in the setup script now, follow redirects (`curl -L`), pin SHA-256 checksums, and store the files so the app never fetches them at runtime.
- Use the JPEG star map to avoid shipping `EXRLoader` and a 36 MB file. Resize Earth day to 4096x2048 and keep night at 3600x1800.
- Browsers do not decode TIFF in `TextureLoader`; convert TIFF to PNG/JPEG (or a binary height array) in the Python setup step. 8-bit displacement will show stair-stepping.
- The current `public/textures/earth.jpg` (4096x2048) and `moon.jpg` (2048x1024) have no provenance note that a grep of `scripts`, `src`, `docs` and `README.md` could find. Add a credits file and an in-app "Data and imagery credits" panel.

### Gaps
- Map centring and handedness conventions (Moon kit longitude origin; star map RA direction) were not confirmed from the fetched text. Verify against known features before shipping.
- Whether SVS 4851's star catalogue sources require extra ESA/Gaia attribution was not checked.
- Black Marble 13500x6750 file size is not listed on the page.

## Which operations-console design guidance applies?

### Takeaway
Keep the console mostly neutral, reserve a fixed status palette (with shape or icon plus text) for status only, never encode meaning by hue alone, and meet 3:1 contrast for graphics needed to read the data.

### Cited Findings
- Astro UXDS (space operations design system) status levels on dark theme: Critical #FF3838, Serious #FFB302, Caution #FCE83A, Normal #56F000, Standby #2DCCFF, Off #A4ABB6. Status symbols pair colour with shape; consolidated status shows the most urgent level; red is reserved for urgent states; avoid adding colours — [Astro status system source (GitHub mirror)](https://raw.githubusercontent.com/wkbrd/astro-www/main/src/pages/patterns/status-system.md); official page [astrouxds.com](https://astrouxds.com/patterns/status-system/) did not render for the fetch tool, and search results showed inconsistent hex mappings across versions
- WCAG 1.4.11 requires at least 3:1 contrast against adjacent colours for UI components and parts of graphics required to understand the content, including chart lines; distinguishing series by colour alone can still fail 1.4.1 — [W3C Understanding 1.4.11](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html)
- ISA-101 "high performance HMI" practice uses grey, muted normal states with colour reserved for abnormal conditions; secondary sources disagree on exact greys — [control.com](https://control.com/technical-articles/going-gray/), [ISA blog](https://blog.isa.org/the-high-performance-hmi) (search summary; the standard itself was not read)
- Open MCT shows limit violations (yellow and red) inline in tables, plots and layouts only while the limit is exceeded — [Open MCT User's Guide](https://nasa.github.io/openmct/docs/static/files/Open_MCT_Users_Guide.pdf)

### Inferences (checked against the current code)
- Computed contrast: text colours are fine (muted #8493a8 on panels 5.5-5.9:1; status colours 5.2:1 or better). Borders and gridlines are weak: #1f2a3a 1.2-1.35:1, input border #2a384c 1.4-1.65:1, Plotly grid #1d2735 about 1.2:1. Raise interactive control borders to at least 3:1 (about #5b6b80, which gives 3.1-3.6:1). Decorative panel borders can stay faint.
- The `REAL` and `SIMULATED` tags reuse the good (green) and warn (amber) colours, so provenance reads as health. Give provenance its own neutral or violet treatment plus a solid versus dashed outline.
- The lunar coverage overlay uses an HSL red-to-cyan sweep and the relay ramp runs red-orange-green-cyan. Replace with a perceptually uniform ramp (viridis or cividis) with a numeric colour bar.
- Status needs shape or icon plus word (the topbar chip already says STALE/CACHED; `Metric` tone is colour only).
- Font sizes of 9-11 px are used widely; make 11 px the floor and 12-13 px the default for table data; add `font-variant-numeric: tabular-nums`.
- Keyboard access gaps: clickable table rows, search results, route legend spans and figure thumbnails are not focusable controls. Add buttons or `tabIndex` plus key handlers, visible `:focus-visible`, and honour `prefers-reduced-motion` (several views autoplay).
- `Inter` is named in CSS but no font file is bundled in `public/`, so appearance depends on the machine. Bundle a font (check its licence) or declare a system stack.

### Gaps
- NASA's own human-factors colour standards (e.g. NASA-STD-3001, Ames colour guidance) were not consulted.
- No colour-vision-deficiency simulation was run on the existing series or route palettes.

## Implementable upgrade list for this app (priority order)

### Takeaway
Do the shared time context, the correct-Sun Earth shader, labels/hover/follow and the accessibility fixes first; bloom, displacement and guided tours come last.

### Cited Findings
Observations from the code in `frontend/src` (local reading, no web source):
- Each view has its own clock: `EarthIntel` a minute-offset slider (-180 to +1440, no play or rate), `LunarLab` a 90 ms interval, `RoverLab` a 50 ms interval, `MissionControl` discrete 4.5 s phase steps. The header clock is wall time only.
- Earth is a tinted unlit `MeshBasicMaterial` with no terminator; Moon and terrain use fixed, non-physical light directions; stars are 1,800 random points.
- Picking is click-only (no hover, no labels, no camera follow, no reset view).
- `MoonGlobe` disposes and recreates satellite spheres and link lines on every time step; `TerrainView` rebuilds the rover meshes on every fraction change.
- `Plot` depends on `data` and `layout` object identity, which pages recreate on each render, so playback state in `RoverLab`/`LunarLab` triggers `Plotly.react` on static charts many times per second.
- Routing already ignores a query string in the hash (`split("?")`), so URL-encoded state is easy to add.

External patterns behind items below are cited in the sections above.

### Inferences
Priority 1 (foundation)
1. **Shared time context** (M). `TimeContext` with `mode: live | fixed`, `t`, `rate` (pause, 1x, 10x, 100x, 1000x), bounds and event markers; one `TimeBar` component used by every animated page; `?t=&rate=&sel=` in the hash. Keys: space play/pause, left/right step, L go live. Show an amber "PREVIEW, not now" border when not live. Keep simulated mission time (T+) visibly distinct from real UTC.
2. **Stop per-tick rebuilds and replots** (S-M). Keep meshes and update `position`/`geometry`; drive animation from `Stage.frame`; `useMemo` plot data and layout; set Plotly `uirevision` so zoom survives updates. This is a prerequisite for smooth playback.
3. **Synced time cursor on plots** (S-M). Vertical line at current `t` on pass, coverage, ascent, battery and elevation plots (via `Plotly.relayout` on shapes); click a plot point or event-log row to seek.
4. **Accessibility and colour pass** (S). Items in the previous section; one CSS token set for status colours; separate provenance styling.

Priority 2 (visual quality)
5. **Asset setup script and credits panel** (S). Files and checksums from the asset table.
6. **Earth day/night shader, atmosphere shell, correct Sun** (M). GLSL port plus USNO formulas; terminator follows the time context; "flat lighting" toggle so satellites stay readable.
7. **Textured star sphere** (S). JPEG map on a large inward-facing sphere, dimmed to about 30-40% so it does not compete with data, rotated by GMST.
8. **Camera system in `Stage`** (M). Eased `flyTo`, "reset view", "follow selected" (move target and camera with the object each frame), presets per page (Earth: global, ground station, selected; lunar: south pole, equatorial, face-on to orbit; rover: top-down, chase, overview).
9. **Labels, hover and selection** (M). CSS2D labels with occlusion test; hover tooltip (name, altitude); throttle hover picking; keyboard-navigable search with Enter to select and fly.
10. **Orbit and ground-track rendering** (S-M). Past solid, future dashed or fading by vertex colour; tick marks every 10 min; sub-satellite point with nadir line; horizon footprint circle for the selected satellite at the chosen mask; ground-station visibility circle. Add an optional 2D equirectangular ground-track map (canvas over the same texture).

Priority 3 (page specifics)
11. **Mission control** (M-L). Continuous timeline with phase bands and event markers; large readouts (mission elapsed time, distance to Earth and Moon, speed, phase); per-phase camera preset and one-sentence caption; 3D transfer view instead of a stretched 2D plot where the data allows (the current model is planar, so label it so).
12. **Rover lab** (M). Physical Sun vector from the backend with shadows tied to time; hover readout (elevation, slope, hazard); measure-distance and profile-along-line tools as in Moon Trek; scale bar, north arrow, exaggeration label and slider; driven path solid versus remaining path faint; chase camera.
13. **Lunar relay lab** (S-M). Relay labels, link lines styled by elevation above mask, visibility cone at the site, uniform-ramp coverage overlay with colour bar, Gantt-style visibility strip under the time bar.
14. **Rocket lab** (S-M). Event markers labelled on plots (stage separation, MECO, fairing, max-q), "pin as baseline" to overlay a previous run, linked hover across the six ascent charts.
15. **Analytics** (S). Dark-theme figure export or a framed light container; captions that say what each figure shows instead of file names.
16. **Onboarding** (S-M). First-visit dismissible overlay of 4-5 steps stored in `localStorage`, a "?" shortcut sheet, and a "Take the tour" button that drives the time context and camera presets.

Optional polish
17. Selective bloom or sprite halos on selected objects, relays and engine events (S-M).
18. LOLA normal map or exaggerated displacement on the Moon globe (M).

Offline check (S): no runtime CDN, tile server or web font; test with networking disabled after setup. CesiumJS is not recommended as a migration: the current Three.js scenes cover the need and the patterns can be reimplemented.

### Gaps
- Effort estimates and priority order are judgement, not measured.
- The app was not launched, so layout problems visible only at runtime (overlap, performance, small screens) are not covered.
- Backend support for returning Sun vectors and Earth-Moon distances per time step was not audited beyond `src/terrain/sun.py`.
