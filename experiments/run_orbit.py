#!/usr/bin/env python
"""Orbital intelligence experiments -> outputs/orbit/.

Uses the on-disk cache only (pass --refresh to fetch whatever is due under the
CelesTrak policy). Run from the project root:  . ./env.sh && python experiments/run_orbit.py
"""
import argparse
import csv
import json
from datetime import timedelta

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LogNorm

from common.paths import CONFIGS, DATA_PROCESSED, OUTPUTS
from data_sources import celestrak, satnogs
from orbit import catalog, frames, service
from space_traffic import screening, service as traffic, socrates as soc

OUT = OUTPUTS / "orbit"
BLUE, AQUA, YELLOW, INK = "#2a78d6", "#1baf7a", "#eda100", "#52514e"
plt.rcParams.update({"figure.dpi": 130, "axes.grid": True, "grid.color": "#e4e3df",
                     "axes.edgecolor": "#b5b4ae", "axes.spines.top": False,
                     "axes.spines.right": False, "axes.axisbelow": True, "text.color": INK,
                     "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
                     "font.size": 9})
STATIONS = [  # manually entered demonstration sites, approximate coordinates
    {"name": "Bengaluru", "lat": 12.97, "lon": 77.59, "alt_m": 920},
    {"name": "Svalbard", "lat": 78.23, "lon": 15.39, "alt_m": 450},
    {"name": "Quito", "lat": -0.18, "lon": -78.47, "alt_m": 2850},
    {"name": "Punta Arenas", "lat": -53.16, "lon": -70.91, "alt_m": 40},
]


def save_json(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=1, allow_nan=False))


def save_csv(name, header, rows):
    with open(OUT / name, "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def save_fig(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name)
    plt.close(fig)


def bar(ax, labels, values, **kw):
    ax.bar(labels, values, color=BLUE, **kw)
    ax.grid(axis="x", visible=False)


def population(md):
    a = service.population_analytics()
    save_json("01_population.json", a)
    save_csv("01_population_by_regime.csv", ["regime", "count"], a["by_regime"].items())
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    for ax, key, title in zip(axes, ("by_regime", "by_type"), ("Orbit regime", "Object type")):
        bar(ax, list(a[key]), list(a[key].values()), width=0.6)
        for i, v in enumerate(a[key].values()):
            ax.annotate(f"{v:,}", (i, v), ha="center", va="bottom", fontsize=8)
        ax.set_title(title)
        ax.set_ylabel("objects in downloaded groups")
    save_fig(fig, "01_population.png")
    md += ["## 1. Population", f"Total objects: **{a['total']:,}**.", "",
           "- Regime: " + ", ".join(f"{k} {v:,}" for k, v in a["by_regime"].items()),
           "- Type: " + ", ".join(f"{k} {v:,}" for k, v in a["by_type"].items()),
           "- Constellations (name-matched): "
           + ", ".join(f"{k} {v:,}" for k, v in a["by_constellation"].items()), ""]
    return a


def distributions(a, md):
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4))
    for ax, key, label in ((axes[0], "altitude_km", "mean altitude, km (0-2000)"),
                           (axes[1], "inclination_deg", "inclination, deg")):
        edges, counts = np.array(a["hist"][key]["edges"]), np.array(a["hist"][key]["counts"])
        if key == "altitude_km":
            edges, counts = edges[:-1], counts[:-1]
        ax.bar(edges[:-1], counts, width=np.diff(edges) * 0.9, align="edge", color=BLUE)
        ax.set_xlabel(label)
        ax.set_ylabel("objects")
        save_csv(f"02_hist_{key}.csv", ["lo", "hi", "count"], zip(edges[:-1], edges[1:], counts))
    save_fig(fig, "02_distributions.png")
    h = a["alt_inc_heatmap"]
    z = np.ma.masked_equal(np.array(h["counts"]), 0)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    mesh = ax.pcolormesh(h["inc_edges"], h["alt_edges"], z, cmap="Blues", norm=LogNorm())
    ax.set_xlabel("inclination, deg")
    ax.set_ylabel("mean altitude, km")
    fig.colorbar(mesh, label="objects per cell (log scale)")
    save_fig(fig, "02_alt_inc_heatmap.png")
    save_json("02_heatmap.json", h)
    k = np.unravel_index(np.argmax(h["counts"]), np.array(h["counts"]).shape)
    md += ["## 2. Altitude / inclination",
           f"Busiest cell: {h['alt_edges'][k[0]]:.0f}-{h['alt_edges'][k[0] + 1]:.0f} km, "
           f"{h['inc_edges'][k[1]]:.0f}-{h['inc_edges'][k[1] + 1]:.0f} deg with "
           f"{int(np.max(h['counts'])):,} objects.", ""]


