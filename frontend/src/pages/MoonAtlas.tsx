import { useEffect, useMemo, useRef, useState } from "react";
import { cached, get, useAsync, ago } from "../api";
import { Status, autoplay } from "../components/ui";
import AtlasGlobe, { GlobeHandle, at } from "../components/AtlasGlobe";
import AtlasCharts from "../components/AtlasCharts";
import { Craft, Discovery, GROUPS, Mission, colorOf, coords, group, niceDate, yearOf } from "../components/AtlasTypes";
import "./atlas.css";

const START = 1959, END = 2031;
const TYPES = ["crewed landing", "landing", "rover", "impact", "orbiter", "flyby", "crewed flight"];
const OUTCOMES = ["success", "partial", "failure", "planned"];
const JUMPS: [string, string][] = [["apollo-11", "Apollo 11, first crew"], ["chandrayaan-3-vikram-and-pragyan", "Shiv Shakti"], ["chang-e-4-and-yutu-2-rover", "First far-side landing"], ["apollo-17", "Last crew (1972)"], ["blue-ghost-mission-1", "Blue Ghost"]];
const SPEEDS = [1, 60, 600, 3600];

export default function MoonAtlas() {
  const { data, error, loading } = useAsync(() => cached("/api/atlas/data"), []);
  const [mode, setMode] = useState<"history" | "now">("history");
  const today = useMemo(() => yearOf(new Date().toISOString().slice(0, 10)), []);
  const [cursor, setCursor] = useState(today);
  const [playing, setPlaying] = useState(false);
  const [off, setOff] = useState<string[]>([]);
  const [type, setType] = useState("");
  const [outcome, setOutcome] = useState("");
  const [commercial, setCommercial] = useState(false);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string>();
  const [pin, setPin] = useState<{ lat: number; lon: number; label: string } | null>(null);
  const globe = useRef<GlobeHandle>(null);
  const top = useRef<HTMLDivElement>(null);

  const missions: Mission[] = data?.missions ?? [];
  const discoveries: Discovery[] = data?.discoveries ?? [];
  const filtered = useMemo(() => missions.filter((m) =>
    !off.includes(group(m.country)) && (!type || m.type === type) && (!outcome || m.outcome === outcome) && (!commercial || m.commercial)
    && (!query || `${m.name} ${m.agency} ${m.site ?? ""} ${m.date}`.toLowerCase().includes(query.toLowerCase()))),
  [missions, off, type, outcome, commercial, query]);
  // At "today" and earlier only what has happened is shown; slide past today to add planned missions.
  const shown = useMemo(() => filtered.filter((m) => outcome === "planned" || (m.outcome === "planned" ? cursor > today + 0.01 && yearOf(m.date) <= cursor : yearOf(m.date) <= cursor + 0.001)), [filtered, cursor, today, outcome]);
  const marks = useMemo(() => (mode === "history" ? shown.filter((m) => m.lat !== undefined) : []), [shown, mode]);
  const current = missions.find((m) => m.id === selected);

  useEffect(() => {
    if (!playing) return;
    const id = setInterval(() => setCursor((c) => {
      if (c >= today) { setPlaying(false); return today; }
      return Math.min(today, c + (autoplay() ? 0.18 : 1));
    }), 100);
    return () => clearInterval(id);
  }, [playing, today]);

  const choose = (id: string, scroll = false) => {
    const m = missions.find((x) => x.id === id);
    if (!m) return;
    setMode("history");
    setSelected(id);
    setPin(null);
    if (m.outcome === "planned") setCursor(END);
    else if (yearOf(m.date) > cursor) setCursor(today);
    // A jump to something the filters hide should still show it.
    if (!filtered.includes(m)) { setOff([]); setType(""); setOutcome(""); setCommercial(false); setQuery(""); }
    if (m.lat !== undefined) globe.current?.flyTo(m.lat, m.lon!);
    if (scroll) top.current?.scrollIntoView({ behavior: "smooth" });
  };

  // ---- live orbiters ----
  const orb = useAsync(() => (mode === "now" ? cached("/api/atlas/orbiters") : Promise.resolve(null)), [mode]);
  const craft: Craft[] = orb.data?.craft ?? [];
  const clock = useRef(Date.now() / 1000);
  const [speed, setSpeed] = useState(1);
  const [far, setFar] = useState<{ n: number; one?: Mission }>({ n: 0 });
  const speedRef = useRef(speed);
  speedRef.current = speed;
  const [, setTick] = useState(0);
  useEffect(() => {
    if (mode !== "now") return;
    let last = performance.now(), n = 0;
    const id = setInterval(() => {
      const t = performance.now();
      clock.current += ((t - last) / 1000) * speedRef.current;
      last = t;
      if (++n % 5 === 0) setTick((x) => x + 1);
    }, 50);
    return () => clearInterval(id);
  }, [mode]);
  const enter = (m: "history" | "now") => {
    setMode(m);
    setPlaying(false);
    if (m === "now") { clock.current = Date.now() / 1000; setSpeed(1); globe.current?.home(5.2); } else globe.current?.home();
  };

  // The slider picks whole years (shown to their end), and anything later is put away.
  const scrub = (v: number) => {
    setPlaying(false);
    const c = Math.abs(v - today) < 0.25 ? today : Math.floor(v) === Math.floor(today) ? (v > today ? Math.floor(v) + 0.999 : today) : Math.floor(v) + 0.999;
    setCursor(c);
    if (current && yearOf(current.date) > c) { setSelected(undefined); globe.current?.home(); }
    setPin(null);
  };

  const counts = useMemo(() => {
    const flown = shown.filter((m) => m.outcome !== "planned");
    return { all: flown.length, crew: flown.filter((m) => m.type === "crewed landing").length, soft: flown.filter((m) => ["landing", "rover", "crewed landing"].includes(m.type)).length };
  }, [shown]);
  const latest = [...shown].reverse().find((m) => yearOf(m.date) <= cursor);
  const density = useMemo(() => Array.from({ length: END - START }, (_, i) => filtered.filter((m) => Number(m.date.slice(0, 4)) === START + i)), [filtered]);
  const peak = Math.max(1, ...density.map((d) => d.length));

  if (!data) return <Status loading={loading} error={error} label="Loading the atlas…" />;

  const status = data.status;
  const all = [...missions, ...discoveries];
  const summaryCount = `${all.filter((x) => x.check === "checked").length} of ${all.length} mission and discovery records fully checked, ${all.filter((x) => x.check === "partial").length} partly`;
  const rover = (r: any) => (
    <article key={r.name}>
      <span className={`at-state ${r.state}`}>{r.state === "defunct" ? "defunct" : "status uncertain"}</span>
      <h4>{r.name}</h4><p>{r.note}</p>
      <Checked of={r} />
      <div><button onClick={() => choose(r.mission, true)}>Show on globe</button><a href={r.source} target="_blank" rel="noreferrer">source</a></div>
    </article>
  );
  return (
    <div className="at" ref={top}>
      <div className="at-bar">
        <div className="at-seg" role="tablist">
          <button role="tab" aria-selected={mode === "history"} className={mode === "history" ? "on" : ""} onClick={() => enter("history")}>History</button>
          <button role="tab" aria-selected={mode === "now"} className={mode === "now" ? "on" : ""} onClick={() => enter("now")}>Right now</button>
        </div>
        <div className="at-jumps">{JUMPS.map(([id, label]) => <button key={id} onClick={() => choose(id)}>{label}</button>)}
          <button onClick={() => { setMode("history"); setSelected(undefined); setPin({ lat: -89.9, lon: 0, label: "South pole" }); globe.current?.flyTo(-86, 0, 1.45); }}>South pole</button>
        </div>
      </div>

      <div className="at-main">
        <div className="at-left">
          <div className="at-globe">
            <AtlasGlobe ref={globe} missions={marks} selected={selected} onSelect={choose} pin={mode === "history" ? pin : null} craft={mode === "now" ? craft : null} clock={clock} onFar={(n, one) => setFar({ n, one })} />
            {mode === "history" && far.n > 0 && far.one && !current && <button className="at-far" onClick={() => globe.current?.flyTo(far.one!.lat!, far.one!.lon!, 4.1)}>{far.n} more on the other side · turn</button>}
            <div className="at-zoom">
              <button onClick={() => globe.current?.zoom(0.55)} aria-label="Zoom in">+</button>
              <button onClick={() => globe.current?.zoom(1.8)} aria-label="Zoom out">−</button>
              <button onClick={() => { setSelected(undefined); setPin(null); globe.current?.home(mode === "now" ? 5.2 : undefined); }} aria-label="Whole Moon">◯</button>
              {mode === "now" && <button onClick={() => globe.current?.home(28)} title="Zoom out to the high orbits">wide</button>}
            </div>
            {mode === "history" && <div className="at-key">
              <span><b className="k k-crew" />crewed</span><span><b className="k k-land" />lander</span><span><b className="k k-rover" />rover</span><span><b className="k k-hit" />impact</span><span><b className="k k-fail" />failed</span><span><b className="k k-plan" />planned</span>
            </div>}
          </div>

          {mode === "history" ? (
            <div className="at-time">
              <div className="at-time-head">
                <button className="at-play" onClick={() => { if (!playing && cursor >= today - 0.05) setCursor(START); setPlaying(!playing); }}>{playing ? "Pause" : "Play history"}</button>
                <b>{cursor > today + 0.01 ? `Planned, to ${Math.min(Math.floor(cursor), 2030)}` : Math.abs(cursor - today) < 0.01 ? "All to today" : `To end of ${Math.floor(cursor)}`}</b>
                <span className="at-latest">{latest && <button onClick={() => choose(latest.id)}>Latest event: {niceDate(latest.date)} · {latest.name}</button>}</span>
                {Math.abs(cursor - today) > 0.01 && <button onClick={() => { setPlaying(false); setCursor(today); }}>Today</button>}
              </div>
              <div className="at-strip" aria-hidden="true">
                {density.map((d, i) => <div key={i} className={START + i <= cursor ? "" : "future"}>
                  {d.map((m) => <i key={m.id} style={{ height: `${100 / peak}%`, background: m.outcome === "planned" ? "transparent" : colorOf(m.country), borderColor: colorOf(m.country) }} className={m.outcome === "planned" ? "plan" : ""} />)}
                </div>)}
                <span className="at-today" style={{ left: `${((today - START) / (END - START)) * 100}%` }} />
              </div>
              <input type="range" min={START} max={END} step={0.05} value={cursor} aria-label="Timeline year"
                onChange={(e) => scrub(Number(e.target.value))} />
              <div className="at-years">{[1959, 1970, 1980, 1990, 2000, 2010, 2020, 2030].map((y) => <span key={y} style={{ left: `${((y - START) / (END - START)) * 100}%` }}>{y}</span>)}</div>
            </div>
          ) : (
            <div className="at-time">
              <div className="at-time-head">
                <b className="mono at-clock">{new Date(clock.current * 1000).toISOString().slice(0, 19).replace("T", " ")} UTC</b>
                <div className="at-seg">{SPEEDS.map((s) => <button key={s} className={speed === s ? "on" : ""} onClick={() => setSpeed(s)}>{s === 1 ? "real time" : `${s}×`}</button>)}
                  <button className={speed === 0 ? "on" : ""} onClick={() => setSpeed(0)}>pause</button></div>
                <button onClick={() => { clock.current = Date.now() / 1000; setSpeed(1); }}>Jump to now</button>
                {Math.abs(clock.current - Date.now() / 1000) > 30 && <span className="at-sim" role="status">simulated {offset(clock.current - Date.now() / 1000)}</span>}
              </div>
              <p className="muted">View is fixed to the Moon, so orbits drift as it turns beneath them. Trails show roughly the last revolution. Positions: NASA/JPL Horizons
                {orb.data?.retrieved_unix ? `, retrieved ${ago(new Date(orb.data.retrieved_unix * 1000).toISOString())}` : ""}{orb.data && orb.data.origin !== "live" ? ` (stored ${orb.data.origin} copy)` : ""}; later times are JPL predictions. Between 6-minute samples positions are interpolated (within about 2 km of JPL for the low orbiters in a spot check); our Moon-orientation model keeps only the main libration terms.</p>
            </div>
          )}
        </div>

        <aside className="at-side">
          {mode === "history" ? <>
            {current ? <Card m={current} found={discoveries.filter((d) => d.mission === current.id)} close={() => setSelected(undefined)} fly={() => current.lat !== undefined && globe.current?.flyTo(current.lat, current.lon!, 1.12)} />
              : <div className="at-intro">
                <div><b>{counts.all}</b><span>events shown</span></div><div><b>{counts.soft}</b><span>landings</span></div><div><b>{counts.crew}</b><span>with people</span></div>
                <p>Pick a marker, or a mission below. Scroll or use + to zoom to a landing site.</p>
              </div>}
            <div className="at-filters">
              <input type="search" placeholder="Search mission, site, year" value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search missions" />
              <div className="at-chips">{GROUPS.map(([g, c]) => (
                <button key={g} aria-pressed={!off.includes(g)} className={off.includes(g) ? "off" : ""} onClick={() => setOff(off.includes(g) ? off.filter((x) => x !== g) : [...off, g])}>
                  <i style={{ background: c }} />{g}</button>))}</div>
              <div className="row">
                <select value={type} onChange={(e) => setType(e.target.value)} aria-label="Mission type"><option value="">All types</option>{TYPES.map((t) => <option key={t}>{t}</option>)}</select>
                <select value={outcome} onChange={(e) => setOutcome(e.target.value)} aria-label="Outcome"><option value="">All outcomes</option>{OUTCOMES.map((t) => <option key={t}>{t}</option>)}</select>
                <label><input type="checkbox" checked={commercial} onChange={(e) => setCommercial(e.target.checked)} /> commercial</label>
              </div>
            </div>
            <ol className="at-list">
              {[...shown].reverse().map((m) => (
                <li key={m.id}><button className={m.id === selected ? "on" : ""} onClick={() => choose(m.id)}>
                  <i style={{ background: colorOf(m.country) }} />
                  <span>{m.name}<small>{niceDate(m.date)} · {m.type}</small></span>
                  {m.outcome !== "success" && <em className={`o-${m.outcome}`}>{m.outcome}</em>}
                </button></li>
              ))}
              {!shown.length && <li className="muted">Nothing matches these filters at this date.</li>}
            </ol>
          </> : <>
            <h3 className="at-h">Around the Moon</h3>
            <Status loading={orb.loading} error={orb.error} label="Asking JPL for positions…" />
            <ul className="at-orbiters">{craft.map((c) => {
              const p = c.track ? at(c.track, clock.current) : null;
              return <li key={c.id} style={{ borderColor: c.color }}>
                <div><b>{c.name}</b><span className={`at-method ${c.method === "ephemeris" ? "real" : ""}`}>{c.method === "ephemeris" ? "JPL ephemeris" : c.method === "approximate" ? "approximate" : "not drawn"}</span></div>
                {c.method === "ephemeris" && <div className="mono">{p ? `${Math.round(Math.hypot(...p) - 1737.4).toLocaleString()} km above the surface` : "no data for this time"}</div>}
                <p>{c.note} <a href={c.source} target="_blank" rel="noreferrer">source</a></p>
              </li>;
            })}</ul>
            <p className="muted">Whether each craft is still operating has not been independently re-verified. List compiled {status.as_of}. Small or unannounced spacecraft may be missing.</p>
          </>}
        </aside>
      </div>

      <section className="at-section">
        <h2>Rovers: what is actually working</h2>
        <p className="at-verdict">{status.rovers_summary} <span>As of {status.as_of}. The hardware is all still up there.</span></p>
        <div className="at-rovers">{status.rovers.filter((r: any) => r.state !== "defunct").map(rover)}</div>
        <details className="at-more"><summary>Show the {status.rovers.filter((r: any) => r.state === "defunct").length} defunct rovers</summary>
          <div className="at-rovers">{status.rovers.filter((r: any) => r.state === "defunct").map(rover)}</div>
        </details>
      </section>

      <section className="at-section">
        <h2>The record in numbers</h2>
        <AtlasCharts missions={missions} />
      </section>
      <section className="at-section">
        <h2>What we learned there</h2>
        <ol className="at-finds">{discoveries.map((d) => (
          <li key={d.title}>
            <time>{d.year}</time>
            <div><h4>{d.title}</h4><p>{d.text}</p>
              <Checked of={d} />
              <div>{(d.mission || d.lat !== undefined) && <button onClick={() => {
                if (d.lat !== undefined) { setMode("history"); setSelected(undefined); setPin({ lat: d.lat, lon: d.lon!, label: d.site! }); globe.current?.flyTo(d.lat, d.lon!); top.current?.scrollIntoView({ behavior: "smooth" }); }
                else choose(d.mission, true);
              }}>{d.site ?? missions.find((m) => m.id === d.mission)?.name}</button>}
                <a href={d.source} target="_blank" rel="noreferrer">source</a></div>
            </div>
          </li>))}</ol>
      </section>

      <p className="muted">Surface map: NASA's Scientific Visualization Studio, CGI Moon Kit (LRO camera data). It resolves features down to about 1.3 km, so landing hardware itself is not visible. Closer in, imagery comes from NASA Moon Trek (LRO wide-angle camera) when you are online. Every entry links its source, and carries a label saying whether its text was compared with that source ({summaryCount}). The comparison was made on {data.verified} by an AI assistant, not a subject expert. Coordinates marked approximate are uncertain.</p>
    </div>
  );
}

