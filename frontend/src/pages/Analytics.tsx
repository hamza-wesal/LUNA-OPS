import { useEffect, useRef, useState } from "react";
import { get, useAsync } from "../api";
import { Panel, Markdown, Status } from "../components/ui";

const DOMAINS: Record<string, { tab: string; question: string }> = {
  rover: { tab: "Rover navigation", question: "Does planning the route around relay coverage improve the rover's connection? Real terrain, simulated rover and relays." },
  mission: { tab: "Rocket and relays", question: "How do vehicle design, injection errors and constellation size change the mission? All simulated." },
  orbit: { tab: "Earth orbit", question: "What is in orbit around Earth, where is it crowded, and how do passes and close approaches look? Real public catalogue." },
};

/** "outputs/rover/02_alt_inc_heatmap.png" -> "Alt inc heatmap" with the usual abbreviations spelled out. */
function title(path: string) {
  const words = path.split("/").pop()!.replace(/\.\w+$/, "").replace(/^\d+_/, "").split("_").join(" ")
    .replace(/\balt\b/, "altitude").replace(/\binc\b/, "inclination").replace(/\bdv\b/gi, "Δv").replace(/\bnsats\b/, "number of satellites")
    .replace(/\btli\b/i, "TLI").replace(/\bsocrates\b/i, "SOCRATES").replace(/\bvs\b/g, "vs.");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export default function Analytics() {
  const ex = useAsync(() => get("/api/experiments"), []);
  const [tab, setTab] = useState("rover");
  const [zoom, setZoom] = useState<number | null>(null);
  const d = ex.data?.domains.find((x: any) => x.domain === tab);
  const figures: string[] = d?.figures ?? [];
  const box = useRef<HTMLDialogElement>(null);
  useEffect(() => { const el = box.current; if (zoom !== null && el && !el.open) el.showModal(); }, [zoom]);
  const step = (k: number) => setZoom((z) => (z === null ? z : (z + k + figures.length) % figures.length));
  return (
    <>
      <div className="tabs">{Object.keys(DOMAINS).map((k) => <button key={k} className={tab === k ? "on" : ""} aria-pressed={tab === k} onClick={() => setTab(k)}>{DOMAINS[k].tab}</button>)}</div>
      <p className="question">{DOMAINS[tab].question}</p>
      <Status label="Reading experiment results…" loading={ex.loading} error={ex.error} />
      {d && <>
        <Panel title={`Figures (${figures.length})`} extra={<span className="muted">select a figure to enlarge</span>}>
          {figures.length === 0 && <div className="note warn">No figures yet. Run ./scripts/run_experiments.sh</div>}
          <div className="figures">{figures.map((f, i) => <button key={f} className="figure" onClick={() => setZoom(i)}><span>{title(f)}</span><img src={f} loading="lazy" alt={title(f)} /></button>)}</div>
        </Panel>
        <Panel title="Written findings">{d.summary_md ? <Markdown text={d.summary_md} /> : <div className="note warn">Not generated yet. Run ./scripts/run_experiments.sh</div>}</Panel>
        <Panel title="Data files and reproducibility">
          <p className="muted">Every number above comes from a script in <code>experiments/</code> run on stored configurations and cached inputs. Re-run with <code>{ex.data.reproduce}</code>. See <code>docs/reproducibility.md</code>.</p>
          <div className="links">{d.data.map((f: string) => <a key={f} href={f} target="_blank" rel="noreferrer">{f.replace("/outputs/", "")}</a>)}</div>
        </Panel>
      </>}
      {zoom !== null && figures[zoom] && <dialog ref={box} className="lightbox" aria-label={title(figures[zoom])} onClose={() => setZoom(null)}
        onClick={(e) => { if (e.target === e.currentTarget) setZoom(null); }}
        onKeyDown={(e) => { if (e.key === "ArrowRight") step(1); if (e.key === "ArrowLeft") step(-1); }}>
        <div className="row">
          <button onClick={() => step(-1)}>← Previous</button><button onClick={() => step(1)}>Next →</button>
          <b>{title(figures[zoom])}</b><span className="muted">{zoom + 1} / {figures.length}</span>
          <button autoFocus onClick={() => setZoom(null)}>Close (Esc)</button>
        </div>
        <img src={figures[zoom]} alt={title(figures[zoom])} />
      </dialog>}
    </>
  );
}
