import { useState } from "react";
import { get, useAsync } from "../api";
import { Panel, Markdown, Status } from "../components/ui";

const TITLES: Record<string, string> = { orbit: "Earth orbital experiments (real catalogue)", mission: "Rocket and lunar constellation experiments (simulation)", rover: "Rover navigation experiments (real DEM, simulated rover and relays)" };

export default function Analytics() {
  const ex = useAsync(() => get("/api/experiments"), []);
  const [tab, setTab] = useState("rover");
  const [zoom, setZoom] = useState<string>();
  const d = ex.data?.domains.find((x: any) => x.domain === tab);
  return (
    <>
      <div className="tabs">{["rover", "mission", "orbit"].map((k) => <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{TITLES[k]}</button>)}</div>
      <Status loading={ex.loading} error={ex.error} />
      {d && <div className="split">
        <Panel title="Measured results"><div className="scroll">{d.summary_md ? <Markdown text={d.summary_md} /> : <div className="note warn">Not generated yet. Run ./scripts/run_experiments.sh</div>}</div></Panel>
        <Panel title="Figures"><div className="scroll figures">{d.figures.map((f: string) => <figure key={f} onClick={() => setZoom(f)}><img src={f} loading="lazy" alt={f} /><figcaption>{f.split("/").pop()}</figcaption></figure>)}</div></Panel>
      </div>}
      {d && <Panel title="Reproducibility">
        <p className="muted">Every number above comes from a script in <code>experiments/</code> run on stored configurations and cached inputs. Re-run with <code>{ex.data.reproduce}</code>. See <code>docs/reproducibility.md</code>.</p>
        <div className="links">{d.data.map((f: string) => <a key={f} href={f} target="_blank" rel="noreferrer">{f.replace("/outputs/", "")}</a>)}</div>
      </Panel>}
      {zoom && <div className="lightbox" onClick={() => setZoom(undefined)}><img src={zoom} alt={zoom} /></div>}
    </>
  );
}
