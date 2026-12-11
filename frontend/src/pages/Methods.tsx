import { cached, get, useAsync, shortUtc, ago } from "../api";
import { Panel, Table, Status } from "../components/ui";

const link = (href: string, text: string) => <a href={href} target="_blank" rel="noreferrer">{text}</a>;

const KINDS: [string, string, string][] = [
  ["Real", "Satellite orbital elements", "Published by CelesTrak. Positions shown are calculated from them with SGP4; they are not tracking data and are typically kilometres out."],
  ["Real", "Lunar terrain", "NASA LOLA elevation near the south pole. About 90 % of the 5 m pixels are interpolated; planning uses a 50 m grid that cannot see rocks or small craters."],
  ["Real", "Sun direction", "JPL DE421 ephemeris and lunar orientation kernel."],
  ["Real", "Space weather", "NOAA measurements for the present moment. Shown for context; the simulation does not use them."],
  ["Simulated", "Rocket ascent and transfer to the Moon", "Planar point-mass model of an illustrative vehicle. Descent and landing are not simulated."],
  ["Simulated", "Rover driving, routes and energy", "Route search over the real terrain with a model rover."],
  ["Simulated", "Lunar relay satellites", "These satellites do not exist. Orbits are numerically integrated; visibility assumes a smooth Moon in the Lunar Lab."],
  ["Assumed", "Vehicle, lander, rover and radio values", "Chosen for illustration, not taken from any real hardware."],
  ["Assumed", "Mission dates and ground station", "Example values; the station can be changed on the Earth page."],
];

const CHECKS = [
  ["Satellite propagation", "SGP4 output against the published verification values; Earth-fixed positions and pass times against the Skyfield library."],
  ["Atmosphere and rocket", "Air model against the US Standard Atmosphere 1976 table; integrated thrust against the rocket equation."],
  ["Transfer to the Moon", "Closest approach against a second, independent integrator."],
  ["Relay orbits", "Integrator against the analytic Kepler solution and against a direct integration; gravity terms against the gradient of the potential."],
  ["Route planning", "A* path cost against the NetworkX library; steep ground is never crossed; slope calculation on a known plane."],
  ["Live data", "Feed parsing against saved real responses; missing or old data are reported as unknown, never as quiet."],
];

const LIMITS = [
  "Educational and research software. Not flight-qualified, not operational, not validated against hardware.",
  "Conjunction screening has no covariance data and gives no collision probability.",
  "Debris coverage is limited to three breakup clouds and rocket bodies.",
  "The transfer is planar, with the Moon on a circular orbit and instantaneous burns.",
  "Relay orbits ignore the Sun’s gravity, radiation pressure and higher lunar gravity terms.",
  "No wheel-soil, thermal, fault or localisation model for the rover. Time-dependent routes are approximate.",
  "One 16 km lunar site.",
];

export default function Methods() {
  const orbit = useAsync(() => cached("/api/orbit/status"), []);
  const weather = useAsync(() => get("/api/spaceweather"), []);
  const o = orbit.data, w = weather.data;
  return (
    <>
      <Panel title="Data sources">
        <Status label="Checking data status…" loading={orbit.loading || weather.loading} error={orbit.error || weather.error} />
        <Table max={600} cols={["Source", "Used for", "How current"]} rows={[
          [link("https://celestrak.org/NORAD/elements/", "CelesTrak GP and SATCAT"), "Earth satellites and debris", o ? `Retrieved ${shortUtc(o.retrieved_utc)} (${ago(o.retrieved_utc)}). ${o.auto_refresh.enabled ? `Automatic refresh on: ${o.auto_refresh.note}.` : "Automatic refresh off."}` : "—"],
          [link("https://celestrak.org/SOCRATES/", "CelesTrak SOCRATES Plus"), "Published close approaches", "Stored report; its date is shown with the table"],
          [link("https://www.swpc.noaa.gov/", "NOAA Space Weather Prediction Center"), "Space weather", w ? `${w.state === "live" ? "Live" : w.state}; retrieved ${ago(w.retrieved_utc)}` : "—"],
          [link("https://pgda.gsfc.nasa.gov/products/78", "NASA PGDA LOLA 5 m terrain, Site01"), "Rover terrain", "Fixed dataset, downloaded 2026-12-08"],
          [link("https://pds-geosciences.wustl.edu/missions/lro/lola.htm", "NASA LOLA gridded elevation (PDS)"), "Distant horizon and shadows", "Fixed dataset, downloaded 2026-12-08"],
          [link("https://naif.jpl.nasa.gov/naif/data.html", "JPL NAIF kernels (DE421)"), "Sun position", "Fixed dataset"],
          [link("https://db.satnogs.org/", "SatNOGS DB"), "One example radio frequency (ISS)", "Community listing, unverified"],
          [link("https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/", "NASA Blue Marble and SVS LRO imagery"), "Globe textures", "Display only"],
        ]} />
      </Panel>
      <Panel title="What is real, simulated or assumed">
        <Table max={600} cols={["Kind", "Item", "Detail"]} rows={KINDS.map(([k, item, text]) => [<span className={`tag ${k === "Real" ? "real" : "sim"}`}>{k.toUpperCase()}</span>, item, text])} />
      </Panel>
      <Panel title="Credits">
        <ul>
          <li>Earth image: {link("https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/", "Blue Marble: Next Generation")} (August 2004, topography and bathymetry), NASA Earth Observatory; resized.</li>
          <li>Moon image: {link("https://svs.gsfc.nasa.gov/4720", "CGI Moon Kit")}, NASA’s Scientific Visualization Studio, from Lunar Reconnaissance Orbiter data.</li>
          <li>Lunar elevation: NASA LRO Lunar Orbiter Laser Altimeter (LOLA) team, NASA PGDA and PDS. Site terrain: Barker et al. (2021).</li>
          <li>Ephemeris and lunar orientation: NASA/JPL NAIF.</li>
          <li>Orbit data and close-approach reports: {link("https://celestrak.org/", "CelesTrak")}. Space weather: NOAA Space Weather Prediction Center. Radio listing: SatNOGS DB (CC BY-SA 4.0).</li>
        </ul>
        <p className="muted">No endorsement by NASA, NOAA, CelesTrak or SatNOGS is implied. Software licences are listed in <code>THIRD_PARTY_NOTICES.md</code>.</p>
      </Panel>
      <div className="split">
        <Panel title="Automated checks">
          <Table max={600} cols={["Area", "What is compared"]} rows={CHECKS} />
          <p className="muted">These check the software against references and itself (run with <code>python run.py --test</code>). None is a comparison with flight or field measurements.</p>
        </Panel>
        <Panel title="Known limitations">
          <ul>{LIMITS.map((x) => <li key={x}>{x}</li>)}</ul>
        </Panel>
      </div>
    </>
  );
}
