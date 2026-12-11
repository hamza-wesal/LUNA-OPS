import { Component, ReactNode, Suspense, lazy, useEffect, useState } from "react";
import { cached, get, useAsync, shortUtc, ago } from "./api";
import Home from "./pages/Home";

// Each page is downloaded when first opened.
const MissionControl = lazy(() => import("./pages/MissionControl"));
const EarthIntel = lazy(() => import("./pages/EarthIntel"));
const RocketLab = lazy(() => import("./pages/RocketLab"));
const LunarLab = lazy(() => import("./pages/LunarLab"));
const RoverLab = lazy(() => import("./pages/RoverLab"));
const Analytics = lazy(() => import("./pages/Analytics"));
const Methods = lazy(() => import("./pages/Methods"));
const MoonAtlas = lazy(() => import("./pages/MoonAtlas"));
const LiveFeeds = lazy(() => import("./pages/LiveFeeds"));
const Directory = lazy(() => import("./pages/Directory"));

const PAGES = [
  ["home", "Start here", Home], ["moon", "Moon Atlas", MoonAtlas], ["live", "Live Space Feed", LiveFeeds],
  ["earth", "Earth Orbital Intelligence", EarthIntel], ["mission", "Mission Control", MissionControl],
  ["rocket", "Rocket Design Lab", RocketLab], ["lunar", "Lunar Orbital Lab", LunarLab],
  ["rover", "Autonomous Rover Lab", RoverLab], ["directory", "Space Directory", Directory], ["analytics", "Mission Analytics", Analytics],
  ["methods", "Data & Methods", Methods],
] as const;
const GROUPS: [string, string[]][] = [
  ["", ["home"]], ["Explore", ["moon", "live", "earth"]], ["Build", ["mission", "rocket", "lunar", "rover"]], ["Reference", ["directory", "analytics", "methods"]],
];

const INTROS: Record<string, string> = {
  moon: "Every landing, impact, orbiter and rover, on a globe you can zoom into and a timeline from 1959 to today.",
  live: "Launches, news and spaceflight data fetched from public sources, each with its source and age.",
  directory: "Space agencies and companies around the world, with links to their official websites.",
  earth: "Every dot is a real catalogued object around Earth, placed from public orbit data (not live tracking). Click one, or search, to see where it is and when it passes over your ground station.",
  rocket: "A simplified rocket you can change. Press Simulate ascent to see whether it reaches orbit, then whether it has enough fuel to go on to the Moon.",
  lunar: "Imagined relay satellites circling the Moon. Coloured ground shows how often at least one is in view; a line from the red site marker means that satellite is visible right now.",
  rover: "Real lunar south-pole terrain with candidate driving routes for a simulated rover. Compare which route is shorter, safer, sunnier or better connected.",
  methods: "Where each number comes from, what has been checked, and what this tool cannot tell you.",
  analytics: "Results of the stored experiments behind this project: charts first, then the written findings and the raw data files.",
};

class Boundary extends Component<{ children: ReactNode }, { error?: string }> {
  state: { error?: string } = {};
  static getDerivedStateFromError(e: Error) { return { error: e.message }; }
  render() {
    return this.state.error ? <div className="note bad" role="alert">This page could not be drawn: {this.state.error}. Reload to try again.</div> : this.props.children;
  }
}

function Clock() {
  const [now, setNow] = useState(new Date());
  useEffect(() => { const id = setInterval(() => setNow(new Date()), 1000); return () => clearInterval(id); }, []);
  return <span className="chip mono">{now.toISOString().slice(0, 19).replace("T", " ")} UTC</span>;
}

export default function App() {
  const read = () => PAGES.find((p) => "#/" + p[0] === window.location.hash.split("?")[0]) ?? PAGES[0];
  const [page, setPage] = useState(read);
  useEffect(() => {
    const on = () => { setPage(read()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  const [poll, setPoll] = useState(0);
  useEffect(() => { const id = setInterval(() => setPoll((n) => n + 1), 60_000); return () => clearInterval(id); }, []);
  // The server may download a newer catalogue while the page is open.
  const status = useAsync(() => (poll ? get("/api/orbit/status") : cached("/api/orbit/status")), [poll]);
  const s = status.data;
  const Page = page[2];
  const [menu, setMenu] = useState(false);
  useEffect(() => { setMenu(false); document.title = `${page[1]} · LUNA-OPS`; }, [page]);
  return (
    <div className="app">
      <nav>
        <div className="brand"><b>LUNA<span>-OPS</span></b><small>mission digital twin</small></div>
        <button className="menu-btn" aria-expanded={menu} aria-controls="menu" onClick={() => setMenu(!menu)}>{menu ? "Close" : "Menu"}</button>
        <div id="menu" className={`links-nav ${menu ? "open" : ""}`}>{GROUPS.map(([group, keys]) => (
          <div key={group}>
            {group && <h2>{group}</h2>}
            {keys.map((k) => { const label = PAGES.find((p) => p[0] === k)![1]; return (
              <a key={k} href={`#/${k}`} onClick={() => setMenu(false)} className={page[0] === k ? "active" : ""} aria-current={page[0] === k ? "page" : undefined}>{label}</a>); })}
          </div>))}
        </div>
        <div className="legend-note">
          <p>Educational software. Not for flight operations.</p>
        </div>
      </nav>
      <main>
        <div className="topbar">
          <h1>{page[1]}</h1>
          <div className="row">
            {s && <a href="#/methods" className={`chip ${s.stale ? "warn" : "good"}`} title={`Earth orbit catalogue retrieved ${shortUtc(s.retrieved_utc)}. It is a downloaded copy, not live tracking.`}>{s.count.toLocaleString()} objects · orbit data from {ago(s.retrieved_utc)}</a>}
            {status.error && <span className="chip bad">catalogue unavailable</span>}
            <Clock />
          </div>
        </div>
        {INTROS[page[0]] && <p className="intro">{INTROS[page[0]]}</p>}
        <Boundary key={page[0]}><Suspense fallback={<div className="note busy" role="status"><i className="spinner" />Loading…</div>}><Page /></Suspense></Boundary>
      </main>
    </div>
  );
}
