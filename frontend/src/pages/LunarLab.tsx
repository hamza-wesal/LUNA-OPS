import { useEffect, useState } from "react";
import { cached, post, useAsync, fmt, hms, download, csv } from "../api";
import MoonGlobe from "../components/MoonGlobe";
import { Panel, Metric, Plot, Table, Status, Num, NumInput, SERIES, autoplay } from "../components/ui";

/** Evenly phased set in the elliptical family of the default scenario (3 = the scenario itself). */
const preset = (n: number, base: any, inc: number) => ({
  ...base,
  satellites: Array.from({ length: n }, (_, i) => ({ ...base.satellites[0], id: `LR-${i + 1}`, inc_deg: inc, raan_deg: (i % 2) * 90, mean_anomaly_deg: Math.round((360 * i) / n) })),
});

export default function LunarLab() {
  const config = useAsync(() => cached("/api/config"), []);
  const [cfg, setCfg] = useState<any>();
  const [applied, setApplied] = useState<any>();
  const [step, setStep] = useState(0);
  const [playing, setPlaying] = useState(autoplay);
  const [sweep, setSweep] = useState<{ busy?: boolean; error?: string }>({});
  const [compare, setCompare] = useState<any[]>();
  useEffect(() => { if (config.data) { setCfg(structuredClone(config.data.constellation)); setApplied(config.data.constellation); } }, [config.data]);
  const orbits = useAsync(async () => (applied ? post("/api/lunar/propagate", { config: applied, duration_h: 24, step_s: 300 }) : null), [applied]);
  const cover = useAsync(async () => (applied ? post("/api/lunar/coverage", { config: applied, duration_h: 72, step_s: 300 }) : null), [applied]);
  const n = orbits.data?.t_s.length ?? 1;
  useEffect(() => {
    if (!playing) return;
    const id = setInterval(() => setStep((s) => (s + 1) % n), 100);
    return () => clearInterval(id);
  }, [playing, n]);
  if (!cfg) return <Status label="Loading the scenario…" loading={config.loading} error={config.error} />;

  const c = cover.data;
  const setSat = (i: number, k: string, v: number) => setCfg({ ...cfg, satellites: cfg.satellites.map((s: any, j: number) => (j === i ? { ...s, [k]: v } : s)) });
  const runCompare = async () => {
    const rows: any[] = [];
    setSweep({ busy: true });
    try {
      for (const k of [1, 2, 3, 4, 6]) for (const inc of [52.85, 90]) {
        const r = await post("/api/lunar/coverage", { config: preset(k, applied, inc), duration_h: 72, step_s: 300 });
        rows.push({ k, inc, a: r.availability_pct, gap: r.longest_gap_s, h: r.handovers.length / 3 });
        setCompare([...rows]);
      }
      setSweep({});
    } catch (e: any) { setSweep({ error: e.message }); }
  };
  // The two runs cover different spans; report each satellite once, at its earliest impact.
  const impacts = new Map<string, number>();
  for (const x of [...(orbits.data?.impacts ?? []), ...(c?.impacts ?? [])]) impacts.set(x.id, Math.min(x.t_s, impacts.get(x.id) ?? Infinity));
  const exportCsv = () => {
    const ids = Object.keys(c.timeline.el_deg);
    download("lunar-relay-coverage-simulated.csv", csv(["hours_since_surface_epoch", "visible_relays", "active_relay", ...ids.map((id) => `${id}_elevation_deg`)],
      c.timeline.t_s.map((t: number, i: number) => [t / 3600, c.timeline.visible_count[i], c.timeline.active_sat[i], ...ids.map((id) => c.timeline.el_deg[id][i])])));
  };
  const keys = ["alt_peri_km", "alt_apo_km", "inc_deg", "raan_deg", "argp_deg", "mean_anomaly_deg"];
  return (
    <>
      {impacts.size > 0 && !orbits.loading && !cover.loading && <div className="note bad" role="alert">
        {[...impacts].map(([id, t]) => `${id} hits the Moon about ${fmt(t / 3600)} h after the start`).join("; ")}. Its orbit is not usable: raise the low point or change the orbit, then press Apply.
      </div>}
      <div className="split wide">
        <Panel className="viewport" title={<>Lunar relay constellation <span className="tag sim">HYPOTHETICAL · NOT DEPLOYED</span></>}
          >
          <div className="stage-wrap tall">
            <MoonGlobe sats={orbits.data?.satellites} index={step} site={c?.site} grid={c?.grid} mask={applied?.mask_deg} />
            <div className="overlay-legend">{applied.satellites.map((s: any, i: number) => <span key={s.id}><i style={{ background: SERIES[i % SERIES.length] }} />{s.id}</span>)}<span><i style={{ background: "#ff5d73" }} />rover site</span><span>solid line = in view now</span></div>
            <Status label="Propagating relay orbits…" loading={orbits.loading || cover.loading} error={orbits.error || cover.error} />
          </div>
          <div className="timebar">
            <button onClick={() => setPlaying(!playing)}>{playing ? "Pause" : "Play"}</button>
            <input type="range" aria-label="Time since surface epoch" min={0} max={n - 1} value={step} onChange={(e) => { setPlaying(false); setStep(Number(e.target.value)); }} />
            <span className="mono">T+{hms((orbits.data?.t_s[step] ?? 0))} from surface epoch</span>
          </div>
        </Panel>
        <Panel title="Coverage of the exploration site (72 h)" extra={c && <><button onClick={exportCsv}>Export CSV</button><button onClick={() => download("lunar-relay-coverage-simulated.json", JSON.stringify({ note: "Simulated, hypothetical relays", config: applied, coverage: c }), "application/json")}>JSON</button></>}>
          <Status label="Computing 72 h of coverage…" loading={cover.loading} />
          {c && <>
            <div className="metrics two">
              <Metric label="Geometric availability" value={fmt(c.availability_pct)} unit="%" tone={c.availability_pct > 99 ? "good" : "warn"} />
              <Metric label="Longest gap" value={fmt(c.longest_gap_s / 60, 0)} unit="min" />
              <Metric label="Coverage gaps" value={c.gaps.length} />
              <Metric label="Handovers" value={c.handovers.length} />
              <Metric label="Elevation mask" value={c.mask_deg} unit="°" />
              <Metric label="Site" value={`${fmt(c.site.lat, 2)}°, ${fmt(c.site.lon, 1)}°`} />
            </div>
            <Plot height={180} data={[{ x: c.timeline.t_s.map((t: number) => t / 3600), y: c.timeline.visible_count, line: { shape: "hv" }, name: "visible relays" }]} layout={{ yaxis: { title: "relays", dtick: 1, rangemode: "tozero" }, xaxis: { title: "hours" } }} />
            <Plot height={200} data={Object.entries(c.timeline.el_deg).map(([id, el]: any, i) => ({ x: c.timeline.t_s.map((t: number) => t / 3600), y: el, name: id, line: { color: SERIES[i % SERIES.length], width: 1.2 } }))}
              layout={{ yaxis: { title: "elevation °" }, shapes: [{ type: "line", xref: "paper", x0: 0, x1: 1, y0: c.mask_deg, y1: c.mask_deg, line: { color: "#d9645a", dash: "dot" } }] }} />
            <p className="muted">Geometric line of sight over a smooth sphere. Terrain obstruction and link budget are applied in the rover lab.</p>
          </>}
        </Panel>
      </div>
      <div className="split">
        <Panel title="Constellation designer" extra={<>{JSON.stringify(cfg) !== JSON.stringify(applied) && <span className="chip warn">not applied yet</span>}<button className="primary" onClick={() => { setApplied(structuredClone(cfg)); setStep(0); setCompare(undefined); }}>Apply</button></>}>
          <div className="toolbar">
            <Num label="Elevation mask °" value={cfg.mask_deg} min={0} max={80} onChange={(v) => setCfg({ ...cfg, mask_deg: v })} />
            {[1, 2, 3, 4, 6].map((k) => <button key={k} onClick={() => setCfg(k === 3 && config.data ? structuredClone(config.data.constellation) : preset(k, cfg, cfg.satellites[0].inc_deg))}>{k} sat</button>)}
          </div>
          <div className="table-wrap"><table><thead><tr><th>ID</th><th>Peri km</th><th>Apo km</th><th>Inc °</th><th>RAAN °</th><th>Arg. peri °</th><th>Mean anom. °</th></tr></thead><tbody>
            {cfg.satellites.map((s: any, i: number) => <tr key={i}><td>{s.id}</td>{keys.map((k) => <td key={k}><NumInput aria-label={`${s.id} ${k.replace(/_/g, " ")}`} value={s[k]} onChange={(v) => setSat(i, k, v)} /></td>)}</tr>)}
          </tbody></table></div>
          <p className="muted">Moon-centred numerical propagation (never SGP4) with Earth gravity, J2 and C22. Inclination is measured from the Earth’s orbit plane: the default 52.85° with e = 0.63 stays bounded for a year in this model (Sun and higher gravity terms are not included). Other values drift.</p>
        </Panel>
        <Panel title="Constellation comparison" extra={<button disabled={sweep.busy} onClick={runCompare}>{sweep.busy ? `Running ${compare?.length ?? 0} / 10…` : "Run size × inclination sweep"}</button>}>
          <Table cols={["Satellites", "Inclination °", "Site availability %", "Longest gap min", "Handovers / day"]}
            rows={(compare ?? []).map((r) => [r.k, r.inc, fmt(r.a), fmt(r.gap / 60, 0), fmt(r.h)])} />
          <Status error={sweep.error} />
          {!compare && <div className="note">Runs ten 72 h coverage simulations with evenly phased satellites.</div>}
        </Panel>
      </div>
    </>
  );
}
