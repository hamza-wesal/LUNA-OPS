import { ReactNode, useEffect, useState } from "react";
import { ago, csv, download, fmt, get, shortUtc } from "../api";
import { Metric, Panel, Plot, SERIES, Status, Table } from "../components/ui";
import "./livefeeds.css";

type Feed = { state: "live" | "stored" | "unavailable"; retrieved_utc: string | null; error: string | null; data: any; source: { name: string; url: string } };
type Hook = { feed?: Feed; error?: string; reload: () => void };

/** Poll one feed. Each panel has its own, so one failure never affects another. */
function useFeed(name: string, everyS: number): Hook {
  const [s, set] = useState<{ feed?: Feed; error?: string }>({});
  const [n, setN] = useState(0);
  useEffect(() => {
    let live = true;
    const load = () => get(`/api/feeds/${name}`)
      .then((feed) => live && set({ feed }))
      .catch((e) => live && set((p) => ({ feed: p.feed && { ...p.feed, state: "stored" }, error: e.message })));
    load();
    const id = setInterval(() => { if (!document.hidden) load(); }, everyS * 1000);
    return () => { live = false; clearInterval(id); };
  }, [name, everyS, n]);
  return { ...s, reload: () => setN((x) => x + 1) };
}

function useNow() {
  const [now, setNow] = useState(Date.now());
  useEffect(() => { const id = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(id); }, []);
  return now;
}

