import { useEffect, useState } from "react";
import { cached, get, post, useAsync, fmt } from "../api";
import { Panel, Metric, Plot, Table, Status, Num, SERIES } from "../components/ui";

const RE = 6378.137;
const circle = (r: number, n = 361) => ({ x: Array.from({ length: n }, (_, i) => r * Math.cos((i / (n - 1)) * 2 * Math.PI)), y: Array.from({ length: n }, (_, i) => r * Math.sin((i / (n - 1)) * 2 * Math.PI)) });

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

  const simulate = async (v: any, alt = target) => {
    setBusy(true); setError(undefined);
    try { setSim({ ...(await post("/api/rocket/simulate", { vehicle: v, target_alt_km: alt })), target_alt_km: alt, payload: v.payload_kg }); }
    catch (e: any) { setError(e.message); setSim(undefined); }
    finally { setBusy(false); }
  };
  useEffect(() => { if (def.data) { const v = structuredClone(def.data); setVehicle(v); simulate(v); } }, [def.data]); // eslint-disable-line
  // The transfer always departs from the orbit of the ascent run shown above.
  const orbitOk = !!sim?.orbit.achieved;
  const transfer = useAsync(async () => orbitOk ? get(`/api/transfer?parking_alt_km=${sim.target_alt_km}&dv_offset_ms=${offset}&perilune_alt_km=${perilune}&payload_kg=${sim.payload}&remaining_dv_ms=${Math.max(0, sim.dv.remaining_ms)}`) : null, [sim, offset, perilune]);

  if (!vehicle) return <Status loading={def.loading} error={def.error} />;
  const setStage = (i: number, k: string, v: any) => setVehicle({ ...vehicle, stages: vehicle.stages.map((s: any, j: number) => (j === i ? { ...s, [k]: v } : s)) });
  const o = sim?.orbit, tr = orbitOk ? transfer.data : undefined;
  const margin = sim?.dv?.remaining_ms != null && tr ? sim.dv.remaining_ms - tr.dv_tli_ms : null;
  return (
    <>
      <div className="split">
        <Panel title={<>Vehicle configuration <span className="tag sim">ASSUMED VALUES</span></>}
          extra={<><button onClick={() => { const v = structuredClone(def.data); setVehicle(v); simulate(v); }}>Reset</button><button className="primary" disabled={busy} onClick={() => simulate(vehicle)}>{busy ? "Integrating…" : "Simulate ascent"}</button></>}>
          <div className="toolbar">
            <Num label="Payload kg" value={vehicle.payload_kg} step={100} min={0} onChange={(v) => setVehicle({ ...vehicle, payload_kg: v })} />
            <Num label="Fairing kg" value={vehicle.fairing_kg} step={50} onChange={(v) => setVehicle({ ...vehicle, fairing_kg: v })} />
            <Num label="Fairing sep. km" value={vehicle.fairing_jettison_alt_km} step={5} onChange={(v) => setVehicle({ ...vehicle, fairing_jettison_alt_km: v })} />
            <Num label="Parking alt km" value={target} step={10} min={160} max={1000} onChange={setTarget} />
          </div>
          <div className="table-wrap"><table><thead><tr><th>Stage</th><th>Dry kg</th><th>Propellant kg</th><th>Thrust kN</th><th>Isp s</th><th>Burn s</th><th /></tr></thead><tbody>
            {vehicle.stages.map((s: any, i: number) => (
              <tr key={i}><td>{s.name ?? i + 1}</td>
                {["dry_kg", "prop_kg", "thrust_kN", "isp_s"].map((k) => <td key={k}><input type="number" value={s[k]} onChange={(e) => setStage(i, k, Number(e.target.value))} /></td>)}
                <td className="mono">{fmt((s.prop_kg * s.isp_s * 9.80665) / (s.thrust_kN * 1000), 0)}</td>
                <td>{vehicle.stages.length > 1 && <button onClick={() => setVehicle({ ...vehicle, stages: vehicle.stages.filter((_: any, j: number) => j !== i) })}>×</button>}</td></tr>))}
          </tbody></table></div>
          {vehicle.stages.length < 5 && <button onClick={() => setVehicle({ ...vehicle, stages: [...vehicle.stages, { ...vehicle.stages.at(-1), name: `Stage ${vehicle.stages.length + 1}` }] })}>+ Add stage</button>}
          <Status error={error} />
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
            <ul className="muted">{sim.assumptions.map((a: string) => <li key={a}>{a}</li>)}</ul>
          </>}
        </Panel>
        <Panel title="Ascent trajectory and staging">
          {sim && <>
            <Plot height={340} data={[
              { ...circle(RE), name: "Earth surface", line: { color: SERIES[0], width: 1 } },
              { ...circle(RE + target), name: "target orbit", line: { color: "#5b6b80", dash: "dot", width: 1 } },
              { x: sim.series.x_km, y: sim.series.y_km, name: "vehicle", line: { color: SERIES[1], width: 3 } },
            ]} layout={{ xaxis: { range: [Math.min(...sim.series.x_km) - 150, Math.max(...sim.series.x_km) + 150] }, yaxis: { scaleanchor: "x", range: [Math.min(...sim.series.y_km) - 200, Math.max(...sim.series.y_km) + 400] } }} />
            <Table max={220} cols={["T+ s", "Event", "Altitude km", "Velocity m/s"]} rows={sim.events.map((e: any) => [fmt(e.t_s, 0), e.name, fmt(e.alt_km), fmt(e.vel_ms, 0)])} />
          </>}
        </Panel>
      </div>
      {sim && <AscentPlots sim={sim} />}
      <div className="split">
        <Panel title="Translunar transfer" extra={<span className="tag sim">PLANAR SIMPLIFIED MODEL</span>}>
          <div className="toolbar">
            <label className="field grow"><span>TLI Δv offset: {offset} m/s</span><input type="range" min={-30} max={60} step={0.5} value={offset} onChange={(e) => setOffset(Number(e.target.value))} /></label>
            <Num label="Target perilune km" value={perilune} min={10} step={10} onChange={setPerilune} />
          </div>
          <Status loading={transfer.loading} error={transfer.error} />
          {sim && !orbitOk && <div className="note bad">The ascent above did not reach orbit, so there is no transfer to show.</div>}
          {sim && sim.target_alt_km !== target && <div className="note warn">Parking altitude changed: press “Simulate ascent” to update both ascent and transfer.</div>}
          {tr && <><TransferPlot tr={tr} /><p className="muted">Inertial Earth-centred frame. The path continues past perilune as an unpowered flyby; the insertion burn is not applied to the drawn trajectory.</p></>}
        </Panel>
        <Panel title="Departure and arrival">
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
            <ul className="muted">{tr.assumptions.map((a: string) => <li key={a}>{a}</li>)}</ul>
          </>}
        </Panel>
      </div>
    </>
  );
}