def shells(a, md):
    s = a["shells"]
    save_csv("03_shell_density.csv", s[0].keys(), [r.values() for r in s])
    fig, ax = plt.subplots(figsize=(8, 3.4))
    ax.bar([r["alt_lo"] for r in s], [r["density_per_1e9_km3"] for r in s], width=45,
           align="edge", color=BLUE)
    ax.set_xlabel("shell altitude, km")
    ax.set_ylabel("objects per 10^9 km^3")
    save_fig(fig, "03_shell_density.png")
    top = sorted(s, key=lambda r: -r["density_per_1e9_km3"])[:3]
    md += ["## 3. Shell density",
           "Densest 50 km shells: " + "; ".join(
               f"{r['alt_lo']:.0f}-{r['alt_hi']:.0f} km: {r['count']:,} objects "
               f"({r['density_per_1e9_km3']:.1f} per 1e9 km^3)" for r in top) + ".", ""]


def pass_comparison(stations, t0, md):
    cat = catalog.get()
    targets = ["25544"] + [i for i in ("43013",) if i in cat.index]
    rows = []
    for st in stations:
        for cid in targets:
            p = service.passes(cid, st, frames.iso(t0), hours=72, mask_deg=10)["passes"]
            d = [x["duration_s"] for x in p]
            rows.append([st["name"], st["lat"], cid, cat.name[cat.index[cid]], len(p),
                         round(float(np.mean(d)), 1) if d else None,
                         round(max(d), 1) if d else None,
                         max((x["max_el_deg"] for x in p), default=None),
                         round(sum(d) / 60, 1)])
    header = ["station", "lat_deg", "id", "name", "passes_72h", "mean_duration_s",
              "max_duration_s", "best_el_deg", "total_contact_min"]
    save_csv("04_pass_comparison.csv", header, rows)
    names = [st["name"].split(" (")[0] for st in stations]
    x = np.arange(len(names))
    fig, ax = plt.subplots(figsize=(8, 3.6))
    for k, (cid, color) in enumerate(zip(targets, (BLUE, AQUA))):
        sel = [r for r in rows if r[2] == cid]
        ax.bar(x + (k - 0.5) * 0.38, [r[8] for r in sel], width=0.36, color=color,
               label=sel[0][3])
    ax.set_xticks(x, names)
    ax.set_ylabel("contact above 10 deg in 72 h, min")
    ax.grid(axis="x", visible=False)
    ax.legend(frameon=False)
    save_fig(fig, "04_pass_comparison.png")
    md += ["## 4. Passes by ground station (72 h, 10 deg mask)", "",
           "| station | object | passes | mean s | contact min |", "|---|---|---|---|---|"]
    md += [f"| {r[0].split(' (')[0]} | {r[3]} | {r[4]} | {r[5]} | {r[8]} |" for r in rows] + [""]


