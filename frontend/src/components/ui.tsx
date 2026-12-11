import { ReactNode, useEffect, useRef, useState } from "react";

// Plotly is by far the largest dependency: fetched only when the first chart is drawn.
let plotly: Promise<any> | undefined;
const loadPlotly = () => (plotly ??= import("plotly.js-dist-min").then((m: any) => m.default));

export function Panel({ title, extra, children, className = "" }: { title?: ReactNode; extra?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`panel ${className}`}>
      {title && <header><h3>{title}</h3><div className="row">{extra}</div></header>}
      <div className="panel-body">{children}</div>
    </section>
  );
}
export function Metric({ label, value, unit, tone }: { label: string; value: ReactNode; unit?: string; tone?: "good" | "warn" | "bad" }) {
  return (
    <div className={`metric ${tone ?? ""}`}>
      <span>{label}</span>
      <b>{value}{unit && <small> {unit}</small>}</b>
    </div>
  );
}
export function Status({ loading, error, label = "Computing…" }: { loading?: boolean; error?: string; label?: string }) {
  const [secs, setSecs] = useState(0);
  useEffect(() => {
    setSecs(0);
    if (!loading) return;
    const id = setInterval(() => setSecs((x) => x + 1), 1000);
    return () => clearInterval(id);
  }, [loading]);
  if (error) return <div className="note bad" role="alert">{error}</div>;
  if (!loading) return null;
  return <div className="note busy" role="status"><i className="spinner" />{label}{secs >= 3 && <span className="muted"> {secs} s{secs >= 6 ? " (the first run can take a while)" : ""}</span>}</div>;
}
/** Number box that can be emptied or half-typed without snapping back. Only values inside
 * [min, max] are passed on, so drawings keep the last valid value; leaving the box clamps it. */
export function NumInput({ value, onChange, min, max, ...rest }: { value: number; onChange: (v: number) => void; step?: number; min?: number; max?: number; "aria-label"?: string }) {
  const [text, setText] = useState(String(value));
  const [clamped, setClamped] = useState(false);
  useEffect(() => { setText((t) => (t !== "" && Number(t) === value ? t : String(value))); }, [value]);
  const inside = (v: number) => (min === undefined || v >= min) && (max === undefined || v <= max);
  const bad = text !== "" && !inside(Number(text));
  const range = max === undefined ? `at least ${min?.toLocaleString()}` : `${(min ?? 0).toLocaleString()} to ${max.toLocaleString()}`;
  return <>
    <input type="number" {...rest} min={min} max={max} value={text} aria-invalid={bad}
      onBlur={() => {
        const v = Number(text);
        if (text !== "" && Number.isFinite(v) && !inside(v)) {
          const c = Math.min(max ?? v, Math.max(min ?? v, v));
          onChange(c); setText(String(c)); setClamped(true);
        } else setText(String(value));
      }}
      onChange={(e) => { setText(e.target.value); setClamped(false); const v = Number(e.target.value); if (e.target.value !== "" && Number.isFinite(v) && inside(v)) onChange(v); }} />
    {(bad || clamped) && <small className="field-hint" role="status">{bad ? `Allowed: ${range}` : `Adjusted to fit ${range}`}</small>}
  </>;
}
export function Num({ label, value, onChange, step = 1, min, max }: { label: string; value: number; onChange: (v: number) => void; step?: number; min?: number; max?: number }) {
  return (
    <label className="field"><span>{label}</span>
      <NumInput value={value} step={step} min={min} max={max} onChange={onChange} />
    </label>
  );
}
export function Table({ cols, rows, onRow, selected, max = 360 }: { cols: string[]; rows: ReactNode[][]; onRow?: (i: number) => void; selected?: number; max?: number }) {
  return (
    <div className="table-wrap" style={{ maxHeight: max }} tabIndex={onRow ? undefined : 0}>
      <table>
        <thead><tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => (
          <tr key={i} className={`${onRow ? "click" : ""} ${selected === i ? "sel" : ""}`} onClick={() => onRow?.(i)}
            tabIndex={onRow ? 0 : undefined} aria-selected={onRow ? selected === i : undefined}
            onKeyDown={onRow ? (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onRow(i); } } : undefined}>
            {r.map((c, j) => <td key={j}>{c}</td>)}
          </tr>))}
        </tbody>
      </table>
    </div>
  );
}

