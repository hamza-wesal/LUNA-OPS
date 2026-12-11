import { Plot, Panel } from "./ui";
import { GROUPS, Mission, group } from "./AtlasTypes";

export default function AtlasCharts({ missions }: { missions: Mission[] }) {
  const flown = missions.filter((m) => m.outcome !== "planned");
  // End-of-mission impacts and discarded stages share a mission with another record: count missions once.
  const unique = flown.filter((m) => !/ (impact|LM ascent stage|S-IVB stage)$/.test(m.name) && !/^(Unidentified|Falcon 9)/.test(m.name));
  const years = Array.from({ length: 2026 - 1959 + 1 }, (_, i) => 1959 + i);
  const perYear = GROUPS.map(([g, color]) => ({
    type: "bar", name: g, x: years, marker: { color },
    y: years.map((y) => unique.filter((m) => group(m.country) === g && Number(m.date.slice(0, 4)) === y).length || null),
    hovertemplate: `%{x}: %{y} ${g}<extra></extra>`,
  }));
  const decades = [1950, 1960, 1970, 1980, 1990, 2000, 2010, 2020];
  const inDecade = (d: number) => unique.filter((m) => Math.floor(Number(m.date.slice(0, 4)) / 10) * 10 === d);
  const outcomes: [string, string, string][] = [["success", "Success", "#2FD3A0"], ["partial", "Partial", "#e0a84e"], ["failure", "Failure", "#e06a5f"]];
  const rates = outcomes.map(([key, name, color]) => ({
    type: "bar", name, x: decades.map((d) => `${d}s`), marker: { color },
    y: decades.map((d) => { const all = inDecade(d); return all.length ? (100 * all.filter((m) => m.outcome === key).length) / all.length : null; }),
    customdata: decades.map((d) => `${inDecade(d).filter((m) => m.outcome === key).length} of ${inDecade(d).length}`),
    hovertemplate: `%{x} ${name.toLowerCase()}: %{customdata}<extra></extra>`,
  }));
  const surface = flown.filter((m) => ["landing", "crewed landing", "rover"].includes(m.type) || (m.type === "impact" && m.outcome === "failure"));
  const landers = GROUPS.map(([g]) => ({ g, ok: surface.filter((m) => group(m.country) === g && m.type !== "impact").length, lost: surface.filter((m) => group(m.country) === g && m.type === "impact").length })).filter((r) => r.ok + r.lost);
  return (
    <div className="at-charts">
      <Panel title="Missions per year, by country">
        <Plot data={perYear} height={260} layout={{ barmode: "stack", bargap: 0.15, legend: { orientation: "h", y: -0.18 }, yaxis: { title: "missions" } }} />
      </Panel>
      <Panel title="Outcome by decade (% of missions)">
        <Plot data={rates} height={260} layout={{ barmode: "stack", legend: { orientation: "h", y: -0.18 }, yaxis: { range: [0, 100], ticksuffix: "%" } }} />
      </Panel>
      <Panel title="Landing record: down intact vs. crashed or lost">
        <Plot height={260} layout={{ barmode: "stack", legend: { orientation: "h", y: -0.18 } }} data={[
          { type: "bar", orientation: "h", name: "Landed (incl. tipped over)", y: landers.map((r) => r.g), x: landers.map((r) => r.ok), marker: { color: "#2FD3A0" } },
          { type: "bar", orientation: "h", name: "Crashed or lost on descent", y: landers.map((r) => r.g), x: landers.map((r) => r.lost), marker: { color: "#e06a5f" } },
        ]} />
      </Panel>
      <p className="muted at-chartnote">Counts cover the missions listed in this atlas (completed ones only). Several early launch failures that never left Earth's vicinity are not included, so true historical success rates, especially for the 1950s and 1960s, were lower.</p>
    </div>
  );
}