def doppler(station, t0, md):
    info = satnogs.transmitters("25544", allow_download=True)
    listed = [x for x in info["transmitters"]
              if x.get("downlink_low") and x.get("status") == "active"
              and 4.3e8 < x["downlink_low"] < 4.4e8]
    if listed:
        tx = sorted(listed, key=lambda x: x["downlink_low"])[0]
        freq = float(tx["downlink_low"])
        source = (f"SatNOGS DB listing '{tx['description']}' (community data, retrieved "
                  f"{info['retrieved_utc']}); on-air state not verified")
    else:
        freq, source = 437.0e6, "ILLUSTRATIVE frequency, not a real assignment"
    p = service.passes("25544", station, frames.iso(t0), hours=72)["passes"]
    best = max(p, key=lambda x: x["max_el_deg"])
    prof = service.pass_profile("25544", station, best["rise"], best["set"], freq)
    save_json("05_doppler.json", {"pass": best, "frequency_source": source, "profile": prof})
    save_csv("05_doppler.csv", ["t", "el_deg", "az_deg", "range_km", "range_rate_kms", "doppler_hz"],
             zip(*(prof[k] for k in ("t", "el_deg", "az_deg", "range_km", "range_rate_kms", "doppler_hz"))))
    s = [(frames.parse_utc(t) - frames.parse_utc(best["rise"])).total_seconds() for t in prof["t"]]
    fig, axes = plt.subplots(2, 1, figsize=(7.5, 5), sharex=True)
    axes[0].plot(s, prof["el_deg"], color=BLUE, lw=2)
    axes[0].set_ylabel("elevation, deg")
    axes[0].set_title(f"ISS over {station['name'].split(' (')[0]}, rise {best['rise']}")
    axes[1].plot(s, np.array(prof["doppler_hz"]) / 1e3, color=BLUE, lw=2)
    axes[1].set_ylabel("Doppler shift, kHz")
    axes[1].set_xlabel(f"seconds after rise (carrier {freq / 1e6:.3f} MHz)")
    save_fig(fig, "05_doppler.png")
    md += ["## 5. Doppler", f"ISS pass over Delhi rising {best['rise']}, max elevation "
           f"{best['max_el_deg']} deg, {best['duration_s']:.0f} s. Carrier {freq / 1e6:.3f} MHz: "
           f"{source}. Shift runs {prof['doppler_hz'][0] / 1e3:+.2f} to "
           f"{prof['doppler_hz'][-1] / 1e3:+.2f} kHz.", ""]


