"""Build reports/LUNA_OPS_Presentation.pptx from real screenshots and experiment outputs."""
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
SHOT, OUT = ROOT / "reports" / "screenshots", ROOT / "outputs"
BG, PANEL, TEXT, MUTED, ACCENT, WARN = (RGBColor(0x0A, 0x0F, 0x17), RGBColor(0x14, 0x1C, 0x29), RGBColor(0xE2, 0xE8, 0xF0),
                                        RGBColor(0x8F, 0x9D, 0xB2), RGBColor(0x4C, 0xC2, 0xD6), RGBColor(0xE0, 0xA8, 0x4E))
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)


def text(slide, x, y, w, h, content, size=16, color=TEXT, bold=False, align=None):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    items = content if isinstance(content, list) else [content]
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = item
        p.font.size, p.font.bold, p.font.color.rgb = Pt(size), bold, color
        p.space_after = Pt(size * 0.45)
        if align:
            p.alignment = align
    return box


def image(slide, path, x, y, w, h):
    iw, ih = Image.open(path).size
    scale = min(w / iw, h / ih)
    slide.shapes.add_picture(str(path), Inches(x + (w - iw * scale) / 2), Inches(y + (h - ih * scale) / 2), Inches(iw * scale), Inches(ih * scale))


def new(title, tag=None):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = BG
    text(s, 0.6, 0.35, 11.2, 0.9, title, 30, TEXT, True)
    bar = s.shapes.add_shape(1, Inches(0.6), Inches(1.15), Inches(1.2), Emu(38000))
    bar.fill.solid(); bar.fill.fore_color.rgb = ACCENT; bar.line.fill.background()
    if tag:
        text(s, 11.0, 0.45, 1.9, 0.4, tag, 11, WARN if "SIM" in tag else ACCENT, True, PP_ALIGN.RIGHT)
    text(s, 0.6, 7.05, 12, 0.3, "LUNA-OPS · educational research software · not flight-qualified", 9, MUTED)
    return s


def bullets(s, items, x=0.6, y=1.5, w=5.6, size=17):
    text(s, x, y, w, 5.3, ["•  " + i for i in items], size)


def stat(s, x, y, value, label, w=2.9):
    card = s.shapes.add_shape(1, Inches(x), Inches(y), Inches(w), Inches(1.25))
    card.fill.solid(); card.fill.fore_color.rgb = PANEL; card.line.fill.background()
    text(s, x + 0.15, y + 0.08, w - 0.3, 0.7, value, 28, ACCENT, True)
    text(s, x + 0.15, y + 0.78, w - 0.3, 0.45, label, 12, MUTED)


# 1
s = prs.slides.add_slide(prs.slide_layouts[6]); s.background.fill.solid(); s.background.fill.fore_color.rgb = BG
image(s, SHOT / "rover.png", 6.2, 0.8, 6.9, 5.6)
text(s, 0.7, 1.7, 5.4, 1.2, "LUNA-OPS", 54, TEXT, True)
text(s, 0.7, 2.9, 5.4, 1.6, "Live orbital intelligence and an autonomous lunar mission digital twin", 22, ACCENT)
text(s, 0.7, 4.7, 5.4, 1.2, ["The future of autonomous lunar exploration:", "getting there, staying connected, and moving safely."], 15, MUTED)
text(s, 0.7, 6.8, 11, 0.3, "Software of 2026-12-09 · every number in this deck comes from a stored script run", 10, MUTED)
# 2
s = new("Existing space infrastructure", "REAL DATA")
stat(s, 0.6, 1.5, "21,795", "catalogued objects in downloaded CelesTrak groups"); stat(s, 3.7, 1.5, "19,788", "in low Earth orbit")
stat(s, 0.6, 2.95, "11,165", "Starlink satellites"); stat(s, 3.7, 2.95, "2,696", "debris pieces (3 fragmentation clouds only)")
bullets(s, ["GP elements retrieved 2026-12-08 22:50 UTC; median age 11.4 h", "SGP4 propagation, not GPS telemetry", "Six-digit catalogue numbers handled; largest ID 101581"], y=4.5, w=6)
image(s, OUT / "orbit" / "01_population.png", 6.9, 1.5, 6.0, 5.2)
# 3
s = new("Research problem")
bullets(s, ["Lunar south-pole missions need launch, relays and rover autonomy to work together", "Tools study them separately; couplings are assumed, rarely tested",
            "Question: does jointly optimising rover motion and orbital relay availability improve mission-level connectivity and resource efficiency?",
            "We did not assume the answer is yes. A full-coverage control and paired statistics can show no effect."], w=12, size=21)
