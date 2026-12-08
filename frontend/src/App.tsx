import { useEffect, useState } from "react";
import { cached, useAsync, shortUtc, fmt } from "./api";
import MissionControl from "./pages/MissionControl";
import EarthIntel from "./pages/EarthIntel";
import RocketLab from "./pages/RocketLab";
import LunarLab from "./pages/LunarLab";
import RoverLab from "./pages/RoverLab";
import Analytics from "./pages/Analytics";

const PAGES = [
  ["mission", "Mission Control", MissionControl], ["earth", "Earth Orbital Intelligence", EarthIntel],
  ["rocket", "Rocket Design Lab", RocketLab], ["lunar", "Lunar Orbital Lab", LunarLab],
  ["rover", "Autonomous Rover Lab", RoverLab], ["analytics", "Mission Analytics", Analytics],
] as const;

export default function App() {
  const read = () => PAGES.find((p) => "#/" + p[0] === window.location.hash.split("?")[0]) ?? PAGES[0];
  const [page, setPage] = useState(read);
  const [now, setNow] = useState(new Date());
  useEffect(() => {
    const on = () => setPage(read());
    window.addEventListener("hashchange", on);
    const id = setInterval(() => setNow(new Date()), 1000);
    return () => { window.removeEventListener("hashchange", on); clearInterval(id); };
  }, []);
  const status = useAsync(() => cached("/api/orbit/status"), []);
  const s = status.data;
  const Page = page[2];
  return (
    <div className="app">
      <nav>
        <div className="brand"><b>LUNA<span>-OPS</span></b><small>mission digital twin</small></div>
        {PAGES.map(([key, label], i) => (
          <a key={key} href={`#/${key}`} className={page[0] === key ? "active" : ""}><i>{String(i + 1).padStart(2, "0")}</i>{label}</a>
        ))}
        <div className="legend-note">
          <p><span className="tag real">REAL</span> public Earth catalogue, LOLA terrain</p>
          <p><span className="tag sim">SIMULATED</span> rocket, transfer, lunar relays, rover</p>
          <p>Educational software. Not for flight operations.</p>
        </div>
      </nav>
      <main>
        <div className="topbar">
          <h1>{page[1]}</h1>
          <div className="row">
            {s && <span className={`chip ${s.stale ? "bad" : "good"}`}>{s.stale ? "STALE" : "CACHED"} catalogue · {s.count.toLocaleString()} objects · retrieved {shortUtc(s.retrieved_utc)} · median element age {fmt(s.median_age_h)} h</span>}
            {status.error && <span className="chip bad">catalogue unavailable</span>}
            <span className="chip mono">{now.toISOString().slice(0, 19).replace("T", " ")} UTC</span>
          </div>
        </div>
        <Page />
      </main>
    </div>
  );
}
