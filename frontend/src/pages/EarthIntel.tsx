import { useEffect, useMemo, useRef, useState } from "react";
import { cached, clearCache, get, post, useAsync, fmt, shortUtc, download, csv } from "../api";
import EarthGlobe, { Positions } from "../components/EarthGlobe";
import { Panel, Metric, Plot, Table, Status, Num, SERIES } from "../components/ui";

const TYPE_COLORS: Record<string, string> = { PAYLOAD: "#56B4E9", "ROCKET BODY": "#E69F00", DEBRIS: "#d6634f", UNKNOWN: "#8892a0" };
const REGIME_COLORS: Record<string, string> = { LEO: "#56B4E9", MEO: "#00b383", GEO: "#F0E442", HEO: "#CC79A7", OTHER: "#8892a0" };

export default function EarthIntel() {
  const objects = useAsync(() => cached("/api/orbit/objects"), []);
  const config = useAsync(() => cached("/api/config"), []);
  const [offset, setOffset] = useState(0);                 // minutes from now
  const [positions, setPositions] = useState<Positions>();
  const [posError, setPosError] = useState<string>();
  const [colorBy, setColorBy] = useState<"type" | "regime">("type");
  const [type, setType] = useState("ALL");
  const [regime, setRegime] = useState("ALL");
  const [con, setCon] = useState("ALL");
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string | null>("25544");
  const [tab, setTab] = useState("passes");
  const [station, setStation] = useState({ lat: 28.6139, lon: 77.209, alt_m: 216 });
  const [refreshing, setRefreshing] = useState(false);
  const [reload, setReload] = useState(0);
  const o = objects.data;
  const index = useMemo(() => new Map<string, number>(o?.ids.map((id: string, i: number) => [id, i]) ?? []), [o]);

  useEffect(() => { if (config.data) setStation(config.data.ground_station); }, [config.data]);

  useEffect(() => {
    let live = true;
    const load = () => {
      const q = offset ? `?t=${new Date(Date.now() + offset * 60000).toISOString().slice(0, 19)}Z` : "";
      get("/api/orbit/positions" + q).then((p) => { if (live) { setPositions(p); setPosError(undefined); } })
        .catch((e) => live && setPosError(e.message));
    };
    const first = setTimeout(load, offset ? 150 : 0);
    const id = offset ? undefined : setInterval(load, 15000);
    return () => { live = false; clearTimeout(first); if (id) clearInterval(id); };
  }, [offset, reload]);

  // In preview mode every panel uses the same instant as the dots; live mode lets the server use "now".
  const at = offset && positions ? positions.t_utc : null;
  const atQuery = at ? `?t=${encodeURIComponent(at)}` : "";
  const detail = useAsync(async () => (selected ? get(`/api/orbit/object/${selected}${atQuery}`) : null), [selected, positions?.t_utc, at]);
  const track = useAsync(async () => (selected ? get(`/api/orbit/track/${selected}${atQuery}`) : null), [selected, reload, at]);
  const [cursor, setCursor] = useState(0);                // highlighted search result
  const far = useMemo(() => {
    if (!o || !positions) return 0;
    let max = 0;
    positions.ids.forEach((id, k) => {
      const i = index.get(id);
      if (i === undefined || (type !== "ALL" && o.type[i] !== type) || (regime !== "ALL" && o.regime[i] !== regime) || (con !== "ALL" && o.constellation[i] !== con)) return;
      if (positions.alt_km[k] > max) max = positions.alt_km[k];
    });
    return max;
  }, [o, positions, type, regime, con, index]);
  // Pull the camera back (or in) so a filtered group is on screen.
  const frameAlt = type === "ALL" && regime === "ALL" && con === "ALL" ? 0 : Math.min(40000, Math.round(far / 2000) * 2000);
  const choose = (i: number) => { setSelected(o.ids[i]); setQuery(""); setCursor(0); };

  const colorOf = (id: string) => {
    const i = index.get(id);
    if (i === undefined) return "#8892a0";
    if (type !== "ALL" && o.type[i] !== type) return null;
    if (regime !== "ALL" && o.regime[i] !== regime) return null;
    if (con !== "ALL" && o.constellation[i] !== con) return null;
    return colorBy === "type" ? TYPE_COLORS[o.type[i]] : REGIME_COLORS[o.regime[i]];
  };
  const shown = useMemo(() => {
    if (!o) return 0;
    return o.ids.filter((_: string, i: number) => (type === "ALL" || o.type[i] === type) && (regime === "ALL" || o.regime[i] === regime) && (con === "ALL" || o.constellation[i] === con)).length;
  }, [o, type, regime, con]);
  const matches = useMemo(() => {
    const q = query.trim().toUpperCase();
    if (!q || !o) return [];
    const out: number[] = [];
    for (let i = 0; i < o.ids.length && out.length < 12; i++) if (o.ids[i] === q || o.name[i].toUpperCase().includes(q)) out.push(i);
    return out;
  }, [query, o]);
  const constellations = useMemo(() => [...new Set<string>((o?.constellation ?? []).filter(Boolean))].sort(), [o]);

  const refresh = async () => {
    setRefreshing(true);
    try { await post("/api/orbit/refresh"); clearCache(); setReload((r) => r + 1); }
    catch (e: any) { setPosError(e.message); }
    finally { setRefreshing(false); }
  };

  const d = detail.data;
  const colors = colorBy === "type" ? TYPE_COLORS : REGIME_COLORS;
  return (
    <>
      <div className="split wide">
        <Panel className="viewport" title={<>Orbital picture <span className="tag real">REAL ELEMENTS · SGP4</span></>}
          extra={<><span className="muted">{shown.toLocaleString()} shown</span><button onClick={refresh} disabled={refreshing}>{refreshing ? "Refreshing…" : "Refresh catalogue"}</button></>}>
          <div className="toolbar">
            <select aria-label="Colour by" value={colorBy} onChange={(e) => setColorBy(e.target.value as any)}><option value="type">Colour: object type</option><option value="regime">Colour: orbit regime</option></select>
            <select aria-label="Object type" value={type} onChange={(e) => setType(e.target.value)}><option value="ALL">All types</option>{Object.keys(TYPE_COLORS).map((t) => <option key={t}>{t}</option>)}</select>
            <select aria-label="Orbit regime" value={regime} onChange={(e) => setRegime(e.target.value)}><option value="ALL">All regimes</option>{Object.keys(REGIME_COLORS).map((t) => <option key={t}>{t}</option>)}</select>
            <select aria-label="Constellation" value={con} onChange={(e) => setCon(e.target.value)}><option value="ALL">All constellations</option>{constellations.map((t) => <option key={t}>{t}</option>)}</select>
            <div className="search">
              <input placeholder="Search name or catalogue ID" aria-label="Search satellites" value={query} onChange={(e) => { setQuery(e.target.value); setCursor(0); }}
                onKeyDown={(e) => {
                  if (e.key === "ArrowDown") { e.preventDefault(); setCursor((c) => Math.min(matches.length - 1, c + 1)); }
                  else if (e.key === "ArrowUp") { e.preventDefault(); setCursor((c) => Math.max(0, c - 1)); }
                  else if (e.key === "Enter" && matches.length) choose(matches[cursor] ?? matches[0]);
                  else if (e.key === "Escape") setQuery("");
                }} />
              {query.trim() && o && matches.length === 0 && <ul><li>No match</li></ul>}
              {matches.length > 0 && <ul role="listbox">{matches.map((i, k) => <li key={o.ids[i]} role="option" aria-selected={k === cursor} className={k === cursor ? "on" : ""} onClick={() => choose(i)}>{o.name[i]} <em>{o.ids[i]}</em></li>)}</ul>}
            </div>
          </div>
          <div className="stage-wrap tall">
            {o && <EarthGlobe positions={positions} colorOf={colorOf} colorKey={`${colorBy}|${type}|${regime}|${con}|${o.ids.length}`} live={offset === 0}
              selected={selected} track={track.data} station={station} onPick={setSelected} frameAlt={frameAlt} />}
            <div className="overlay-legend">{Object.entries(colors).map(([k, c]) => <span key={k}><i style={{ background: c }} />{k}</span>)}</div>
            <Status label="Loading the satellite catalogue…" loading={objects.loading || (!positions && !posError)} error={objects.error || posError} />
          </div>
          <div className="timebar">
            <button onClick={() => setOffset(0)} className={offset === 0 ? "on" : ""}>NOW</button>
            <input type="range" aria-label="Preview time, minutes from now" min={-180} max={1440} step={5} value={offset} onChange={(e) => setOffset(Number(e.target.value))} />
            <span className={`mono ${offset ? "preview" : ""}`}>{offset === 0 ? "now" : `PREVIEW ${offset > 0 ? "+" : ""}${offset} min`} · {shortUtc(positions?.t_utc)}</span>
          </div>
        </Panel>
        <Panel title="Satellite inspector">
          {!d && !detail.loading && <div className="note">Click a satellite or search for one.</div>}
          {!d && <Status loading={detail.loading} />}
          <Status error={detail.error} />
          {d && <>
            <h2 className="obj">{d.name}</h2>
            <p className="muted">ID {d.id} · {d.intl} · {d.type} · {d.regime}{d.constellation ? ` · ${d.constellation}` : ""}</p>
            <p>{offset ? "At the previewed time it is" : "Right now it is"} about <b>{fmt(d.state.alt_km, 0)} km</b> above the Earth, circling once every <b>{fmt(d.derived.period_min, 0)} minutes</b>.</p>
            <div className="metrics two">
              <Metric label="Altitude" value={fmt(d.state.alt_km)} unit="km" />
              <Metric label="Latitude / Longitude" value={`${fmt(d.state.lat_deg, 2)}° / ${fmt(d.state.lon_deg, 2)}°`} />
              <Metric label="Inertial speed" value={fmt(d.state.speed_inertial_kms, 3)} unit="km/s" />
              <Metric label="Earth-relative speed" value={fmt(d.state.speed_ecef_kms, 3)} unit="km/s" />
              <Metric label="Period" value={fmt(d.derived.period_min, 2)} unit="min" />
              <Metric label="Perigee × apogee" value={`${fmt(d.derived.perigee_km, 0)} × ${fmt(d.derived.apogee_km, 0)}`} unit="km" />
              <Metric label="Inclination" value={fmt(d.elements.INCLINATION, 3)} unit="°" />
              <Metric label="Eccentricity" value={fmt(d.elements.ECCENTRICITY, 6)} />
              <Metric label="RAAN / arg. perigee" value={`${fmt(d.elements.RA_OF_ASC_NODE, 2)}° / ${fmt(d.elements.ARG_OF_PERICENTER, 2)}°`} />
              <Metric label="Mean anomaly" value={fmt(d.elements.MEAN_ANOMALY, 2)} unit="°" />
              <Metric label="Mean motion" value={fmt(d.elements.MEAN_MOTION, 6)} unit="rev/d" />
              <Metric label="BSTAR" value={String(d.elements.BSTAR ?? "—")} />
            </div>
            <details><summary>Raw state vectors</summary><table className="kv mono"><tbody>
              <tr><td>r TEME (km)</td><td>{d.state.r_teme_km.map((v: number) => v.toFixed(1)).join(", ")}</td></tr>
              <tr><td>v TEME (km/s)</td><td>{d.state.v_teme_kms.map((v: number) => v.toFixed(4)).join(", ")}</td></tr>
              <tr><td>r ECEF (km)</td><td>{d.state.r_ecef_km.map((v: number) => v.toFixed(1)).join(", ")}</td></tr>
              <tr><td>v ECEF (km/s)</td><td>{d.state.v_ecef_kms.map((v: number) => v.toFixed(4)).join(", ")}</td></tr>
            </tbody></table></details>
            <div className="provenance">
              <b>Latest available public orbital data, propagated to the stated UTC time. Not GPS telemetry.</b>
              <span>Source: {d.provenance.source}</span>
              <span>Retrieved: {shortUtc(d.provenance.retrieved_utc)}</span>
              <span>Element epoch: {shortUtc(d.provenance.element_epoch)}</span>
              <span>Propagated to: {shortUtc(d.provenance.propagation_time)}</span>
              <span>Element age: {fmt(d.provenance.data_age_h)} h · Model: {d.provenance.model}</span>
            </div>
          </>}
        </Panel>
      </div>
      <div className="tabs">
        {[["passes", "Passes & Doppler"], ["population", "Population analytics"], ["traffic", "Conjunction awareness"], ["parking", "Parking-orbit report"]].map(([k, l]) =>
          <button key={k} className={tab === k ? "on" : ""} aria-pressed={tab === k} onClick={() => setTab(k)}>{l}</button>)}
      </div>
      {tab === "passes" && <Passes id={selected} name={d?.name} station={station} setStation={setStation} at={at} />}
      {tab === "population" && <Population />}
      {tab === "traffic" && <Traffic onSelect={setSelected} />}
      {tab === "parking" && <Parking />}
    </>
  );
}

