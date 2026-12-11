import { useEffect, useState } from "react";
import { cached, get, post, useAsync, fmt } from "../api";
import { Panel, Metric, Plot, Table, Status, Num, NumInput, SERIES } from "../components/ui";
import RocketView, { liveStats } from "../components/RocketView";
import { PRESETS } from "../data/rockets";

// Same limits as the server (src/rocket/service.py).
const LIMITS: Record<string, { min: number; max: number }> = {
  dry_kg: { min: 1, max: 1e7 }, prop_kg: { min: 1, max: 1e7 }, thrust_kN: { min: 0.1, max: 1e5 }, isp_s: { min: 50, max: 1000 },
};

export function AscentPlots({ sim }: { sim: any }) {
  const s = sim.series;
  const p = (title: string, y: number[], color: number, unit: string) =>
    <Panel title={title} key={title}><Plot height={190} data={[{ x: s.t_s, y, line: { color: SERIES[color] } }]} layout={{ xaxis: { title: "t (s)" }, yaxis: { title: unit },
      shapes: sim.events.filter((e: any) => /sep|stag|MECO|SECO|cutoff|fairing/i.test(e.name)).map((e: any) => ({ type: "line", x0: e.t_s, x1: e.t_s, yref: "paper", y0: 0, y1: 1, line: { dash: "dot", width: 1, color: "#5b6b80" } })) }} /></Panel>;
  return <div className="grid3">{p("Altitude", s.alt_km, 0, "km")}{p("Inertial velocity", s.vel_ms, 1, "m/s")}{p("Acceleration", s.accel_g, 2, "g")}
    {p("Vehicle mass", s.mass_kg.map((m: number) => m / 1000), 3, "t")}{p("Dynamic pressure", s.q_kpa, 5, "kPa")}{p("Flight-path angle", s.fpa_deg, 4, "°")}</div>;
}

export function TransferPlot({ tr, height = 420 }: { tr: any; height?: number }) {
  const t = tr.trajectory, last = t.moon_x_km.length - 1;
  return <Plot height={height} data={[
    { x: t.x_km, y: t.y_km, name: "spacecraft", line: { color: SERIES[1], width: 2.5 } },
    { x: t.moon_x_km, y: t.moon_y_km, name: "Moon path", line: { color: "#8895a8", dash: "dot" } },
    { x: [t.moon_x_km[last]], y: [t.moon_y_km[last]], mode: "markers", name: "Moon at end", marker: { size: 11, color: "#d9dde3" } },
    { x: [0], y: [0], mode: "markers", name: "Earth", marker: { size: 16, color: SERIES[0] } },
  ]} layout={{ xaxis: { title: "km (Earth-centred, planar)" }, yaxis: { scaleanchor: "x" } }} />;
}

export function Ledger({ ledger }: { ledger: any }) {
  return <>
    <Table cols={["Burn", "Stage", "Δv m/s", "Left m/s", "Basis"]} rows={ledger.rows.map((x: any) => [x.step, x.stage, fmt(x.dv_ms, 0),
      <b className={x.ok ? "ev milestone" : "ev failure"}>{fmt(x.balance_ms, 0)}</b>, <span className="muted">{x.basis}</span>])} />
    {ledger.closes ? <p className="muted">Budget closes. Lander {fmt(ledger.lander.wet_kg / 1000, 1)} t with {fmt(ledger.lander.propellant_kg / 1000, 1)} t propellant (assumed). {ledger.not_budgeted}</p>
      : <div className="note bad">Budget does not close{ledger.failed_step ? `: short at “${ledger.failed_step}”` : ": no lunar arrival"}.</div>}
  </>;
}

