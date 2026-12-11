import { useEffect, useState } from "react";
import { get, useAsync, fmt, shortUtc, ago } from "../api";
import { Panel, Metric, Status } from "./ui";

const STATE_TEXT: Record<string, string> = { live: "Live", partial: "Partly live", cached: "Stored copy", offline: "Offline: stored copy", unavailable: "Unavailable" };
const LEVEL: Record<string, [string, "good" | "warn" | "bad" | undefined]> = { quiet: ["Quiet", "good"], caution: ["Caution", "warn"], hold: ["Hold", "bad"], unknown: ["Unknown", undefined] };

/** Present space weather from NOAA. It describes now, not the simulated mission dates. */
export default function Conditions() {
  const [tick, setTick] = useState(0);
  useEffect(() => { const id = setInterval(() => setTick((t) => t + 1), 300_000); return () => clearInterval(id); }, []);
  const w = useAsync(() => get("/api/spaceweather"), [tick]);
  const d = w.data;
  const v = (name: string) => d?.feeds[name].value;
  // A value that is not from the current fetch is marked as old next to its label.
  const label = (text: string, name: string) => (d && v(name) && d.feeds[name].state !== "live" ? `${text} (stored)` : text);
  const [word, tone] = LEVEL[d?.surface.level ?? "unknown"];
  return (
    <Panel title="Space weather now: surface operations conditions"
      extra={d && <><span className={`chip ${d.state === "live" ? "good" : "warn"}`}>{STATE_TEXT[d.state]}</span><span className="muted">retrieved {ago(d.retrieved_utc)}</span><button onClick={() => setTick((t) => t + 1)} disabled={w.loading}>Check again</button></>}>
      <Status label="Asking NOAA for current conditions…" loading={w.loading && !d} error={w.error} />
      {d && <>
        <div className="metrics weather">
          <Metric label="Radiation flag" value={word} tone={tone} />
          <Metric label={label("Protons ≥10 MeV", "protons")} value={v("protons") ? fmt(v("protons").flux_pfu, 2) : "—"} unit="pfu" />
          <Metric label={label("Solar X-ray class", "xray")} value={v("xray")?.current_class ?? "—"} />
          <Metric label={label("Planetary Kp index", "kp")} value={v("kp") ? fmt(v("kp").kp, 1) : "—"} unit="of 9" />
          <Metric label={label("Solar wind speed", "wind")} value={v("wind") ? fmt(v("wind").speed_kms, 0) : "—"} unit="km/s" />
          <Metric label={label("Magnetic field Bz", "mag")} value={v("mag") ? fmt(v("mag").bz_nt, 0) : "—"} unit="nT" />
        </div>
        <p>{d.surface.text}</p>
        {v("alerts")?.length > 0 && <details><summary>{v("alerts").length} recent NOAA messages</summary>
          <ul className="muted">{v("alerts").map((a: any) => <li key={a.issued_utc + a.headline}>{shortUtc(a.issued_utc)}: {a.headline}</li>)}</ul></details>}
        <p className="muted">Source: <a href={d.source.url} target="_blank" rel="noreferrer">{d.source.name}</a>. Protons are measured by GOES satellites near Earth, not at the Moon. The quiet / caution / hold flag is a simple rule of this project using NOAA’s storm thresholds (10 and 100 pfu); it is not operational advice and does not feed the simulation.</p>
      </>}
    </Panel>
  );
}