function Passes({ id, name, station, setStation, at }: any) {
  const [mask, setMask] = useState(10);
  const [pick, setPick] = useState(0);
  const [mhz, setMhz] = useState("");
  const q = `lat=${station.lat}&lon=${station.lon}&alt_m=${station.alt_m}`;
  const passes = useAsync(async () => (id ? get(`/api/orbit/passes/${id}?${q}&mask=${mask}&hours=24${at ? `&t=${encodeURIComponent(at)}` : ""}`) : null), [id, q, mask, at]);
  useEffect(() => setPick(0), [id, q, mask, at]);
  const list = passes.data?.passes ?? [];
  const p = list[Math.min(pick, list.length - 1)];
  const freq = Number(mhz) > 0 ? Number(mhz) * 1e6 : null;
  const profile = useAsync(async () => (p ? get(`/api/orbit/profile/${id}?${q}&start=${encodeURIComponent(p.rise)}&end=${encodeURIComponent(p.set)}${freq ? `&freq_hz=${freq}` : ""}`) : null), [id, p?.rise, freq]);
  const pr = profile.data;
  return (
    <div className="split">
      <Panel title={`24 h pass schedule · ${name ?? "select a satellite"}${at ? " · from preview time" : ""}`}
        extra={<button disabled={!list.length || passes.loading} onClick={() => download(`passes-${id}.csv`, csv(
          ["catalogue_id", "station_lat", "station_lon", "mask_deg", "rise_utc", "culminate_utc", "set_utc", "duration_s", "max_elevation_deg", "azimuth_rise_deg", "azimuth_set_deg"],
          list.map((x: any) => [id, station.lat, station.lon, mask, x.rise, x.culminate, x.set, x.duration_s, x.max_el_deg, x.az_rise_deg, x.az_set_deg])))}>Export CSV</button>}>
        <div className="toolbar">
          <Num label="Lat °" value={station.lat} step={0.1} onChange={(v) => setStation({ ...station, lat: v })} />
          <Num label="Lon °" value={station.lon} step={0.1} onChange={(v) => setStation({ ...station, lon: v })} />
          <Num label="Alt m" value={station.alt_m} step={10} onChange={(v) => setStation({ ...station, alt_m: v })} />
          <Num label="Mask °" value={mask} min={0} max={80} onChange={setMask} />
          <span className="muted">Default is Delhi, entered manually. Device location is never read.</span>
        </div>
        <Status label="Finding passes…" loading={passes.loading} error={passes.error} />
        {passes.data && list.length === 0 && <div className="note">No passes above the mask in the next 24 h (geostationary objects are either always or never visible).</div>}
        <Table cols={["Rise", "Max elevation at", "Set", "Duration", "Max el", "Az rise → set"]} selected={pick} onRow={setPick}
          rows={list.map((x: any) => [x.in_progress ? (at ? "Already overhead" : "Overhead now") : shortUtc(x.rise), shortUtc(x.culminate).slice(11), shortUtc(x.set).slice(11), `${fmt(x.duration_s / 60)} min`, `${fmt(x.max_el_deg)}°`, `${fmt(x.az_rise_deg, 0)}° → ${fmt(x.az_set_deg, 0)}°`])} />
      </Panel>
      <Panel title="Selected pass: elevation, range and Doppler">
        <div className="toolbar">
          <label className="field"><span>Frequency (MHz), illustrative</span><input inputMode="decimal" value={mhz} placeholder="e.g. 437" onChange={(e) => setMhz(e.target.value)} /></label>
          <span className="muted">Δf ≈ −f·vᵣ/c, vᵣ positive when receding. No transmitter frequency is assumed.</span>
        </div>
        {pr && <>
          <Plot height={190} data={[{ x: pr.t, y: pr.el_deg, name: "elevation °" }, { x: pr.t, y: pr.range_km, name: "range km", yaxis: "y2" }]}
            layout={{ yaxis: { title: "el °" }, yaxis2: { overlaying: "y", side: "right", title: "km", showgrid: false } }} />
          {pr.doppler_hz
            ? <Plot height={180} data={[{ x: pr.t, y: pr.doppler_hz.map((v: number) => v / 1000), name: "Doppler kHz", line: { color: SERIES[1] } }]} layout={{ yaxis: { title: "Δf kHz" } }} />
            : <Plot height={180} data={[{ x: pr.t, y: pr.range_rate_kms, name: "range rate km/s", line: { color: SERIES[2] } }]} layout={{ yaxis: { title: "vᵣ km/s" } }} />}
        </>}
        <Status error={profile.error} />
      </Panel>
    </div>
  );
}