def conjunction(md):
    """(a) bounded sample screen; (b) like-for-like check against SOCRATES pairs."""
    meta = celestrak.read_meta("socrates")
    stamp = meta.get("last_modified")
    from email.utils import parsedate_to_datetime
    t0 = parsedate_to_datetime(stamp) if stamp else frames.parse_utc(meta.get("retrieved_utc"))
    sample = traffic.screen("active", hours=24, threshold_km=5, max_objects=1500,
                            t_utc=frames.iso(t0))
    save_json("06_screen_sample.json", sample)
    keys = ["a_id", "a_name", "b_id", "b_name", "tca", "miss_km", "rel_speed_kms"]
    save_csv("06_screen_sample.csv", keys, [[c[k] for k in keys] for c in sample["candidates"]])
    md += ["## 6. Conjunction screen (educational; no collision probability)",
           f"Sample: {sample['n_objects']:,} of {sample['n_selected']:,} active objects (evenly "
           f"thinned), 24 h from {sample['t_start']}, 5 km threshold: {sample['n_events']} approaches "
           f"among {sample['n_pairs_possible']:,} possible pairs, {sample['n_pairs_refined']} pairs "
           f"refined, {sample['elapsed_s']} s. Closest: "
           + (f"{sample['candidates'][0]['a_name']} / {sample['candidates'][0]['b_name']} "
              f"{sample['candidates'][0]['miss_km']:.3f} km." if sample["candidates"] else "none."), ""]

    df = soc.load()
    if df is None:
        md += ["SOCRATES report not cached; no comparison.", ""]
        return
    cat = catalog.get()
    tca = df.TCA.str.replace(" ", "T")
    lo, hi = (t0 + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%S"), \
             (t0 + timedelta(hours=23, minutes=55)).strftime("%Y-%m-%dT%H:%M:%S")
    sel = df[(tca > lo) & (tca < hi) & (df.TCA_RELATIVE_SPEED > 0.5)
             & df.NORAD_CAT_ID_1.isin(cat.index) & df.NORAD_CAT_ID_2.isin(cat.index)]
    sel = sel.drop_duplicates(["NORAD_CAT_ID_1", "NORAD_CAT_ID_2"]).head(150)
    ids = list(dict.fromkeys(list(sel.NORAD_CAT_ID_1) + list(sel.NORAD_CAT_ID_2)))
    res = traffic.screen(ids, hours=24, threshold_km=10, max_objects=len(ids), t_utc=frames.iso(t0))
    idx = [cat.index[i] for i in ids]
    events = screening.run([cat.sats[i] for i in idx], frames.parse_utc(frames.iso(t0)), 24.0, 10.0)[0]
    found = {}
    for i, j, t, miss, vrel in events:
        found.setdefault(frozenset((ids[i], ids[j])), []).append(
            (frames.parse_utc(frames.iso(t0)) + timedelta(seconds=t), miss, vrel))
    dse_of = {(a, b, t.replace(" ", "T") + "Z"): (d1, d2) for a, b, t, d1, d2 in zip(
        sel.NORAD_CAT_ID_1, sel.NORAD_CAT_ID_2, sel.TCA, sel.DSE_1, sel.DSE_2)}
    rows = []
    for r in soc.to_rows(sel):
        when = frames.parse_utc(r["tca"])
        near = [e for e in found.get(frozenset((r["primary_id"], r["secondary_id"])), [])
                if abs((e[0] - when).total_seconds()) < 120]
        best = min(near, key=lambda e: abs((e[0] - when).total_seconds())) if near else None
        # SOCRATES "DSE" is days from element epoch to TCA, so it reveals which epochs it used
        gap = max(abs(cat.epoch_unix[cat.index[cid]] - (when.timestamp() - dse * 86400)) / 3600
                  for cid, dse in zip((r["primary_id"], r["secondary_id"]),
                                      dse_of[(r["primary_id"], r["secondary_id"], r["tca"])]))
        # separation minimum near the published TCA, with no threshold
        start = when - timedelta(seconds=300)
        _, direct, _ = screening.refine(cat.sats[cat.index[r["primary_id"]]],
                                        cat.sats[cat.index[r["secondary_id"]]], start, 300, 60, 600)
        rows.append([r["primary_id"], r["secondary_id"], r["tca"], r["min_range_km"],
                     frames.iso(best[0], ms=True) if best else None,
                     round(best[1], 3) if best else None,
                     round((best[0] - when).total_seconds(), 3) if best else None,
                     round(direct, 3), round(float(gap), 1)])
    save_csv("06_socrates_comparison.csv",
             ["primary_id", "secondary_id", "socrates_tca", "socrates_range_km", "screen_tca",
              "screen_miss_km", "tca_diff_s", "miss_near_socrates_tca_km", "max_epoch_gap_h"], rows)
    hit = [r for r in rows if r[5] is not None]

    def med(values):
        return round(float(np.median(values)), 3) if len(values) else None

    summary = {
        "socrates_pairs_tested": len(rows), "recovered_within_10km_and_120s": len(hit),
        "recovered_median_abs_range_diff_km": med([abs(r[5] - r[3]) for r in hit]),
        "recovered_median_abs_tca_diff_s": med([abs(r[6]) for r in hit]),
        "pairs_with_identical_element_epochs": sum(r[8] < 0.05 for r in rows),
    }
    for label, lo_h, hi_h in (("gap_under_24h", 0, 24), ("gap_over_24h", 24, 1e9)):
        q = [r for r in rows if lo_h <= r[8] < hi_h]
        summary[label] = {"pairs": len(q), "recovered": sum(r[5] is not None for r in q),
                          "median_abs_range_diff_km": med([abs(r[7] - r[3]) for r in q])}
    summary.update(n_objects_screened=res["n_objects"], screen_start=frames.iso(t0))
    save_json("06_socrates_comparison.json", summary)
    fig, ax = plt.subplots(figsize=(5, 4.6))
    if hit:
        x, y = [r[3] for r in hit], [r[5] for r in hit]
        ax.scatter(x, y, s=22, color=BLUE, edgecolor="white", linewidth=0.6)
        m = max(max(x), max(y))
        ax.plot([0, m], [0, m], color=INK, lw=1, ls="--")
    ax.set_xlabel("SOCRATES minimum range, km")
    ax.set_ylabel("this screen, km (dashed: equal)")
    save_fig(fig, "06_socrates_comparison.png")
    md += ["Comparison with SOCRATES Plus (closest published pairs with TCA inside the window, "
           "relative speed > 0.5 km/s). These are the very closest published pairs, so updated elements tend to move them farther apart:", ""]
    md += [f"- {k}: {v}" for k, v in summary.items()]
    md += ["", "Not like-for-like: SOCRATES computed from older element sets than those cached here "
           "(see max_epoch_gap_h, derived from its DSE column), so range differences mix element "
           "updates with method and many published approaches move beyond the 10 km threshold. "
           "This is a consistency check, not a validation of either against truth.", ""]


def parking(md):
    mission = json.loads((CONFIGS / "mission.json").read_text())["parking_orbit"]
    rows = []
    for alt in (mission["alt_km"], 300, 400, 550, 800, 1200):
        r = service.parking_orbit_report(alt, mission["inc_deg"])
        rows.append([alt, mission["inc_deg"], r["neighbours_count"], r["density_percentile"]])
    save_csv("07_parking_orbits.csv",
             ["alt_km", "inc_deg", "objects_crossing_pm25km", "density_percentile"], rows)
    save_json("07_parking_mission.json",
              service.parking_orbit_report(mission["alt_km"], mission["inc_deg"]))
    fig, ax = plt.subplots(figsize=(6.5, 3.4))
    bar(ax, [f"{r[0]:.0f}" for r in rows], [r[2] for r in rows], width=0.6)
    for i, r in enumerate(rows):
        ax.annotate(f"{r[2]:,}", (i, r[2]), ha="center", va="bottom", fontsize=8)
    ax.set_xlabel("candidate circular altitude, km")
    ax.set_ylabel("objects crossing +/-25 km band")
    save_fig(fig, "07_parking_orbits.png")
    md += ["## 7. Parking orbit comparison", "", "| altitude km | objects crossing +/-25 km | density percentile |",
           "|---|---|---|"] + [f"| {r[0]:.0f} | {r[2]:,} | {r[3]} |" for r in rows] + [""]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--time", help="start time for passes (ISO UTC); default: GP retrieval time")
    args = ap.parse_args()
    if args.refresh:
        celestrak.fetch_many(list(celestrak.SOURCES), log=print)
    OUT.mkdir(parents=True, exist_ok=True)
    status = service.catalog_status()
    if not status["count"]:
        raise SystemExit("no cached catalog; run with --refresh")
    save_json("00_catalog_status.json", status)
    t0 = frames.parse_utc(args.time or status["retrieved_utc"])
    delhi = json.loads((CONFIGS / "mission.json").read_text())["ground_station"]
    md = ["# Orbital intelligence results", "",
          "SGP4-propagated public CelesTrak GP elements (not telemetry).", "",
          f"- GP data retrieved: {status['retrieved_utc']} (UTC)",
          f"- Element epochs: {status['oldest_epoch']} to {status['newest_epoch']}",
          f"- Experiment start time: {frames.iso(t0)}",
          f"- Groups: " + ", ".join(f"{g['name']} {g['count']:,}" for g in status["groups"]),
          f"- SOCRATES retrieved: {celestrak.read_meta('socrates').get('retrieved_utc')}", ""]
    a = population(md)
    distributions(a, md)
    shells(a, md)
    pass_comparison([delhi] + STATIONS, t0, md)
    doppler(delhi, t0, md)
    conjunction(md)
    parking(md)
    (OUT / "SUMMARY.md").write_text("\n".join(md))
    table = service.objects_table()
    cols = [k for k in table if k != "groups"]
    with open(DATA_PROCESSED / "orbit" / "objects_table.csv", "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(cols + ["groups"])
        w.writerows(zip(*(table[k] for k in cols), (";".join(g) for g in table["groups"])))
    print("\n".join(md))


if __name__ == "__main__":
    main()
