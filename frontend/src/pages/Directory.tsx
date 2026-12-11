import { useEffect, useState } from "react";
import { ENTRIES, LEARN, CHECKED, UNREACHED } from "../data/directory";
import "./directory.css";

const CATS: [string, string][] = [["agency", "Agencies"], ["launch", "Launch"], ["satellites", "Satellites"], ["lunar", "Lunar"], ["stations", "Stations"],
  ["data", "Data & research"], ["propulsion", "Propulsion"], ["startups", "Startups"]];
const PAGE = 24;
const countries = [...new Set(ENTRIES.map((e) => e[1]))].sort();
const Ext = ({ href, children, className }: { href: string; children: React.ReactNode; className?: string }) =>
  <a className={className} href={href} target="_blank" rel="noopener noreferrer">{children}</a>;

export default function Directory() {
  const [q, setQ] = useState("");
  const [country, setCountry] = useState("");
  const [cat, setCat] = useState("");
  const [limit, setLimit] = useState(PAGE);
  useEffect(() => setLimit(PAGE), [q, country, cat]);
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  const matched = ENTRIES.filter((e) => (!country || e[1] === country) && words.every((w) => `${e[0]} ${e[1]} ${e[3]}`.toLowerCase().includes(w)));
  const shown = matched.filter((e) => !cat || e[2] === cat).sort((a, b) => a[0].localeCompare(b[0]));
  return (
    <div className="dir">
      <details className="dir-start" open={window.innerWidth > 700}>
        <summary>Start here: careers, open data and free courses</summary>
        <div className="dir-learn">
          {[...new Set(LEARN.map((l) => l[0]))].map((group) => <section key={group}><h3>{group}</h3>
            <ul>{LEARN.filter((l) => l[0] === group).map((l) => <li key={l[3]}><Ext href={l[3]}>{l[1]}</Ext><span>{l[2]}</span></li>)}</ul></section>)}
        </div>
      </details>
      <div className="dir-filters">
        <input type="search" placeholder={`Search ${ENTRIES.length} organisations…`} aria-label="Search the directory" value={q} onChange={(e) => setQ(e.target.value)} />
        <select aria-label="Country or region" value={country} onChange={(e) => setCountry(e.target.value)}>
          <option value="">All countries and regions</option>
          {countries.map((c) => <option key={c}>{c}</option>)}
        </select>
      </div>
      <div className="dir-cats" role="group" aria-label="Category">
        {[["", "All"], ...CATS].map(([id, name]) => <button key={id} className={cat === id ? "on" : ""} aria-pressed={cat === id} onClick={() => setCat(id)}>
          {name} <small>{matched.filter((e) => !id || e[2] === id).length}</small></button>)}
      </div>
      <p className="muted" role="status">{shown.length} shown. Links open the organisation's own site in a new tab; checked {CHECKED}. Descriptions are short summaries we have not individually source-checked.</p>
      {!shown.length && <div className="note">Nothing matches. <button onClick={() => { setQ(""); setCountry(""); setCat(""); }}>Clear filters</button></div>}
      <ul className="dir-grid">
        {shown.slice(0, limit).map(([name, where, c, line, url]) => <li key={name}>
          <Ext className="dir-card" href={url}>
            <b>{name} <span aria-hidden>↗</span></b>
            <p>{line}</p>
            <span className="dir-meta"><em>{where}</em><em>{CATS.find((x) => x[0] === c)?.[1]}</em>{UNREACHED.has(url) && <em>link failed our check</em>}</span>
          </Ext></li>)}
      </ul>
      {shown.length > limit && <button className="dir-more" onClick={() => setLimit(limit + PAGE * 2)}>Show more ({shown.length - limit} left)</button>}
    </div>
  );
}
