import { useEffect, useMemo, useState } from "react";
import { cached, post, useAsync, fmt, shortUtc } from "../api";
import MoonGlobe from "../components/MoonGlobe";
import TerrainView from "../components/TerrainView";
import { Panel, Metric, Table, Status, Plot, SERIES, autoplay } from "../components/ui";
import { TransferPlot, Ledger } from "./RocketLab";
import { STRATEGY_COLORS } from "./RoverLab";

export default function MissionControl() {
  const mission = useAsync(() => cached("/api/mission"), []);
  const analytics = useAsync(() => cached("/api/orbit/analytics"), []);
  const status = useAsync(() => cached("/api/orbit/status"), []);
  const [chosen, setPhase] = useState<number | null>(null);
  const [playing, setPlaying] = useState(false);
  const m = mission.data;
  const phases: any[] = m?.timeline.phases ?? [];
  // Open on the rover traverse (3D terrain); "Play mission" restarts from launch.
  const phase = chosen ?? Math.max(0, phases.findIndex((x) => x.id === "rover"));
  useEffect(() => {
    if (!playing || !phases.length) return;
    const id = setInterval(() => setPhase((c) => { const i = c ?? 0; if (i >= phases.length - 1) { setPlaying(false); return i; } return i + 1; }), 4500);
    return () => clearInterval(id);
  }, [playing, phases.length]);
  const p = phases[phase];
  const s = m?.summary, a = analytics.data;
  return (
    <>
      <Status label="Flying the whole mission (ascent, transfer, relays, rover)…" loading={mission.loading} error={mission.error} />
      <div className="metrics six">
        <Metric label="Objects in downloaded groups (real)" value={a ? a.total.toLocaleString() : "—"} />
        <Metric label="In low Earth orbit (real)" value={a ? a.by_regime.LEO.toLocaleString() : "—"} />
        <Metric label="Parking orbit (sim)" value={s ? `${fmt(s.orbit.perigee_km, 0)} × ${fmt(s.orbit.apogee_km, 0)}` : "—"} unit="km" tone={s?.orbit.achieved ? "good" : s ? "bad" : undefined} />
        <Metric label="TLI Δv / flight time (sim)" value={s ? `${fmt(s.dv_tli_ms, 0)} m/s · ${fmt(s.tof_h, 0)} h` : "—"} />
        <Metric label="Relay availability (sim)" value={s ? fmt(s.relay_availability_pct) : "—"} unit="%" />
        <Metric label="Rover traverse (sim)" value={s?.rover ? `${fmt(s.rover.length_m / 1000, 1)} km · ${fmt(s.rover.time_h, 1)} h` : "—"} tone={s?.rover ? (s.rover.feasible ? "good" : "bad") : undefined} />
      </div>
      {s?.rover_error && <div className="note bad">Rover phase unavailable: {s.rover_error}</div>}
      {m && <>
        <div className="timeline">
          <button className="primary" onClick={() => { if (!playing) setPhase(chosen === null || phase >= phases.length - 1 ? 0 : phase); setPlaying(!playing); }}>{playing ? "❚❚ Pause" : "▶ Play mission"}</button>
          {phases.map((x, i) => (
            <button key={x.id} aria-current={i === phase ? "step" : undefined} className={`phase ${i === phase ? "on" : ""} ${i < phase ? "done" : ""}`} onClick={() => { setPlaying(false); setPhase(i); }}>
              <small>{x.t_rel_h < 1 ? `T+${fmt(x.t_rel_h * 60, 0)} min` : `T+${fmt(x.t_rel_h, 0)} h`}</small>{x.name}
            </button>))}
        </div>
        <div className="split wide mc">
          <Panel className="viewport" title={<>Phase {phase + 1}: {p.name} <span className="tag sim">SIMULATED</span></>} extra={<span className="muted">{shortUtc(p.start_utc)}</span>}>
            <p className="phase-desc">{p.description} <span className="muted">Dates are illustrative; the Moon phase at departure is solved, not taken from an ephemeris.</span></p>
            <PhaseView key={p.id} view={p.view} phaseId={p.id} mission={m} />
          </Panel>
          <Panel title="Integrated event log">
            <p className="muted">Select a row to jump to its phase.</p>
            <Table max={520} cols={["T+ h", "Phase", "Event"]} onRow={(i) => { const k = phases.findIndex((x) => x.id === m.timeline.events[i].phase); if (k >= 0) { setPlaying(false); setPhase(k); } }}
              rows={m.timeline.events.map((e: any) => [
              <span className={e.phase === p.id ? "hl" : ""}>{fmt(e.t_rel_h, 2)}</span>, phases.find((x) => x.id === e.phase)?.name ?? e.phase.replace(/_/g, " "), <span className={`ev ${e.kind}`}>{e.text.replace(/->/g, "→")}</span>])} />
          </Panel>
        </div>
        <Panel title="Δv budget to touchdown"><Ledger ledger={s.ledger} /></Panel>
        <Panel title="How the pieces connect">
          <div className="chain">
            <div><span className="tag real">REAL</span><b>Earth orbital environment</b><p>{status.data ? `CelesTrak GP, retrieved ${shortUtc(status.data.retrieved_utc)}` : "CelesTrak GP"}. Parking-orbit neighbourhood population gives launch context only.</p><a href="#/earth">Open →</a></div>
            <div><span className="tag sim">SIM</span><b>Launch and transfer</b><p>Two-body ascent with drag and staging, then a planar Earth–Moon integration.</p><a href="#/rocket">Open →</a></div>
            <div><span className="tag sim">SIM</span><b>Lunar relays</b><p>Hypothetical Moon-centred constellation. Unrelated to the Earth catalogue.</p><a href="#/lunar">Open →</a></div>
            <div><span className="tag real">REAL DEM</span><b>Rover exploration</b><p>LOLA terrain; route cost couples slope, energy, sunlight and relay visibility.</p><a href="#/rover">Open →</a></div>
          </div>
        </Panel>
      </>}
    </>
  );
}

