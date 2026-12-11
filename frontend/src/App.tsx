import { Component, ReactNode, useEffect, useState } from "react";
import { cached, get, useAsync, shortUtc, ago } from "./api";
import MissionControl from "./pages/MissionControl";
import EarthIntel from "./pages/EarthIntel";
import RocketLab from "./pages/RocketLab";
import LunarLab from "./pages/LunarLab";
import RoverLab from "./pages/RoverLab";
import Analytics from "./pages/Analytics";
import Methods from "./pages/Methods";

const PAGES = [
  ["mission", "Mission Control", MissionControl], ["earth", "Earth Orbital Intelligence", EarthIntel],
  ["rocket", "Rocket Design Lab", RocketLab], ["lunar", "Lunar Orbital Lab", LunarLab],
  ["rover", "Autonomous Rover Lab", RoverLab], ["analytics", "Mission Analytics", Analytics],
  ["methods", "Data & Methods", Methods],
] as const;

const INTROS: Record<string, string> = {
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
  // On narrow screens the menu scrolls sideways; keep the current page in view.
  useEffect(() => { const a = document.querySelector<HTMLElement>("nav a.active"); if (a?.parentElement) a.parentElement.scrollLeft = a.offsetLeft - 16; }, [page]);
  return (
    <div className="app">
      <nav>
        <div className="brand"><b>LUNA<span>-OPS</span></b><small>mission digital twin</small></div>
        <div className="links-nav">{PAGES.map(([key, label], i) => (
          <a key={key} href={`#/${key}`} className={page[0] === key ? "active" : ""} aria-current={page[0] === key ? "page" : undefined}><i>{String(i + 1).padStart(2, "0")}</i>{label}</a>
        ))}</div>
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
        <Boundary key={page[0]}><Page /></Boundary>
      </main>
    </div>
  );
}