function Population() {
  const a = useAsync(() => cached("/api/orbit/analytics"), []);
  const x = a.data;
  const hist = (k: string, title: string, drop = 0, xrange?: number[]) => {
    const h = x.hist[k], n = h.counts.length - drop;
    return <Panel title={title} key={k}><Plot height={200} data={[{ type: "bar", x: h.edges.slice(0, n).map((e: number, i: number) => (e + h.edges[i + 1]) / 2), y: h.counts.slice(0, n) }]} layout={{ bargap: 0.05, xaxis: xrange ? { range: xrange } : {} }} /></Panel>;
  };
  const bars = (obj: Record<string, number>, title: string) => <Panel title={title}><Plot height={200} data={[{ type: "bar", x: Object.keys(obj), y: Object.values(obj), text: Object.values(obj).map(String), textposition: "auto" }]} layout={{ yaxis: { type: "log" } }} /></Panel>;
  if (!x) return <Status label="Counting the catalogue…" loading={a.loading} error={a.error} />;
  return (
    <>
      <p className="muted">{x.note}</p>
      <div className="grid3">
        {bars(x.by_regime, "Objects by orbital regime (log)")}
        {bars(x.by_type, "Satellites vs rocket bodies vs debris (log)")}
        {bars(x.by_constellation, "Identifiable constellations (log)")}
        <Panel title="Altitude × inclination density" className="span2">
          <Plot height={330} data={[{ type: "heatmap", x: x.alt_inc_heatmap.inc_edges.slice(0, -1), y: x.alt_inc_heatmap.alt_edges.slice(0, -1), z: x.alt_inc_heatmap.counts.map((r: number[]) => r.map((v) => (v ? Math.log10(v) : null))), colorscale: "Viridis", colorbar: { title: { text: "log₁₀ n" } } }]}
            layout={{ xaxis: { title: "inclination °" }, yaxis: { title: "mean altitude km" } }} />
        </Panel>
        <Panel title="Spatial density by altitude shell">
          <Plot height={330} data={[{ x: x.shells.map((s: any) => s.density_per_1e9_km3), y: x.shells.map((s: any) => (s.alt_lo + s.alt_hi) / 2), mode: "lines", line: { color: SERIES[1] } }]}
            layout={{ xaxis: { title: "objects per 10⁹ km³" }, yaxis: { title: "altitude km" } }} />
        </Panel>
        {hist("altitude_km", "Mean altitude, below 2000 km", 1)}
        {hist("inclination_deg", "Inclination (°)")}
        {hist("period_min", "Orbital period (min), 0-1500 shown", 0, [0, 1500])}
        {hist("eccentricity", "Eccentricity")}
        {hist("velocity_kms", "Orbital velocity (km/s)")}
        {hist("raan_deg", "RAAN (°)")}
      </div>
    </>
  );
}