const safe = (u?: string | null) => (u && /^https?:\/\//i.test(u) ? u : undefined);
const Ext = ({ href, children }: { href?: string | null; children: ReactNode }) =>
  safe(href) ? <a href={safe(href)} target="_blank" rel="noopener noreferrer">{children}</a> : <>{children}</>;
/** External text must not turn into a spreadsheet formula. */
const cell = (v: unknown) => (typeof v === "string" && /^[=+\-@\t\r]/.test(v) ? `'${v}` : v);
const save = (name: string, head: string[], rows: unknown[][]) => download(`${name}.csv`, csv(head, rows.map((r) => r.map(cell))));
const day = (s: string) => s.slice(0, 16).replace("T", " ");

function FeedPanel({ id, title, hook, csvOut, tools, className, children }: {
  id: string; title: string; hook: Hook; csvOut?: (d: any) => [string[], unknown[][]]; tools?: ReactNode; className?: string; children: (d: any) => ReactNode;
}) {
  const { feed, error } = hook;
  const state = feed?.state;
  const computed = id === "moon";
  return (
    <div id={`lf-${id}`} className={`lf-cell ${className ?? ""}`}>
      <Panel title={title} extra={<>
        {tools}
        {csvOut && feed?.data && <button onClick={() => save(`luna-ops-${id}`, ...csvOut(feed.data))} aria-label={`Export ${title} as CSV`}>CSV</button>}
        {state && <span className={`chip ${state === "live" ? "good" : state === "stored" ? "warn" : "bad"}`}>{computed ? "computed" : state}</span>}
      </>}>
        {!feed && <Status loading={!error} error={error} label="Fetching…" />}
        {feed && (feed.data ? children(feed.data) : (
          <div className="note warn lf-down" title={feed.error ?? undefined}>Needs a connection; no copy is shipped with the app. <button onClick={hook.reload}>Retry</button></div>
        ))}
        {feed && <footer className="lf-src">
          Source: <Ext href={feed.source.url}>{feed.source.name}</Ext>
          {!computed && <> · fetched {ago(feed.retrieved_utc)}</>}
          {state === "stored" && feed.error && <span title={feed.error}> · showing a stored copy</span>}
        </footer>}
      </Panel>
    </div>
  );
}

function countdown(ms: number) {
  const s = Math.floor(Math.abs(ms) / 1000), p = (n: number) => String(n).padStart(2, "0");
  const d = Math.floor(s / 86400);
  return `${ms >= 0 ? "T−" : "T+"} ${d ? `${d}d ` : ""}${p(Math.floor(s / 3600) % 24)}:${p(Math.floor(s / 60) % 60)}:${p(s % 60)}`;
}

function Launches() {
  const hook = useFeed("launches", 900);
  const [tab, setTab] = useState<"upcoming" | "recent">("upcoming");
  const [sel, setSel] = useState(0);
  const now = useNow();
  return (
    <FeedPanel id="launches" title="Launches" hook={hook} className="lf-wide"
      tools={(["upcoming", "recent"] as const).map((t) => <button key={t} className={tab === t ? "on" : ""} aria-pressed={tab === t} onClick={() => { setTab(t); setSel(0); }}>{t}</button>)}
      csvOut={(d) => [["set", "name", "net_utc", "precision", "status", "provider", "pad", "location", "orbit"],
        ["upcoming", "recent"].flatMap((k) => d[k].map((l: any) => [k, l.name, l.net_utc, l.precision, l.status, l.provider, l.pad, l.location, l.orbit]))]}>
      {(d) => {
        const list: any[] = tab === "upcoming" ? d.upcoming.filter((l: any) => Date.parse(l.net_utc) > now - 3600e3) : d.recent;
        if (!list.length) return <div className="note">No {tab} launches in this copy of the data.</div>;
        const l = list[Math.min(sel, list.length - 1)];
        const counts: Record<string, number> = {};
        [...d.upcoming, ...d.recent].forEach((x: any) => { counts[x.provider] = (counts[x.provider] ?? 0) + 1; });
        const top = Object.entries(counts).sort((a, b) => b[1] - a[1]).slice(0, 7).reverse();
        return <>
          <div className="lf-hero">
            <div>
              <div className="lf-kicker">{l.provider} · {l.status}</div>
              <h4>{l.name}</h4>
              <div className="muted">{l.pad}, {l.location}</div>
              <div className="muted">{shortUtc(l.net_utc)}{l.precision && ` (precision: ${l.precision.toLowerCase()})`}</div>
              {l.description && <p>{l.description}</p>}
              {l.video && <Ext href={l.video}>Watch webcast</Ext>}
            </div>
            <div className="lf-clock" role="timer">{countdown(Date.parse(l.net_utc) - now)}</div>
          </div>
          <div className="lf-two">
            <Table max={260} cols={["Launch", "Date (UTC)", "Status"]} selected={sel} onRow={setSel}
              rows={list.map((x) => [x.name, day(x.net_utc), x.status])} />
            <div><div className="muted">Launches in this list, by provider (upcoming and recent)</div>
              <Plot height={230} data={[{ type: "bar", orientation: "h", x: top.map((t) => t[1]), y: top.map((t) => (t[0].length > 22 ? t[0].slice(0, 21) + "…" : t[0])), marker: { color: SERIES[0] } }]} /></div>
          </div>
        </>;
      }}
    </FeedPanel>
  );
}

function Iss() {
  const hook = useFeed("iss", 15);
  const [trail, setTrail] = useState<any[]>([]);
  const d = hook.feed?.data;
  useEffect(() => {
    if (d) setTrail((t) => (t.at(-1)?.time_utc === d.time_utc ? t : [...t, d].slice(-400)));
  }, [d?.time_utc]); // eslint-disable-line
  return (
    <FeedPanel id="iss" title="ISS position" hook={hook}
      csvOut={() => [["time_utc", "lat_deg", "lon_deg", "alt_km", "speed_kmh"], trail.map((p) => [p.time_utc, p.lat, p.lon, p.alt_km, p.speed_kmh])]}>
      {(p) => <>
        <div className="metrics two">
          <Metric label="Latitude" value={fmt(p.lat, 2)} unit="°" /><Metric label="Longitude" value={fmt(p.lon, 2)} unit="°" />
          <Metric label="Altitude" value={fmt(p.alt_km, 0)} unit="km" /><Metric label="Speed" value={fmt(p.speed_kmh, 0)} unit="km/h" />
        </div>
        <Plot height={190} data={[
          { x: trail.map((q) => q.lon), y: trail.map((q) => q.lat), mode: "markers", name: "track", marker: { size: 3, color: SERIES[0] } },
          { x: [p.lon], y: [p.lat], mode: "markers", name: "now", marker: { size: 11, color: SERIES[1], symbol: "diamond" } },
        ]} layout={{ showlegend: false, xaxis: { range: [-180, 180], dtick: 60, title: "longitude" }, yaxis: { range: [-90, 90], dtick: 30 } }} />
        <div className="muted">Position at {shortUtc(p.time_utc)} ({p.visibility}). The track builds up while this page is open.</div>
      </>}
    </FeedPanel>
  );
}

function People() {
  const hook = useFeed("people", 3600);
  return (
    <FeedPanel id="people" title="People in space" hook={hook}
      csvOut={(d) => [["name", "country", "agency", "role", "spacecraft", "station", "launched_utc"],
        d.people.map((p: any) => [p.name, p.country, p.agency, p.role, p.craft, p.station, p.launched_utc])]}>
      {(d) => <>
        <div className="metrics three">
          <Metric label="In space" value={d.people.length} />
          <Metric label="On the ISS" value={d.people.filter((p: any) => p.station === "ISS").length} />
          <Metric label="Elsewhere" value={d.people.filter((p: any) => p.station !== "ISS").length} />
        </div>
        <Table max={245} cols={["Name", "Agency", "Spacecraft", "Days"]} rows={d.people.map((p: any) => [
          <Ext href={p.url}>{p.name}</Ext>, p.agency, p.craft,
          p.launched_utc ? Math.floor((Date.now() - Date.parse(p.launched_utc)) / 864e5) : "—"])} />
        <div className="muted">Community-maintained list; it can lag behind crew changes.</div>
      </>}
    </FeedPanel>
  );
}

const RANGES = [["6 h", 0.25], ["24 h", 1], ["3 d", 3], ["7 d", 7]] as const;
function Solar() {
  const hook = useFeed("solar", 600);
  const [days, setDays] = useState(7);
  return (
    <FeedPanel id="solar" title="Space weather history" hook={hook} className="lf-wide"
      tools={RANGES.map(([l, v]) => <button key={l} className={days === v ? "on" : ""} aria-pressed={days === v} onClick={() => setDays(v)}>{l}</button>)}
      csvOut={(d) => [["series", "time_utc", "value_1", "value_2"], [
        ...d.kp.map((r: any) => ["kp", ...r]), ...d.wind.map((r: any) => ["wind_speed_kms_density_cm3", ...r]),
        ...d.mag.map((r: any) => ["imf_bt_bz_nt", ...r]), ...d.xray.map((r: any) => ["xray_0.1-0.8nm_wm2", ...r])]]}>
      {(d) => {
        // The window ends at the newest sample, so a stored copy still draws.
        const end = Math.max(...[d.kp, d.wind, d.xray].map((s) => Date.parse(s.at(-1)[0])));
        const cut = (rows: any[]) => rows.filter((r) => Date.parse(r[0]) >= end - days * 864e5);
        const line = (rows: any[], i: number, name: string, color: string) => ({ x: rows.map((r) => r[0]), y: rows.map((r) => r[i]), name, mode: "lines", line: { color, width: 1.5 } });
        const kp = cut(d.kp), wind = cut(d.wind), mag = cut(d.mag), xray = cut(d.xray);
        return <>
          <div className="metrics three">
            <Metric label="Latest Kp" value={fmt(d.kp.at(-1)[1], 1)} tone={d.kp.at(-1)[1] >= 5 ? "bad" : d.kp.at(-1)[1] >= 4 ? "warn" : "good"} />
            <Metric label="Solar wind" value={fmt(d.wind.at(-1)[1], 0)} unit="km/s" />
            <Metric label="IMF Bz" value={fmt(d.mag.at(-1)[2], 1)} unit="nT" />
          </div>
          <div className="lf-two">
            <div><b>Planetary K index</b><Plot height={200} data={[{ type: "bar", x: kp.map((r) => r[0]), y: kp.map((r) => r[1]), marker: { color: kp.map((r) => (r[1] >= 5 ? "#e06a5f" : r[1] >= 4 ? "#e0a84e" : "#55c08c")) } }]} layout={{ yaxis: { range: [0, 9] } }} /></div>
            <div><b>X-ray flux, 0.1–0.8 nm (W/m²), up to 3 days</b><Plot height={200} data={[line(xray, 1, "X-ray", SERIES[1])]}
              layout={{ yaxis: { type: "log", exponentformat: "power" }, shapes: [["M", 1e-5], ["X", 1e-4]].map(([, y]) => ({ type: "line", xref: "paper", x0: 0, x1: 1, y0: y, y1: y, line: { dash: "dot", width: 1, color: "#e06a5f" } })) }} /></div>
            <div><b>Solar wind speed (km/s), up to 24 h</b><Plot height={200} data={[line(wind, 1, "speed", SERIES[0])]} /></div>
            <div><b>Interplanetary magnetic field (nT), up to 24 h</b><Plot height={200} data={[line(mag, 1, "Bt", SERIES[0]), line(mag, 2, "Bz", SERIES[1])]} /></div>
          </div>
          <div className="muted">Dotted lines mark M-class and X-class flare levels. Sustained negative Bz favours geomagnetic activity.</div>
        </>;
      }}
    </FeedPanel>
  );
}

function Neo() {
  const hook = useFeed("neo", 3600);
  const [maxLd, setMax] = useState(20);
  return (
    <FeedPanel id="neo" title="Near-Earth object close approaches (next 60 days)" hook={hook} className="lf-wide"
      tools={<label className="lf-range">within {maxLd} LD <input type="range" min={1} max={20} value={maxLd} onChange={(e) => setMax(+e.target.value)} /></label>}
      csvOut={(d) => [["object", "time_utc", "distance_ld", "distance_km", "speed_kms", "H_mag", "est_diameter_m"],
        d.approaches.map((a: any) => [a.name, a.time_utc, a.dist_ld, a.dist_km, a.v_kms, a.h, a.size_m])]}>
      {(d) => {
        const list = d.approaches.filter((a: any) => a.dist_ld <= maxLd);
        return <>
          <div className="lf-two">
            <Plot height={270} data={[{
              x: list.map((a: any) => a.time_utc), y: list.map((a: any) => a.dist_ld), mode: "markers", text: list.map((a: any) => `${a.name}<br>~${fmt(a.size_m, 0)} m, ${fmt(a.v_kms, 1)} km/s`),
              hovertemplate: "%{text}<br>%{y:.2f} LD<extra></extra>",
              marker: { size: list.map((a: any) => Math.min(26, 6 + Math.sqrt(a.size_m ?? 0) / 1.5)), color: list.map((a: any) => a.v_kms), colorscale: "Viridis", showscale: true, colorbar: { title: { text: "km/s" }, thickness: 8 } },
            }]} layout={{ yaxis: { title: "miss distance (lunar distances)", rangemode: "tozero" } }} />
            <Table max={270} cols={["Object", "Date (UTC)", "LD", "~Size m"]} rows={list.map((a: any) => [a.name, day(a.time_utc), fmt(a.dist_ld, 2), fmt(a.size_m, 0)])} />
          </div>
          <div className="muted">1 LD = 384,400 km. Size is estimated from brightness assuming albedo 0.14 and may be off by a factor of two.</div>
        </>;
      }}
    </FeedPanel>
  );
}

function Moon() {
  const hook = useFeed("moon", 600);
  return (
    <FeedPanel id="moon" title="Moon phase" hook={hook}
      csvOut={(d) => [["time_utc", "illuminated_fraction", "distance_km"], d.series]}>
      {(m) => {
        // Lit region: a half circle on the sunward limb plus the elliptical terminator.
        const k = Math.cos((m.phase_deg * Math.PI) / 180), waxing = m.phase_deg < 180;
        const path = `M0,-48 A48,48 0 0 ${waxing ? 1 : 0} 0,48 A${Math.abs(k) * 48},48 0 0 ${(k > 0) === waxing ? 0 : 1} 0,-48Z`;
        return <>
          <div className="lf-moon">
            <svg viewBox="-50 -50 100 100" role="img" aria-label={`${m.phase_name}, ${Math.round(m.illuminated * 100)}% illuminated`}>
              <circle r="48" fill="#1c2534" /><path d={path} fill="#dfe3e8" />
            </svg>
            <div><h4>{m.phase_name}</h4><div>{fmt(m.illuminated * 100, 1)}% illuminated</div><div className="muted">{fmt(m.distance_km, 0)} km from Earth</div></div>
          </div>
          <table className="kv"><tbody>{m.next.map((n: any) => <tr key={n.time_utc}><td>{n.name}</td><td>{shortUtc(n.time_utc)}</td></tr>)}</tbody></table>
          <Plot height={150} data={[{ x: m.series.map((r: any) => r[0]), y: m.series.map((r: any) => r[1] * 100), mode: "lines", line: { color: SERIES[0] } }]}
            layout={{ yaxis: { title: "% lit", range: [0, 100] }, shapes: [{ type: "line", yref: "paper", y0: 0, y1: 1, x0: m.time_utc, x1: m.time_utc, line: { color: SERIES[1], dash: "dot" } }] }} />
          <div className="muted">Northern-hemisphere view.</div>
        </>;
      }}
    </FeedPanel>
  );
}

function Dsn() {
  const hook = useFeed("dsn", 30);
  const rate = (b: number) => (!b ? "carrier" : b >= 1e6 ? `${fmt(b / 1e6, 1)} Mb/s` : b >= 1e3 ? `${fmt(b / 1e3, 1)} kb/s` : `${fmt(b, 0)} b/s`);
  const light = (s: number | null) => (!s ? "—" : s / 2 < 120 ? `${fmt(s / 2, 1)} s` : s / 2 < 7200 ? `${fmt(s / 120, 1)} min` : `${fmt(s / 7200, 1)} h`);
  return (
    <FeedPanel id="dsn" title="Deep Space Network now" hook={hook} className="lf-wide"
      csvOut={(d) => [["station", "dish", "spacecraft", "uplink", "downlink", "down_bps", "range_km", "round_trip_light_s", "elevation_deg", "activity"],
        d.links.map((l: any) => [l.station, l.dish, l.spacecraft, l.up, l.down, l.down_bps, l.range_km, l.rtlt_s, l.elevation_deg, l.activity])]}>
      {(d) => {
        const far = new Map<string, number>();
        d.links.forEach((l: any) => l.rtlt_s && far.set(l.spacecraft, l.rtlt_s / 2));
        const pts = [...far].sort((a, b) => b[1] - a[1]);
        return d.links.length ? <div className="lf-two">
          <Table max={280} cols={["Spacecraft", "Dish", "Link", "Downlink", "One-way light"]} rows={d.links.map((l: any) => [
            <b>{l.spacecraft}</b>, `${l.station} ${l.dish}`, [l.up && `↑${l.up_band}`, l.down && `↓${l.down_band}`].filter(Boolean).join(" ") || "idle",
            l.down ? rate(l.down_bps) : "—", light(l.rtlt_s)])} />
          <div><div className="muted">One-way light time, seconds (log scale)</div>
            <Plot height={250} data={[{ type: "scatter", mode: "markers", x: pts.map((p) => p[1]), y: pts.map((p) => p[0]), marker: { size: 10, color: SERIES[0] } }]} layout={{ xaxis: { type: "log" }, yaxis: { type: "category" } }} /></div>
        </div> : <div className="note">No spacecraft contacts reported right now ({d.dishes} dishes listed).</div>;
      }}
    </FeedPanel>
  );
}

function News() {
  const hook = useFeed("news", 900);
  const [q, setQ] = useState("");
  return (
    <FeedPanel id="news" title="Spaceflight news" hook={hook} className="lf-wide"
      tools={<input type="search" className="lf-search" placeholder="Filter…" aria-label="Filter news" value={q} onChange={(e) => setQ(e.target.value)} />}
      csvOut={(d) => [["published_utc", "site", "title", "url"], d.articles.map((a: any) => [a.published_utc, a.site, a.title, a.url])]}>
      {(d) => {
        const list = d.articles.filter((a: any) => `${a.title} ${a.site} ${a.summary}`.toLowerCase().includes(q.toLowerCase()));
        return list.length ? <ul className="lf-news">{list.map((a: any, i: number) => <li key={i}>
          <Ext href={a.url}>{a.title}</Ext>
          <div className="muted">{a.site} · {ago(a.published_utc)}</div>
          <p>{a.summary}</p>
        </li>)}</ul> : <div className="note">No articles match.</div>;
      }}
    </FeedPanel>
  );
}

export default function LiveFeeds() {
  return (
    <div className="lf">
      <div className="lf-head">
        <div className="row" role="group" aria-label="Sections">{[["launches", "Launches"], ["solar", "Space weather"], ["iss", "ISS"], ["moon", "Moon"], ["neo", "Asteroids"], ["dsn", "Deep space"], ["news", "News"]].map(([id, label]) =>
          <button key={id} onClick={() => document.getElementById(`lf-${id}`)?.scrollIntoView({ behavior: "smooth" })}>{label}</button>)}</div>
      </div>
      <div className="lf-grid">
        <Launches />
        <Solar />
        <Iss /><People /><Moon />
        <Neo />
        <Dsn />
        <News />
      </div>
    </div>
  );
}