function PhaseView({ view, phaseId, mission }: { view: string; phaseId: string; mission: any }) {
  const sc = mission.scenario;
  const ascent = useAsync(async () => (view === "rocket" ? post("/api/rocket/simulate", {}) : null), [view]);
  const transfer = useAsync(async () => (view === "transfer" ? cached(`/api/transfer?parking_alt_km=${sc.parking_orbit.alt_km}`) : null), [view]);
  const lunar = useAsync(async () => view === "lunar" ? Promise.all([post("/api/lunar/propagate", { duration_h: 24, step_s: 300, config: sc.constellation }), post("/api/lunar/coverage", { config: sc.constellation })]) : null, [view]);
  const rover = useAsync(async () => view === "rover" ? Promise.all([cached("/api/terrain/grid?size=320"), cached("/api/rover/default").then((d) => post("/api/rover/plan", { request: d }))]) : null, [view]);
  const [tick, setTick] = useState(0);
  const animate = view === "lunar" || phaseId === "rover";
  useEffect(() => { if (!animate || !autoplay()) return; const id = setInterval(() => setTick((t) => t + 1), 100); return () => clearInterval(id); }, [animate]);
  const full = useMemo(() => { const list = rover.data?.[1].strategies ?? []; return list.find((s: any) => s.key === "full" && s.found) ?? list.find((s: any) => s.found); }, [rover.data]);
  const routes = useMemo(() => (full ? [{ key: full.key, color: STRATEGY_COLORS[full.key], uv: full.path_uv }] : []), [full]);
  if (view === "rocket") {
    const x = ascent.data?.series;
    return x ? <div className="plot-wrap"><Plot height={260} data={[{ x: x.downrange_km, y: x.alt_km, line: { color: SERIES[1], width: 3 }, name: "trajectory" }]} layout={{ xaxis: { title: "downrange km" }, yaxis: { title: "altitude km" } }} />
      <Plot height={250} data={[{ x: x.t_s, y: x.vel_ms, name: "velocity m/s" }, { x: x.t_s, y: x.alt_km, name: "altitude km", yaxis: "y2" }]} layout={{ xaxis: { title: "t (s)" }, yaxis: { title: "m/s" }, yaxis2: { overlaying: "y", side: "right", showgrid: false } }} /></div>
      : <Status label="Integrating the ascent…" loading={!ascent.error} error={ascent.error} />;
  }
  if (view === "transfer") return transfer.data ? <div className="plot-wrap"><TransferPlot tr={transfer.data} height={480} /></div> : <Status label="Integrating the transfer…" loading={!transfer.error} error={transfer.error} />;
  if (view === "lunar") {
    if (!lunar.data) return <Status label="Propagating relay orbits…" loading={!lunar.error} error={lunar.error} />;
    const [orb, cov] = lunar.data;
    const deployed = phaseId !== "lunar_orbit";
    return <div className="stage-wrap tall"><MoonGlobe sats={deployed ? orb.satellites : []} index={tick % orb.t_s.length} site={cov.site} grid={deployed ? cov.grid : undefined} mask={sc.constellation.mask_deg} /></div>;
  }
  if (!rover.data) return <Status label="Loading terrain and planning the route…" loading={!rover.error} error={rover.error} />;
  const [grid, plan] = rover.data;
  // one pass to the end; the completion view holds the final position
  const f = phaseId === "complete" ? 1 : Math.min(1, tick / 180);
  return <div className="stage-wrap tall">
    <TerrainView grid={grid} overlay="elevation" start={plan.start} goal={plan.goal}
      routes={routes}
      rover={full ? { uv: full.path_uv, fraction: f, blackout: full.profile.visible_relays[Math.floor(f * (full.profile.visible_relays.length - 1))] === 0 } : null} />
  </div>;
}