function Traffic({ onSelect }: { onSelect: (id: string) => void }) {
  const s = useAsync(() => cached("/api/traffic/socrates"), []);
  const [group, setGroup] = useState("active");
  const [km, setKm] = useState(5);
  const [run, setRun] = useState(0);
  const screen = useAsync(async () => (run ? get(`/api/traffic/screen?group=${group}&threshold_km=${km}&hours=24&max_objects=400`) : null), [run]);
  const r = screen.data, track = r?.closest_track;
  const rows: any[] = s.data?.rows ?? [];
  return (
    <>
      <p className="note warn">Educational space-traffic awareness only. Not collision avoidance: public elements carry no covariance, so this software computes no collision probability and issues no manoeuvres.</p>
      <div className="split">
        <Panel title="Published CelesTrak SOCRATES Plus (closest rows)" extra={s.data && <span className="muted">retrieved {shortUtc(s.data.retrieved_utc)}</span>}>
          <Status loading={s.loading} error={s.error} />
          {s.data && rows.length === 0 && <div className="note warn">Every encounter in this stored report has already happened. Press Refresh catalogue to fetch a newer one.</div>}
          {s.data && <p className="muted">{s.data.total_rows?.toLocaleString()} published rows; showing the closest upcoming encounters. {s.data.past_hidden?.toLocaleString()} already past are hidden. {s.data.colocated_hidden?.toLocaleString()} docked or co-orbiting rows (relative speed below 0.1 km/s) are hidden.</p>}
          <Table cols={["Primary", "Secondary", "TCA", "Miss km", "Rel km/s", "Published max Pc"]} onRow={(i) => onSelect(rows[i].primary_id)}
            rows={rows.slice(0, 100).map((x: any) => [x.primary_name, x.secondary_name, shortUtc(x.tca), fmt(x.min_range_km, 3), fmt(x.rel_speed_kms, 2), x.max_probability == null ? "—" : x.max_probability.toExponential(1)])} />
        </Panel>
        <Panel title="Local screen (KD-tree + closest-approach refinement)">
          <div className="toolbar">
            <label className="field"><span>Object group</span><select value={group} onChange={(e) => setGroup(e.target.value)}>{["active", "stations", "weather", "gnss", "oneweb", "iridium-33-debris", "fengyun-1c-debris", "cosmos-2251-debris"].map((g) => <option key={g}>{g}</option>)}</select></label>
            <Num label="Threshold km" value={km} min={0.5} max={100} onChange={setKm} />
            <button disabled={run > 0 && screen.loading} onClick={() => setRun(run + 1)}>Screen next 24 h</button>
          </div>
          <Status loading={run > 0 && screen.loading} error={screen.error} />
          {r && <>
            {r.candidates.length === 0 && <div className="note">No approaches closer than the threshold.</div>}
            <p className="muted">{r.n_objects} objects · {r.n_pairs_possible.toLocaleString()} possible pairs · {r.n_pairs_refined.toLocaleString()} refined · {fmt(r.elapsed_s, 2)} s</p>
            <Table max={170} cols={["Object A", "Object B", "TCA", "Miss km", "Rel km/s"]} rows={r.candidates.map((c: any) => [c.a_name, c.b_name, shortUtc(c.tca), fmt(c.miss_km, 3), fmt(c.rel_speed_kms, 2)])} />
            {track && <Plot height={360} data={[{ type: "scatter3d", mode: "lines", x: track.rel_km.map((p: number[]) => p[0]), y: track.rel_km.map((p: number[]) => p[1]), z: track.rel_km.map((p: number[]) => p[2]), name: "relative path of closest pair (km)" }, { type: "scatter3d", mode: "markers", x: [0], y: [0], z: [0], marker: { size: 4 }, name: "object A" }]} layout={{ margin: { l: 0, r: 0, t: 0, b: 0 } }} />}
          </>}
        </Panel>
      </div>
    </>
  );
}

