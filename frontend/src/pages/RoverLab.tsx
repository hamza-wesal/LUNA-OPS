import { useEffect, useMemo, useState } from "react";
import { cached, post, useAsync, fmt, download, csv } from "../api";
import { fromLink, toLink } from "../share";
import TerrainView, { Overlay, RAMPS, range } from "../components/TerrainView";
import { Panel, Metric, Plot, Table, Status, Num, SERIES, autoplay } from "../components/ui";

export const STRATEGY_COLORS: Record<string, string> = { shortest: "#ffffff", terrain: "#E69F00", energy_solar: "#F0E442", full: "#2ee6c8", dijkstra: "#CC79A7", rrt_star: "#CC79A7" };
const OVERLAYS: [Overlay, string][] = [["elevation", "Elevation"], ["slope", "Slope"], ["roughness", "Roughness"], ["hazard", "Hazards"], ["illumination", "Illumination"], ["comm", "Relay availability"]];

export default function RoverLab() {
  const meta = useAsync(() => cached("/api/terrain/meta"), []);
  const grid = useAsync(() => cached("/api/terrain/grid?size=320"), []);
  const def = useAsync(() => cached("/api/rover/default"), []);
  const [overlay, setOverlay] = useState<Overlay>("elevation");
  const [rover, setRover] = useState<any>();
  const [request, setRequest] = useState<any>();
  const [picking, setPicking] = useState<"start" | "goal" | null>(null);
  const [hidden, setHidden] = useState<Record<string, boolean>>({});
  const [key, setKey] = useState("full");
  const [fraction, setFraction] = useState(0);
  const [playing, setPlaying] = useState(autoplay);
  const [linkNote, setLinkNote] = useState<string>();
  const defaults = useMemo(() => (def.data ? { ...def.data, start_offset_h: 0 } : null), [def.data]);
  useEffect(() => {
    if (!defaults) return;
    const shared = fromLink(window.location.hash, defaults);
    if (shared.error) setLinkNote(shared.error);
    setRover(structuredClone(shared.value)); setRequest(shared.value);
  }, [defaults]);
  const apply = (value: any) => {
    setRequest(value); setFraction(0); setLinkNote(undefined);
    window.history.replaceState(null, "", toLink(value, defaults));
  };
  const copyLink = async () => {
    const url = window.location.origin + window.location.pathname + toLink(request, defaults);
    try { await navigator.clipboard.writeText(url); setLinkNote("Link copied. It reopens these settings on a computer running LUNA-OPS."); }
    catch { setLinkNote(`Copy this link: ${url}`); }
  };
  const plan = useAsync(async () => (request ? post("/api/rover/plan", { request }) : null), [request]);
  useEffect(() => {
    if (!playing) return;
    const id = setInterval(() => setFraction((f) => (f >= 1 ? 0 : Math.min(1, f + 0.008))), 100);
    return () => clearInterval(id);
  }, [playing]);

  const strategies: any[] = plan.data?.strategies ?? [];
  const active = strategies.find((s) => s.key === key && s.found) ?? strategies.find((s) => s.found);
  const routes = useMemo(() => strategies.filter((s) => s.found && !hidden[s.key]).map((s) => ({ key: s.key, color: STRATEGY_COLORS[s.key] ?? "#CC79A7", uv: s.path_uv })), [plan.data, hidden]); // eslint-disable-line
  const prof = active?.profile;
  const limit = request?.max_slope_deg;
  const hazardGrid = useMemo(() => grid.data && limit != null ? { ...grid.data, hazard: grid.data.slope_deg.map((v: number) => (v > limit ? 1 : 0)) } : grid.data, [grid.data, limit]);
  const stopAt = prof && active.metrics.depleted_at_m != null ? active.metrics.depleted_at_m / active.metrics.length_m : 1;
  const shown = Math.min(fraction, stopAt);
  const at = prof ? Math.min(prof.t_s.length - 1, Math.floor(shown * (prof.t_s.length - 1))) : 0;
  const planned = plan.data && request && String(rover?.start) === String(request.start) && String(rover?.goal) === String(request.goal);
  if (!rover) return <Status label="Loading the rover…" loading={def.loading} error={def.error} />;
  const stale = !!request && JSON.stringify(rover) !== JSON.stringify(request);
  const invalid = [["Mass", "mass_kg"], ["Speed", "speed_mps"], ["Max slope", "max_slope_deg"], ["Length", "length_m"], ["Width", "width_m"], ["Battery", "battery_wh"]]
    .filter(([, k]) => !(rover[k] > 0)).map(([l]) => l);
  const spanKm = grid.data ? (grid.data.cell_m * (grid.data.width - 1)) / 1000 : 0;
  const moved = (k: "start" | "goal") => plan.data && request ? Math.hypot(plan.data[k][0] - request[k][0], plan.data[k][1] - request[k][1]) * spanKm : 0;
  const snapped = (["start", "goal"] as const).filter((k) => !plan.loading && moved(k) > 0.3);
  const m = meta.data;
  // hazards follow the slope limit of the plan on screen
  const g = hazardGrid;
  const values = g ? (overlay === "elevation" ? g.elevation_m : null) : null;
  const [elo, ehi] = values ? range(values) : [0, 0];
  const num = (label: string, k: string, step = 1) => <Num key={k} label={label} value={rover[k]} step={step} onChange={(v) => setRover({ ...rover, [k]: v })} />;
  return (
    <>
      {m && <div className={`note ${m.is_synthetic ? "bad" : ""}`}>
        <span className={`tag ${m.is_synthetic ? "sim" : "real"}`}>{m.is_synthetic ? "SYNTHETIC TEST TERRAIN" : "REAL LOLA ELEVATION"}</span>{" "}
        <span title={m.product}>Centre {fmt(m.center.lat, 3)}°, {fmt(m.center.lon, 2)}° · heights {fmt(m.elev_min_m, 0)} to {fmt(m.elev_max_m, 0)} m · planned on a {fmt(m.resolution_m, 0)} m grid (about {fmt((m.interpolated_fraction ?? 0) * 100, 0)} % of the {fmt(m.nominal_resolution_m, 0)} m source pixels are interpolated)</span>
      </div>}
      <div className="split wide">
        <Panel className="viewport" title="Reconstructed surface and candidate routes"
          extra={OVERLAYS.map(([k, l]) => <button key={k} className={overlay === k ? "on" : ""} aria-pressed={overlay === k} onClick={() => setOverlay(k)}>{l}</button>)}>
          {picking && <p className="note warn flush">Click the terrain to place the {picking}.</p>}
          {stale && !picking && <p className="note warn flush">Settings changed. The routes shown are the old ones: press “Plan routes”.</p>}
          {snapped.length > 0 && <p className="note warn flush">{snapped.map((k) => `The ${k} was moved ${fmt(moved(k))} km`).join(". ")} to reach ground the rover can drive on under this slope limit.</p>}
          <div className="stage-wrap tall">
            {g && <TerrainView grid={g} overlay={overlay} routes={routes} start={planned ? plan.data.start : rover.start} goal={planned ? plan.data.goal : rover.goal}
              rover={active ? { uv: active.path_uv, fraction: shown, blackout: prof.visible_relays[at] === 0 } : null}
              onPickUv={picking ? (u, v) => { setRover({ ...rover, [picking]: [u, v] }); setPicking(picking === "start" ? "goal" : null); } : undefined} />}
            <div className="colorbar"><span>{overlay === "elevation" ? `${fmt(elo, 0)} m` : overlay === "slope" ? "0°" : overlay === "hazard" ? "safe" : overlay === "roughness" ? "smooth" : "0 % of time"}</span>
              <i style={{ background: `linear-gradient(90deg, ${RAMPS[overlay].join(",")})` }} />
              <span>{overlay === "elevation" ? `${fmt(ehi, 0)} m` : overlay === "slope" ? "≥30°" : overlay === "hazard" ? "too steep" : overlay === "roughness" ? "rough" : overlay === "illumination" ? "always lit" : "always linked"}</span></div>
            <div className="overlay-legend">{strategies.map((s) => <button key={s.key} aria-pressed={!hidden[s.key]} title="Show or hide this route" style={{ opacity: hidden[s.key] ? 0.4 : 1 }} onClick={() => setHidden({ ...hidden, [s.key]: !hidden[s.key] })}><i style={{ background: STRATEGY_COLORS[s.key] }} />{s.label}</button>)}</div>
            <Status label={grid.loading ? "Loading lunar terrain…" : "Planning routes…"} loading={grid.loading || plan.loading} error={grid.error || plan.error} />
          </div>
          <div className="timebar">
            <button onClick={() => setPlaying(!playing)}>{playing ? "Pause" : "Drive"}</button>
            <input type="range" aria-label="Position along the route" min={0} max={1} step={0.002} value={fraction} onChange={(e) => { setPlaying(false); setFraction(Number(e.target.value)); }} />
            <span className="mono">{prof ? `T+${fmt(prof.t_s[at] / 3600, 2)} h · ${fmt(prof.dist_m[at] / 1000, 2)} km · slope ${fmt(prof.slope_deg[at])}° · battery ${fmt(prof.battery_wh[at], 0)} Wh · relays ${prof.visible_relays[at]} · ${prof.sunlit[at] ? "sunlit" : "shadow"}` : "—"}</span>
          </div>
        </Panel>
        <Panel title={<>Rover and cost weights <span className="tag sim">SIMULATED ROVER</span></>}
          extra={<><button onClick={() => { setRover(structuredClone(defaults)); apply(defaults); }}>Reset</button><button onClick={copyLink}>Copy link</button><button className="primary" disabled={plan.loading || invalid.length > 0} onClick={() => apply(structuredClone(rover))}>Plan routes</button></>}>
          {linkNote && <div className="note" role="status">{linkNote}</div>}
          <div className="toolbar">
            <Num label="Depart, hours after surface epoch" value={rover.start_offset_h} step={12} min={-47} max={600} onChange={(v) => setRover({ ...rover, start_offset_h: v })} />
          </div>
          <div className="toolbar">
            <button className={picking === "start" ? "on" : ""} onClick={() => setPicking(picking === "start" ? null : "start")}>Set start on map</button>
            <button className={picking === "goal" ? "on" : ""} onClick={() => setPicking(picking === "goal" ? null : "goal")}>Set goal on map</button>
          </div>
          <div className="fields">
            {(["start", "goal"] as const).flatMap((k) => [0, 1].map((j) => <Num key={k + j} label={`${k} ${j ? "down" : "across"} %`} min={0} max={100}
              value={Math.round(rover[k][j] * 1000) / 10} onChange={(v) => setRover({ ...rover, [k]: rover[k].map((x: number, i: number) => (i === j ? Math.min(100, Math.max(0, v)) / 100 : x)) })} />))}
          </div>
          <h4>Rover</h4>
          <div className="fields">
            {num("Mass kg", "mass_kg", 10)}{num("Speed m/s", "speed_mps", 0.05)}{num("Max slope °", "max_slope_deg")}
            {num("Length m", "length_m", 0.1)}{num("Width m", "width_m", 0.1)}{num("Battery Wh", "battery_wh", 100)}
            {num("Solar W", "solar_w", 10)}{num("Hotel load W", "hotel_w", 5)}{num("Comm load W", "comm_w", 5)}
          </div>
          {invalid.length > 0 && <div className="note bad" role="alert">{invalid.join(", ")} must be greater than zero.</div>}
          <h4>Weights</h4>
          <div className="fields">{Object.entries(rover.weights).map(([k, v]: any) => <Num key={k} label={k.replace(/_/g, " ")} value={v} step={0.25} onChange={(x) => setRover({ ...rover, weights: { ...rover.weights, [k]: x } })} />)}</div>
          <details><summary>Model assumptions</summary><ul className="muted">{plan.data?.assumptions?.map((a: string) => <li key={a}>{a}</li>)}</ul></details>
        </Panel>
      </div>
      <Panel title="Route comparison (identical start, goal, rover and relay set)"
        extra={<><button disabled={!active || plan.loading} onClick={() => download("rover-routes-simulated.csv", csv(
          ["route", "hours_since_surface_epoch", "distance_m", "elevation_m", "slope_deg", "battery_wh", "visible_relays", "sunlit"],
          strategies.filter((s) => s.found).flatMap((s) => s.profile.t_s.map((t: number, i: number) => [s.key, (request.start_offset_h ?? 0) + t / 3600, s.profile.dist_m[i], s.profile.elev_m[i], s.profile.slope_deg[i], s.profile.battery_wh[i], s.profile.visible_relays[i], s.profile.sunlit[i]]))))}>Export CSV</button>
          <button disabled={!active || plan.loading} onClick={() => download("rover-routes-simulated.json", JSON.stringify({ note: "Simulated rover on LOLA terrain", request, result: plan.data }), "application/json")}>JSON</button></>}>
        <Table cols={["Strategy", "Length km", "Time h", "Max slope", "Slope exposure m", "Risk cost", "Net energy Wh", "Min battery Wh", "Sunlit %", "Relay %", "Blackout min", "Feasible"]}
          selected={strategies.findIndex((s) => s.key === active?.key)} onRow={(i) => { setKey(strategies[i].key); setFraction(0); }}
          rows={strategies.map((s) => { const x = s.metrics; const name = <><i className="swatch" style={{ background: STRATEGY_COLORS[s.key] }} />{s.label}</>;
            return !s.found ? [name, "no path", "", "", "", "", "", "", "", "", "", "no"] :
              [name, fmt(x.length_m / 1000, 2), fmt(x.time_h, 2), `${fmt(x.max_slope_deg)}°`, fmt(x.slope_exposure_m, 0), fmt(x.risk_cost, 0), fmt(x.energy_net_wh, 0), x.min_battery_wh < 0 ? <span className="ev failure">empty at {fmt(x.depleted_at_m / 1000, 1)} km</span> : fmt(x.min_battery_wh, 0), fmt(x.illumination_pct), fmt(x.comm_pct), fmt(x.blackout_min, 0), x.feasible ? "yes" : "NO"]; })} />
        {plan.loading && <Status label="Planning routes…" loading />}
        <p className="muted">Net energy is use minus solar charging, so a negative number means the battery gained. A single start/goal pair is an illustration. See Mission Analytics for the statistics over many pairs.</p>
      </Panel>
      {prof && <div className="grid3">
        <Panel title="Elevation profile"><Plot height={200} data={strategies.filter((s) => s.found).map((s) => ({ x: s.profile.dist_m.map((d: number) => d / 1000), y: s.profile.elev_m, name: s.label, line: { color: STRATEGY_COLORS[s.key], width: 1.4 } }))} layout={{ showlegend: false, xaxis: { title: "km" }, yaxis: { title: "m" } }} /></Panel>
        <Panel title="Battery state"><Plot height={200} data={strategies.filter((s) => s.found).map((s) => ({ x: s.profile.t_s.map((d: number) => d / 3600), y: s.profile.battery_wh, name: s.label, line: { color: STRATEGY_COLORS[s.key], width: 1.4 } }))} layout={{ showlegend: false, xaxis: { title: "hours" }, yaxis: { title: "Wh" } }} /></Panel>
        <Panel title={`Visible relays · ${active.label}`}><Plot height={200} data={[{ x: prof.t_s.map((d: number) => d / 3600), y: prof.visible_relays, line: { shape: "hv", color: SERIES[0] } }]} layout={{ xaxis: { title: "hours" }, yaxis: { dtick: 1, rangemode: "tozero" } }} /></Panel>
      </div>}
      {active && <Panel title="Route events"><Table max={200} cols={["T+ h", "Type", "Event"]} rows={active.events.map((e: any) => [fmt(e.t_s / 3600, 2), e.kind.replace(/_/g, " "), e.text.replace(/->/g, "→")])} /></Panel>}
    </>
  );
}