# 4
s = new("LUNA-OPS architecture")
for i, (t, d, c) in enumerate([("Earth orbit", "CelesTrak GP, SGP4, passes, conjunctions", ACCENT), ("Rocket", "Ascent, staging, translunar transfer", WARN),
                               ("Lunar relays", "Moon-centred orbits, coverage, handovers", WARN), ("Rover", "Real LOLA DEM, A*, energy, link", ACCENT)]):
    card = s.shapes.add_shape(1, Inches(0.6 + i * 3.1), Inches(1.6), Inches(2.9), Inches(1.7)); card.fill.solid(); card.fill.fore_color.rgb = PANEL; card.line.fill.background()
    text(s, 0.75 + i * 3.1, 1.7, 2.6, 0.5, t, 20, c, True); text(s, 0.75 + i * 3.1, 2.3, 2.6, 1.0, d, 13, MUTED)
bullets(s, ["Python services behind a frozen JSON interface; FastAPI on localhost", "React, TypeScript, Three.js, Plotly dashboard with six pages",
            "Real Earth data and the simulated lunar constellation share no propagator", "80 automated tests; CPU only; no accounts or paid services"], y=3.8, w=12, size=18)
# 5
s = new("Live Earth orbital intelligence", "REAL DATA · SGP4")
image(s, SHOT / "earth.png", 0.5, 1.4, 8.4, 5.5)
bullets(s, ["21,795 objects drawn as one point cloud", "Click for state vector, elements, provenance", "Passes, Doppler, population heatmaps", "SOCRATES rows shown unchanged; educational screen, no collision probability",
            "Says: latest public elements propagated to UTC"], x=9.0, y=1.5, w=4.0, size=14)
# 6
s = new("Rocket mission design", "SIMULATED")
image(s, OUT / "mission" / "nominal_ascent.png", 0.5, 1.4, 7.4, 5.5)
bullets(s, ["Illustrative 2-stage vehicle, 4 t payload", "195 × 205 km orbit at 7,784 m/s", "Ideal Δv 12,734 m/s; gravity, drag, steering losses 868 / 22 / 607 m/s",
            "TLI 3,150 m/s, 74 h flight (Hohmann 3,131 m/s)", "-0.5 m/s TLI error: perilune 100 km becomes impact"], x=8.1, y=1.5, w=4.9, size=14)
# 7
s = new("Lunar relay satellites", "HYPOTHETICAL")
image(s, SHOT / "lunar.png", 0.5, 1.4, 8.4, 5.5)
bullets(s, ["3 relays, 500 × 8,000 km, i = 52.85° (to Earth orbit plane)", "100 % site availability at 10° mask; ~6 handovers/day", "1 relay: 74.4 % available, longest gap 3.0 h",
            "Moon-centred Kepler; Earth tides not modelled"], x=9.0, y=1.5, w=4.0, size=14)
# 8
s = new("Real lunar elevation data", "REAL LOLA")
image(s, OUT / "rover" / "terrain_overlays.png", 0.5, 1.4, 8.0, 5.5)
bullets(s, ["NASA PGDA LOLA Site01, 16 km square near 89.46°S", "Relief -517 to +1,958 m", "Matches independent 240 m GDR: median 0.4 m", "~90 % of 5 m pixels interpolated; planning grid 50 m",
            "Slope, roughness, hazards, DE421 Sun, ray-marched horizons"], x=8.7, y=1.5, w=4.4, size=14)