export default function RocketLab() {
  const def = useAsync(() => cached("/api/rocket/default"), []);
  const [vehicle, setVehicle] = useState<any>();
  const [target, setTarget] = useState(200);
  const [sim, setSim] = useState<any>();
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [offset, setOffset] = useState(0);
  const [perilune, setPerilune] = useState(100);
  const [preset, setPreset] = useState("default");

  const simulate = async (v: any, alt = target) => {
    setBusy(true); setError(undefined);
    try { setSim({ ...(await post("/api/rocket/simulate", { vehicle: v, target_alt_km: alt })), target_alt_km: alt, payload: v.payload_kg, vehicle: structuredClone(v) }); }
    catch (e: any) { setError(e.message); setSim(undefined); }
    finally { setBusy(false); }
  };
  useEffect(() => { if (def.data) { const v = structuredClone(def.data); setVehicle(v); simulate(v); } }, [def.data]); // eslint-disable-line
  // The transfer always departs from the orbit of the ascent run shown above.
  const orbitOk = !!sim?.orbit.achieved;
  const [dvOffset, setDvOffset] = useState(0);          // offset once the slider settles
  useEffect(() => { const id = setTimeout(() => setDvOffset(offset), 250); return () => clearTimeout(id); }, [offset]);
  const transfer = useAsync(async () => orbitOk ? get(`/api/transfer?parking_alt_km=${sim.target_alt_km}&dv_offset_ms=${dvOffset}&perilune_alt_km=${perilune}&payload_kg=${sim.payload}&remaining_dv_ms=${Math.max(0, sim.dv.remaining_ms)}`) : null, [sim, dvOffset, perilune]);

  if (!vehicle) return <Status label="Loading the default vehicle…" loading={def.loading} error={def.error} />;
  const setStage = (i: number, k: string, v: any) => setVehicle({ ...vehicle, stages: vehicle.stages.map((s: any, j: number) => (j === i ? { ...s, [k]: v } : s)) });
  const load = (id: string) => {
    const p = PRESETS.find((x) => x.id === id);
    const v = { ...structuredClone(def.data), ...structuredClone(p?.vehicle ?? {}) };
    setPreset(id); setVehicle(v); simulate(v);
  };
  const live = liveStats(vehicle), chosen = PRESETS.find((x) => x.id === preset);
  // A preset stops being "that rocket" once any number is changed.
  const base = def.data && { ...def.data, ...(chosen?.vehicle ?? {}) };
  const modified = !!base && JSON.stringify(vehicle) !== JSON.stringify(base);
  const o = sim?.orbit, tr = orbitOk ? transfer.data : undefined;
  const margin = sim?.dv?.remaining_ms != null && tr ? sim.dv.remaining_ms - tr.dv_tli_ms : null;
  return (
    <>
      <div className="rl-top">
        <Panel title="Your rocket, live" className="viewport"><RocketView vehicle={vehicle} sim={sim} /></Panel>
        <Panel title="Design at a glance">
          <div className="rl-presets" role="group" aria-label="Presets">
            {[{ id: "default", label: "LUNA-OPS default" }, ...PRESETS].map((p) => <button key={p.id} className={preset === p.id ? "on" : ""} onClick={() => load(p.id)}>{p.label}{preset === p.id && modified ? " · modified" : ""}</button>)}
          </div>
          {chosen && <p className="muted">Approximate. {chosen.note} Sources: {chosen.sources.map(([n, u], i) => <span key={u}>{i ? "; " : ""}<a href={u} target="_blank" rel="noopener noreferrer">{n}</a></span>)}.</p>}
          <label className="rl-slider"><span>Diameter: {fmt(vehicle.diameter_m, 1)} m</span><input type="range" min={0.8} max={12} step={0.1} value={vehicle.diameter_m} onChange={(e) => setVehicle({ ...vehicle, diameter_m: Number(e.target.value) })} /></label>
          {vehicle.stages.map((s: any, i: number) => <label className="rl-slider" key={i}><span>{s.name} propellant: {fmt(s.prop_kg / 1000, 1)} t</span>
            <input type="range" min={0} max={1} step={0.002} value={Math.log(Math.max(500, s.prop_kg) / 500) / Math.log(8000)} onChange={(e) => setStage(i, "prop_kg", Math.round((500 * 8000 ** Number(e.target.value)) / 100) * 100)} /></label>)}
          <div className="metrics two">
            <Metric label="Liftoff mass" value={fmt(live.liftoff / 1000, 1)} unit="t" />
            <Metric label="Liftoff thrust / weight" value={fmt(live.twr, 2)} tone={live.twr > 1.15 ? "good" : live.twr > 1 ? "warn" : "bad"} />
            {live.stages.map((x: any, i: number) => <Metric key={i} label={`Stage ${i + 1} Δv · T/W ${fmt(x.twr, 2)}`} value={fmt(x.dv, 0)} unit="m/s" />)}
            <Metric label="Total ideal Δv" value={fmt(live.dv, 0)} unit="m/s" />
          </div>
          <button className="primary" disabled={busy} onClick={() => simulate(vehicle)}>{busy ? "Integrating…" : "Simulate ascent"}</button>
          <p className="muted">Reaching low orbit typically takes about 9,000 to 9,500 m/s including losses.</p>
        </Panel>
      </div>
      <div className="split">
        <Panel title={<>Vehicle configuration <span className="tag sim">ASSUMED VALUES</span></>}
          extra={<><button onClick={() => load("default")}>Reset</button><button className="primary" disabled={busy} onClick={() => simulate(vehicle)}>{busy ? "Integrating…" : "Simulate ascent"}</button></>}>
          <div className="toolbar">
            <Num label="Diameter m" value={vehicle.diameter_m} step={0.1} min={0.1} max={30} onChange={(v) => setVehicle({ ...vehicle, diameter_m: v })} />
            <Num label="Payload kg" value={vehicle.payload_kg} step={100} min={0} max={1000000} onChange={(v) => setVehicle({ ...vehicle, payload_kg: v })} />
            <Num label="Fairing kg" value={vehicle.fairing_kg} step={50} min={0} max={100000} onChange={(v) => setVehicle({ ...vehicle, fairing_kg: v })} />
            <Num label="Fairing sep. km" value={vehicle.fairing_jettison_alt_km} step={5} min={0} max={2000} onChange={(v) => setVehicle({ ...vehicle, fairing_jettison_alt_km: v })} />
            <Num label="Parking alt km" value={target} step={10} min={160} max={1000} onChange={setTarget} />
          </div>
          <div className="table-wrap"><table><thead><tr><th>Stage</th><th>Dry kg</th><th>Propellant kg</th><th>Thrust kN</th><th>Isp s</th><th>Engines</th><th>Burn s</th><th /></tr></thead><tbody>
            {vehicle.stages.map((s: any, i: number) => (
              <tr key={i}><td>{s.name ?? i + 1}</td>
                {["dry_kg", "prop_kg", "thrust_kN", "isp_s"].map((k) => <td key={k}><NumInput aria-label={`stage ${i + 1} ${k.replace(/_/g, " ")}`} {...LIMITS[k]} value={s[k]} onChange={(v) => setStage(i, k, v)} /></td>)}
                <td><NumInput aria-label={`stage ${i + 1} engine count (drawing only)`} min={1} max={40} value={s.engines ?? (i === 0 && vehicle.stages.length > 1 ? 9 : 1)} onChange={(v) => setStage(i, "engines", Math.max(1, Math.min(40, Math.round(v))))} /></td>
                <td className="mono">{fmt((s.prop_kg * s.isp_s * 9.80665) / (s.thrust_kN * 1000), 0)}</td>
                <td>{vehicle.stages.length > 1 && <button aria-label={`Remove stage ${i + 1}`} title="Remove stage" onClick={() => setVehicle({ ...vehicle, stages: vehicle.stages.filter((_: any, j: number) => j !== i) })}>×</button>}</td></tr>))}
          </tbody></table></div>
          {vehicle.stages.length < 5 && <button onClick={() => setVehicle({ ...vehicle, stages: [...vehicle.stages, { ...vehicle.stages.at(-1), name: `Stage ${vehicle.stages.length + 1}` }] })}>+ Add stage</button>}
          <Status label="Integrating the ascent…" loading={busy} error={error} />
          {sim && <>
            <div className="metrics three">
              <Metric label="Outcome" value={o.achieved ? "ORBIT" : "NO ORBIT"} tone={o.achieved ? "good" : "bad"} />
              <Metric label="Perigee × apogee" value={`${fmt(o.perigee_km, 0)} × ${fmt(o.apogee_km, 0)}`} unit="km" />
              <Metric label="Insertion velocity" value={fmt(o.velocity_ms, 0)} unit="m/s" />
              <Metric label="Ideal Δv (Tsiolkovsky)" value={fmt(sim.dv.ideal_total_ms, 0)} unit="m/s" />
              <Metric label="Gravity / drag / steering loss" value={`${fmt(sim.dv.gravity_loss_ms, 0)} / ${fmt(sim.dv.drag_loss_ms, 0)} / ${fmt(sim.dv.steering_loss_ms, 0)}`} />
              <Metric label="Δv left after insertion" value={fmt(sim.dv.remaining_ms, 0)} unit="m/s" />
            </div>
            {!o.achieved && <div className="note bad">{o.outcome}</div>}
            <details><summary>Model assumptions</summary><ul className="muted">{sim.assumptions.map((a: string) => <li key={a}>{a}</li>)}</ul></details>
          </>}
        </Panel>
        <Panel title="Ascent trajectory and staging">
          {!sim && <Status label="Integrating the ascent…" loading={busy} />}
          {!sim && !busy && <div className="note">No trajectory: fix the vehicle and press “Simulate ascent”.</div>}
          {sim && <>
            <Plot height={340} data={[
              { x: sim.series.downrange_km, y: sim.series.alt_km, name: "vehicle", line: { color: SERIES[1], width: 3 } },
            ]} layout={{ showlegend: false, xaxis: { title: "distance downrange km" }, yaxis: { title: "altitude km", rangemode: "tozero" },
              shapes: [{ type: "line", xref: "paper", x0: 0, x1: 1, y0: sim.target_alt_km, y1: sim.target_alt_km, line: { color: "#8493a8", dash: "dot", width: 1 } }],
              annotations: [{ xref: "paper", x: 0, y: sim.target_alt_km, xanchor: "left", yanchor: "bottom", showarrow: false, text: `target orbit ${sim.target_alt_km} km` }] }} />
            <Table max={220} cols={["T+ s", "Event", "Altitude km", "Velocity m/s"]} rows={sim.events.map((e: any) => [fmt(e.t_s, 0), e.name, fmt(e.alt_km), fmt(e.vel_ms, 0)])} />
          </>}
        </Panel>
      </div>
      {sim && <AscentPlots sim={sim} />}
      <div className="split">
        <Panel title="Translunar transfer" extra={<span className="tag sim">PLANAR SIMPLIFIED MODEL</span>}>
          <div className="toolbar">
            <label className="field grow"><span>TLI Δv offset: {offset} m/s</span><input type="range" min={-30} max={60} step={0.5} value={offset} onChange={(e) => setOffset(Number(e.target.value))} /></label>
            <Num label="Target perilune km" value={perilune} min={10} max={5000} step={10} onChange={setPerilune} />
          </div>
          <Status label="Integrating the transfer to the Moon…" loading={transfer.loading} error={transfer.error} />
          {sim && !orbitOk && <div className="note bad">The ascent above did not reach orbit, so there is no transfer to show.</div>}
          {sim && sim.target_alt_km !== target && <div className="note warn">Parking altitude changed: press “Simulate ascent” to update both ascent and transfer.</div>}
          {tr && <><TransferPlot tr={tr} /><p className="muted">Inertial Earth-centred frame. The path continues past perilune as an unpowered flyby; the insertion burn is not applied to the drawn trajectory.</p></>}
        </Panel>
        <Panel title="Departure and arrival">
          {!tr && <div className="note">{busy || transfer.loading ? "Waiting for the transfer result…" : "Appears once the vehicle reaches orbit."}</div>}
          {tr && <>
            <div className="metrics two">
              <Metric label="Circular velocity" value={fmt(tr.v_circ_ms, 0)} unit="m/s" />
              <Metric label="Escape velocity" value={fmt(tr.v_esc_ms, 0)} unit="m/s" />
              <Metric label="Trans-lunar injection Δv" value={fmt(tr.dv_tli_ms, 0)} unit="m/s" />
              <Metric label="Time of flight" value={fmt(tr.tof_h)} unit="h" />
              <Metric label="Arrival v∞" value={fmt(tr.arrival.v_inf_kms, 3)} unit="km/s" />
              <Metric label="Perilune altitude" value={fmt(tr.arrival.perilune_alt_km, 0)} unit="km" tone={tr.arrival.impact ? "bad" : undefined} />
              <Metric label="Lunar orbit insertion Δv" value={fmt(tr.arrival.loi_dv_ms, 0)} unit="m/s" />
              <Metric label="Ideal Δv margin after TLI" value={fmt(margin, 0)} unit="m/s" tone={margin == null ? undefined : margin >= 0 ? "good" : "bad"} />
            </div>
            <p className="muted">Margin = remaining ideal Δv minus TLI Δv; impulsive, no gravity or steering losses on the burn.</p>
            {tr.arrival.impact && <div className="note bad">This departure impacts the Moon.</div>}
            {!tr.reaches_moon && <div className="note warn">This departure does not reach the Moon's sphere of influence.</div>}
            {tr.ledger && <><h4>Δv budget to touchdown</h4><Ledger ledger={tr.ledger} /></>}
            <p className="muted">{tr.method}.</p>
            <details><summary>Model assumptions</summary><ul className="muted">{tr.assumptions.map((a: string) => <li key={a}>{a}</li>)}</ul></details>
          </>}
        </Panel>
      </div>
    </>
  );
}