function Parking() {
  const config = useAsync(() => cached("/api/config"), []);
  const [q, setQ] = useState({ alt_km: 200, inc_deg: 28.5, raan_deg: 0, ecc: 0 });
  const r = useAsync(() => get(`/api/orbit/parking?alt_km=${q.alt_km}&inc_deg=${q.inc_deg}&raan_deg=${q.raan_deg}&ecc=${q.ecc}`), [q]);
  const x = r.data;
  return (
    <div className="split">
      <Panel title="Hypothetical parking orbit">
        <div className="toolbar">
          <Num label="Altitude km" value={q.alt_km} min={120} step={10} onChange={(v) => setQ({ ...q, alt_km: v })} />
          <Num label="Inclination °" value={q.inc_deg} step={0.5} onChange={(v) => setQ({ ...q, inc_deg: v })} />
          <Num label="RAAN °" value={q.raan_deg} onChange={(v) => setQ({ ...q, raan_deg: v })} />
          <Num label="Eccentricity" value={q.ecc} step={0.001} onChange={(v) => setQ({ ...q, ecc: v })} />
          {config.data && <button onClick={() => setQ(config.data.parking_orbit)}>Mission orbit</button>}
        </div>
        <Status loading={r.loading} error={r.error} />
        {x && <>
          <div className="metrics three">
            <Metric label="Catalogued neighbours" value={x.neighbours_count.toLocaleString()} />
            <Metric label="Density percentile" value={fmt(x.density_percentile)} />
            <Metric label="Altitude band" value={`${fmt(x.band_km[0], 0)}–${fmt(x.band_km[1], 0)}`} unit="km" />
          </div>
          <Plot height={220} data={[{ type: "bar", x: x.shell_profile.map((s: any) => (s.alt_lo + s.alt_hi) / 2), y: x.shell_profile.map((s: any) => s.density_per_1e9_km3) }]} layout={{ xaxis: { title: "shell altitude km" }, yaxis: { title: "per 10⁹ km³" } }} />
          <ul className="muted">{x.caveats.map((c: string) => <li key={c}>{c}</li>)}</ul>
        </>}
      </Panel>
      <Panel title="Nearby catalogued objects">
        <Table max={440} cols={["Name", "ID", "Type", "Perigee", "Apogee", "Inc"]} rows={(x?.nearby ?? []).map((n: any) => [n.name, n.id, n.type, fmt(n.perigee_km, 0), fmt(n.apogee_km, 0), fmt(n.inc_deg, 1)])} />
      </Panel>
    </div>
  );
}