/** Playback starts paused for people who ask for reduced motion. */
export const autoplay = () => !window.matchMedia("(prefers-reduced-motion: reduce)").matches;

export const SERIES = ["#56B4E9", "#E69F00", "#00b383", "#CC79A7", "#F0E442", "#D55E00"];

export function Plot({ data, layout = {}, height = 240 }: { data: any[]; layout?: any; height?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  // Parents re-render on every animation tick: only redraw when the content really changed.
  const signature = JSON.stringify([data, layout, height]);
  useEffect(() => {
    const axis = { gridcolor: "#1d2735", zerolinecolor: "#2a3749", linecolor: "#2a3749", automargin: true };
    const { xaxis, yaxis, yaxis2, ...rest } = layout;
    // Plotly 3 ignores plain-string titles: wrap them.
    const titled = (a: any) => (typeof a?.title === "string" ? { ...a, title: { text: a.title } } : a);
    let stale = false;
    loadPlotly().then((Plotly) => { if (!stale && ref.current) Plotly.react(ref.current, data, {
      height, margin: { l: 48, r: 14, t: layout.title ? 30 : 8, b: 36 }, colorway: SERIES,
      paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: { color: "#9fadc0", size: 11 },
      legend: { orientation: "h", y: 1.14 }, ...rest,
      xaxis: { ...axis, ...titled(xaxis) }, yaxis: { ...axis, ...titled(yaxis) }, ...(yaxis2 ? { yaxis2: { ...axis, ...titled(yaxis2) } } : {}),
    }, { displayModeBar: false, responsive: true }); });
    return () => { stale = true; };
  }, [signature]); // eslint-disable-line
  useEffect(() => { const el = ref.current!; return () => { plotly?.then((P) => P.purge(el)); }; }, []);
  return <div ref={ref} style={{ width: "100%", minWidth: 0, minHeight: height }} />;
}

/** Minimal markdown renderer for our own experiment summaries (no raw HTML). */
export function Markdown({ text }: { text: string }) {
  const inline = (s: string) => s.split(/(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g).map((p, i) =>
    p.startsWith("**") ? <b key={i}>{p.slice(2, -2)}</b> : /^\*[^*]+\*$/.test(p) ? <i key={i}>{p.slice(1, -1)}</i> : p.startsWith("`") ? <code key={i}>{p.slice(1, -1)}</code> : p);
  const lines = text.split("\n");
  const out: ReactNode[] = [];
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i];
    if (l.startsWith("|")) {
      const rows: string[][] = [];
      while (i < lines.length && lines[i].startsWith("|")) rows.push(lines[i++].split("|").slice(1, -1).map((c) => c.trim()));
      i--;
      const body = rows.filter((r) => !r.every((c) => /^:?-+:?$/.test(c)));
      out.push(<div className="table-wrap" key={i}><table><thead><tr>{body[0].map((c, j) => <th key={j}>{inline(c.replace(/(?<=\w)_(?=\w)/g, " "))}</th>)}</tr></thead>
        <tbody>{body.slice(1).map((r, k) => <tr key={k}>{r.map((c, j) => <td key={j}>{c === "True" ? "yes" : c === "False" ? "no" : inline(c)}</td>)}</tr>)}</tbody></table></div>);
    } else if (/^#{1,4} /.test(l)) out.push(<h4 key={i}>{l.replace(/^#+ /, "")}</h4>);
    else if (/^\s*[-*] /.test(l)) out.push(<li key={i}>{inline(l.replace(/^\s*[-*] /, ""))}</li>);
    else if (l.trim()) out.push(<p key={i}>{inline(l)}</p>);
  }
  return <div className="md">{out}</div>;
}