const CHECKS = { checked: ["yes", "source-checked"], partial: ["part", "partly source-checked"] } as const;
function Checked({ of }: { of: { check?: "checked" | "partial" } }) {
  const [cls, text] = of.check ? CHECKS[of.check] : ["no", "not yet verified"];
  return <span className={`at-check ${cls}`}>{text}</span>;
}

const offset = (s: number) => {
  const a = Math.abs(s), v = a < 5400 ? `${Math.round(a / 60)} min` : a < 172800 ? `${Math.round(a / 3600)} h` : `${Math.round(a / 86400)} days`;
  return `${s > 0 ? "+" : "−"}${v} from now`;
};

function Card({ m, found, close, fly }: { m: Mission; found: Discovery[]; close: () => void; fly: () => void }) {
  const host = new URL(m.source).hostname.replace(/^(www|en)\./, "");
  return (
    <article className="at-card" style={{ borderTopColor: colorOf(m.country) }}>
      <button className="at-close" onClick={close} aria-label="Close details">×</button>
      <span className={`at-badge o-${m.outcome}`}>{m.outcome}</span> <Checked of={m} />
      <h2>{m.name}</h2>
      <p className="at-sub">{niceDate(m.date)} · {m.agency}, {m.country}{m.commercial ? " · commercial" : ""}</p>
      <p>{m.summary}</p>
      {m.disputed && <p className="at-disputed"><b>Disputed:</b> {m.disputed}</p>}
      {m.checked_note && <p className="muted">Checked against the source: {m.checked_note}</p>}
      <dl>
        <dt>Type</dt><dd>{m.type}</dd>
        {m.site && <><dt>Site</dt><dd>{m.site}</dd></>}
        <dt>Coordinates</dt><dd>{m.lat !== undefined ? `${coords(m.lat, m.lon!)}${m.approx ? " (approximate)" : ""}` : m.outcome === "planned" ? "not plotted" : "no surface location"}</dd>
      </dl>
      {found.map((d) => <p key={d.title} className="at-found"><b>Found:</b> {d.title}</p>)}
      <div className="row">
        {m.lat !== undefined && <button onClick={fly}>Zoom closer</button>}
        <a href={m.source} target="_blank" rel="noreferrer">Source: {host}</a>
      </div>
    </article>
  );
}