# 9
s = new("Autonomous rover navigation", "REAL DEM · SIMULATED ROVER")
image(s, SHOT / "rover.png", 0.5, 1.4, 8.4, 5.5)
bullets(s, ["8-connected A*, tested against Dijkstra and networkx", "Cost: distance, slope, roughness, climb, shadow, relay link", "Energy model with assumed rover parameters",
            "Four strategies on identical start and goal"], x=9.0, y=1.5, w=4.0, size=14)
# 10
s = new("Communication-aware path planning", "SIMULATED RELAYS")
image(s, OUT / "rover" / "route_comparison.png", 0.5, 1.4, 6.6, 5.5)
bullets(s, ["Link needs elevation above mask and terrain horizon, plus an assumed S-band budget", "Geometric line of sight is not a validated link", "Time-varying terms use one label per cell: approximate",
            "36 seeded pairs × 3 departures × 5 relay cases"], x=7.4, y=1.5, w=5.6, size=15)
# 11
s = new("Experimental results: the research question", "SIMULATED")
image(s, OUT / "rover" / "comm_effect.png", 0.5, 1.4, 7.0, 5.4)
bullets(s, ["Route shaping: at most +0.75 points of linked time", "Blackout reduction came with shorter, steeper routes and +1 to +80 Wh", "3 relays at 10°: 100 % already, nothing to optimise",
            "Departure delay: +0.3 to +11 points, but +95 to +435 Wh waiting energy, not like-for-like"], x=7.7, y=1.5, w=5.3, size=15)
# 12
s = new("Mission-level optimisation", "SIMULATED")
rows = [("Strategy vs shortest", "Length m", "m on >10° slope", "Lit time pts", "Net Wh"), ("Terrain-safe", "+576", "-2,689", "+1.8", "+10"),
        ("Energy + light", "+98", "-141", "+8.3", "-217"), ("All terms incl. relay", "+464", "-2,567", "+7.5", "-177")]
tbl = s.shapes.add_table(4, 5, Inches(0.6), Inches(1.6), Inches(12), Inches(2.2)).table
for r, row in enumerate(rows):
    for c, v in enumerate(row):
        cell = tbl.cell(r, c); cell.text = v; cell.text_frame.paragraphs[0].font.size = Pt(16)
        cell.fill.solid(); cell.fill.fore_color.rgb = PANEL if r else RGBColor(0x1D, 0x4F, 0x5C)
        cell.text_frame.paragraphs[0].font.color.rgb = TEXT
bullets(s, ["Soft objectives help on their own terms: ~2.6 km less steep driving, ~7.5 points more sunlight", "Linked time unchanged at 71.2 to 71.4 %", "26 to 36 % of routes are battery-infeasible at 0.4 to 0.8° Sun elevation"], y=4.3, w=12, size=17)
# 13
s = new("Technical limitations")
bullets(s, ["Propagated public elements, not telemetry; kilometre-level errors; no collision probability", "Planar point-mass ascent; transfer is a tuned design point; landing not modelled",
            "Hypothetical relays; no Earth tides or libration", "Terrain mostly interpolated; one 16 km site; Sun below 1° at the chosen epoch",
            "Assumed rover and radio parameters; approximate time-dependent search; no RRT*"], w=12, size=19)
# 14
s = new("Future development")
bullets(s, ["Wait and recharge actions inside the search, so timing and routing compete fairly", "Better illumination window (2027-09-30 gives 52 % lit for this site)",
            "More LOLA sites; Earth-link constraints; thermal model", "Cross-check against GMAT and SPICE", "Covariance-based conjunction analysis where operator data exist"], w=12, size=20)
# 15
s = new("Conclusion")
bullets(s, ["An integrated, open, reproducible chain: real Earth data, launch, transfer, relays, rover on real terrain", "A bounded negative result: route shaping around orbital relays gave little benefit here",
            "Relay design and departure timing mattered more", "Run it: ./scripts/run.sh then http://127.0.0.1:8000"], w=12, size=21)
prs.save(ROOT / "reports" / "LUNA_OPS_Presentation.pptx")
print("slides:", len(prs.slides))
