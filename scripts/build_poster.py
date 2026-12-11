"""One-page A1 landscape poster rendered to PDF with system Chrome."""
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
S, O = f"file://{ROOT}/reports/screenshots", f"file://{ROOT}/outputs"
HTML = f"""<!doctype html><meta charset=utf-8><style>
@page{{size:841mm 594mm;margin:0}}*{{box-sizing:border-box}}
body{{margin:0;width:841mm;height:594mm;background:#0a0f17;color:#e2e8f0;font:21pt/1.4 'DejaVu Sans',sans-serif;padding:16mm}}
h1{{font-size:72pt;margin:0}}h1 span{{color:#4cc2d6}}.sub{{font-size:30pt;color:#8f9db2;margin:4mm 0 8mm}}
h2{{font-size:27pt;color:#4cc2d6;margin:0 0 3mm;border-bottom:2px solid #1f2a3a;padding-bottom:2mm;text-transform:uppercase;letter-spacing:.06em}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:9mm}}.box{{background:#141c29;border-radius:3mm;padding:7mm}}
img{{width:100%;border-radius:2mm;display:block;margin:3mm 0}}.stats{{display:grid;grid-template-columns:repeat(3,1fr);gap:4mm;margin:3mm 0}}
.s b{{display:block;font-size:40pt;color:#4cc2d6}}.s{{font-size:16pt;color:#8f9db2}}li{{margin-bottom:2mm}}ul{{padding-left:6mm;margin:0}}
table{{border-collapse:collapse;width:100%;font-size:18pt}}td,th{{border:1px solid #2a384c;padding:2mm}}th{{background:#1d4f5c}}
.warn{{color:#e0a84e}}.foot{{margin-top:8mm;font-size:16pt;color:#8f9db2}}</style>
<h1>LUNA<span>-OPS</span></h1>
<div class=sub>Live orbital intelligence and an autonomous lunar mission digital twin · integrated, reproducible, open</div>
<div class=grid>
<div class=box><h2>Live Earth orbit <span class=warn style="font-size:12pt">real data</span></h2>
<div class=stats><div class=s><b>21,795</b>objects (CelesTrak GP, 2026-12-08)</div><div class=s><b>19,788</b>in LEO</div><div class=s><b>0.03 s</b>to propagate all</div></div>
<img src="{S}/earth.png"><ul><li>OMM CSV, string IDs (largest 101581), SGP4, TEME to WGS-84 checked against Skyfield</li>
<li>Passes, Doppler (Δf ≈ −f·vᵣ/c), population heatmaps, SOCRATES rows</li><li>Propagated public elements, <b>not GPS telemetry</b>; no collision probability</li></ul></div>
<div class=box><h2>Rocket and relays <span class=warn style="font-size:12pt">simulated</span></h2>
<img src="{O}/mission/nominal_ascent.png"><ul><li>2-stage ascent: 195 × 205 km, ideal Δv 12,734 m/s, losses 868 / 22 / 607 m/s</li>
<li>TLI 3,150 m/s, 74 h; −0.5 m/s turns perilune 100 km into impact</li><li>3 relays (i = 52.85° to Earth orbit plane): 100 % site availability, ~6 handovers/day</li><li>1 relay: 74.4 %, longest gap 3.0 h</li></ul>
<img src="{S}/lunar.png"></div>
<div class=box><h2>Real lunar terrain and rover</h2>
<img src="{S}/rover.png"><ul><li>NASA LOLA Site01, 16 km, relief −517 to +1,958 m; matches independent GDR to 0.4 m median</li>
<li>~90 % of 5 m pixels interpolated; 50 m planning grid</li><li>A* = Dijkstra = networkx (1e-12); cost: slope, roughness, climb, shadow, relay link</li></ul></div>
</div><div class=grid style="margin-top:9mm">
<div class=box style="grid-column:span 2"><h2>Research question: does relay-aware routing help?</h2>
<div style="display:grid;grid-template-columns:1.2fr 1fr;gap:6mm"><img src="{O}/rover/comm_effect.png" style="background:#fff">
<table><tr><th>36 pairs × 3 departures</th><th>Linked-time change</th></tr>
<tr><td>Route, comm weight 20 (1 relay)</td><td>+0.58 pts [0.08, 1.18]</td></tr><tr><td>Route (2 relays)</td><td>+0.01 [−0.01, 0.04]</td></tr><tr><td>3 relays, 10° mask</td><td>0 (already 100 %)</td></tr>
<tr><td>Departure delay (1 relay)</td><td>+11.3 pts, +423 Wh</td></tr></table></div>
<p><b>Result:</b> no material gain from route shaping. Blackout reductions came with shorter, steeper routes and +1 to +80 Wh. Relay phase changes the whole site at once. Timing helps but costs waiting energy and is not like-for-like.</p></div>
<div class=box><h2>Limits and honesty</h2><ul><li>Educational; not flight-qualified</li><li>Assumed vehicle, rover and radio parameters</li><li>One 16 km site, Sun below 1° at the epoch</li>
<li>Relays hypothetical, Sun perturbation omitted</li><li>136 automated tests, fixed seeds, hashed inputs</li><li>Run: <code>python run.py</code> → 127.0.0.1:8000</li></ul></div></div>
<div class=foot>Sources: CelesTrak GP and SOCRATES; NASA PGDA LOLA 5 m; PDS LOLA GDR; JPL DE421; Vallado 2006; Barker 2021; Mazarico 2011; Ely 2005; Park 2026 (preprint); Chen 2025. Full bibliography in docs/research/references.bib.</div>"""


def main():
    out = ROOT / "reports" / "LUNA_OPS_Poster.pdf"
    html = ROOT / "reports" / "_poster.html"
    html.write_text(HTML)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        page = b.new_page()
        page.goto(f"file://{html}")
        page.pdf(path=str(out), width="841mm", height="594mm", print_background=True)
        b.close()
    html.unlink()
    print(out)


main()
