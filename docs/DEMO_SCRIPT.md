# Three-minute demonstration script

Start: `./scripts/run.sh`, open http://127.0.0.1:8000. Screen at 1600 px wide or more. Times are approximate.

**0:00 Mission Control (20 s).** "LUNA-OPS links real Earth orbital data, a simulated rocket and lunar relays, and a rover on real lunar terrain.
Every panel is tagged REAL or SIMULATED. The top bar shows the catalogue we downloaded, its retrieval time and median element age." Point at the timeline of ten phases and press **Play mission** for a few seconds.

**0:20 Earth Orbital Intelligence (50 s).** "These 21,795 points are public CelesTrak orbital elements propagated with SGP4 to now. They are not GPS telemetry; the inspector says so."
Click the ISS: show state vector, period, provenance. Switch colour to orbit regime, filter to Starlink. Drag the time slider forward 90 minutes. Open **Passes and Doppler**:
"Delhi is typed in manually; we never read the laptop's location." Select a pass, enter 437 MHz as an illustrative frequency. Open **Conjunction awareness**: "published rows are shown unchanged; our screen is educational and computes no probability."

**1:10 Rocket Design Lab (30 s).** "An illustrative two-stage vehicle reaches 195 by 205 km. Δv losses close against the rocket equation." Drag the TLI offset slider by 1 m/s: "a metre per second moves perilune by hundreds of kilometres."

**1:40 Lunar Orbital Lab (25 s).** "Three hypothetical relays in frozen-condition elliptical orbits, Moon-centred, never SGP4. 100 % availability at the south pole with a 10 degree mask." Click **3 sat** then **1 sat**, Apply: availability drops to about 72 % with gaps.

**2:05 Autonomous Rover Lab (40 s).** "Real NASA LOLA elevation, about 16 km. Most 5 m pixels are interpolated, so we plan at 50 m." Switch overlays: slope, illumination, relay availability. Show the four routes and the comparison table.
Click **Set start on map**, then **Set goal on map**, then **Plan routes**.

**2:45 Mission Analytics (15 s).** "The answer to our question is mostly no. Route shaping around relays gained at most 0.6 points of linked time. Timing and relay design mattered more.
All of this regenerates with `./scripts/run_experiments.sh`." End.

Fallbacks: if the 3D view is slow, shrink the window; the catalogue works offline from cache and shows its age.
