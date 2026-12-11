#!/usr/bin/env python3
"""Mission design experiments -> outputs/mission/ (CSV, JSON, PNG, SUMMARY.md).

Run:  . ./env.sh && python experiments/run_mission.py
"""
import csv
import json
import math
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from common.constants import G0, MU_EARTH, MU_MOON, R_EARTH, R_MOON
from common.paths import OUTPUTS
from lunar_orbit import service as lun
from lunar_orbit.constellation import Constellation
from mission import transfer
from mission.budget import build_ledger
from mission.timeline import build_timeline
from rocket.service import default_vehicle, simulate

OUT = OUTPUTS / "mission"
OUT.mkdir(parents=True, exist_ok=True)
C = ["#2a78d6", "#eb6834", "#1baf7a"]
plt.rcParams.update({"axes.grid": True, "grid.color": "#e4e3df", "lines.linewidth": 2,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "legend.frameon": False, "figure.dpi": 110, "font.size": 9})
E_DEF = 7500.0 / (8500.0 + 2 * R_MOON)                       # default relay eccentricity
I_MATCHED = math.degrees(math.acos(math.sqrt(0.6 * (1 - E_DEF ** 2))))


def table(name, rows):
    with open(OUT / f"{name}.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return rows


def panels(name, title, x, xlabel, specs):
    """specs: list of (ylabel, [(label, values)]); one y-scale per panel."""
    fig, axes = plt.subplots(1, len(specs), figsize=(4.4 * len(specs), 3.4), squeeze=False)
    for ax, (ylabel, series) in zip(axes[0], specs):
        for k, (label, vals) in enumerate(series):
            ax.plot(x, [np.nan if v is None else v for v in vals], marker="o", ms=4, color=C[k], label=label)
        ax.set(xlabel=xlabel, ylabel=ylabel)
        if len(series) > 1:
            ax.legend()
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(OUT / f"{name}.png")
    plt.close(fig)


def col(rows, key):
    return [r[key] for r in rows]


def rocket_row(v, target=200, **extra):
    r = simulate(v, target)
    return dict(extra, achieved=r["orbit"]["achieved"], perigee_km=r["orbit"]["perigee_km"],
                apogee_km=r["orbit"]["apogee_km"], ideal_dv_ms=r["dv"]["ideal_total_ms"],
                gravity_loss_ms=r["dv"]["gravity_loss_ms"], drag_loss_ms=r["dv"]["drag_loss_ms"],
                steering_loss_ms=r["dv"]["steering_loss_ms"], remaining_dv_ms=r["dv"]["remaining_ms"],
                remaining_prop_kg=r["remaining_prop_kg"])


def exp_propellant():
    rows = []
    for p in (40, 55, 70, 85, 105, 125, 145):
        v = default_vehicle()
        v["stages"][1]["prop_kg"] = p * 1000.0
        rows.append(rocket_row(v, stage2_prop_t=p))
    table("propellant_vs_dv", rows)
    panels("propellant_vs_dv", "Stage 2 propellant vs delta-v (payload 4 t)", col(rows, "stage2_prop_t"),
           "stage 2 propellant (t)", [("delta-v (m/s)", [("Tsiolkovsky ideal", col(rows, "ideal_dv_ms")),
                                                       ("left after parking orbit", col(rows, "remaining_dv_ms"))])])
    return rows


def exp_payload():
    rows = []
    for p in (0, 2, 4, 8, 12, 16, 20, 24, 28):
        v = default_vehicle()
        v["payload_kg"] = p * 1000.0
        rows.append(rocket_row(v, payload_t=p))
    table("payload_vs_performance", rows)
    panels("payload_vs_performance", "Payload vs performance (200 km target)", col(rows, "payload_t"),
           "payload (t)", [("delta-v left in orbit (m/s)", [("remaining", col(rows, "remaining_dv_ms"))]),
                           ("perigee (km)", [("perigee", col(rows, "perigee_km"))])])
    return rows


def exp_staging():
    """Same total stage mass (534.5 t), structural fraction, Isp (320 s) and payload."""
    total, frac, rows = 534500.0, 29500.0 / 534500.0, []
    layouts = {1: ([total], [7400]), 2: ([425000, 109500], [7400, 950]),
               3: ([380000, 120000, 34500], [7400, 1800, 400])}
    for n, (masses, thrusts) in layouts.items():
        v = default_vehicle()
        v["stages"] = [{"name": f"Stage {i + 1}", "dry_kg": m * frac, "prop_kg": m * (1 - frac),
                        "thrust_kN": t, "isp_s": 320.0} for i, (m, t) in enumerate(zip(masses, thrusts))]
        rows.append(rocket_row(v, stages=n))
    table("staging_comparison", rows)
    fig, ax = plt.subplots(figsize=(5, 3.4))
    bars = ax.bar([str(r["stages"]) for r in rows], col(rows, "ideal_dv_ms"), color=C[0], width=0.5)
    ax.bar_label(bars, labels=[f"{r['ideal_dv_ms']:.0f}\n{'orbit' if r['achieved'] else 'no orbit'}" for r in rows])
    ax.set(xlabel="number of stages", ylabel="ideal delta-v (m/s)", ylim=(0, 1.2 * max(col(rows, "ideal_dv_ms"))),
           title="Staging effect, same mass and Isp")
    fig.tight_layout()
    fig.savefig(OUT / "staging_comparison.png")
    plt.close(fig)
    return rows


def exp_parking():
    rows = []
    for alt in (160, 200, 300, 400, 600, 800):
        tr = transfer.translunar(alt)
        row = rocket_row(None, alt, alt_km=alt)
        row.update(period_min=2 * math.pi * math.sqrt((R_EARTH + alt) ** 3 / MU_EARTH) / 60,
                   tli_dv_ms=tr["dv_tli_ms"], tof_h=tr["tof_h"],
                   margin_after_tli_ms=round(row["remaining_dv_ms"] - tr["dv_tli_ms"], 1) if row["achieved"] else None)
        rows.append(row)
    table("parking_orbit_comparison", rows)
    panels("parking_orbit_comparison", "Parking orbit altitude (default vehicle, direct ascent)",
           col(rows, "alt_km"), "parking altitude (km)",
           [("delta-v (m/s)", [("left after ascent", col(rows, "remaining_dv_ms")), ("TLI required", col(rows, "tli_dv_ms"))]),
            ("margin after TLI (m/s)", [("margin", col(rows, "margin_after_tli_ms"))])])
    return rows


def exp_tli():
    def row(r):
        a = r["arrival"]
        return {"reaches_moon": r["reaches_moon"], "tof_h": r["tof_h"], "perilune_alt_km": a["perilune_alt_km"],
                "impact": a["impact"], "loi_dv_ms": a["loi_dv_ms"], "v_inf_kms": a["v_inf_kms"]}

    rows = [dict(dv_offset_ms=d, **row(transfer.translunar(dv_offset_ms=d)))
            for d in (-40, -30, -20, -10, -5, -2, -1, -0.5, 0, 0.5, 1, 2, 5, 10, 20, 40)]
    table("tli_dv_sensitivity", rows)
    r0 = R_EARTH + 200
    th0 = transfer.nominal_phase(200.0, 100.0)
    phase = []
    for d in (-3, -2, -1, -0.5, 0, 0.5, 1, 2, 3):
        res = transfer.integrate(r0, transfer.injection_speed(r0), th0 + math.radians(d))
        phase.append({"phase_error_deg": d, "timing_error_h": round(d / math.degrees(transfer.W_MOON) / 3600, 3),
                      "perilune_alt_km": round(res["rp"] - R_MOON, 1)})
    table("tli_phase_sensitivity", phase)
    fig, axes = plt.subplots(1, 2, figsize=(8.8, 3.4))
    for ax, data, key, label in ((axes[0], rows, "dv_offset_ms", "TLI delta-v error (m/s)"),
                                 (axes[1], phase, "phase_error_deg", "Moon phase error (deg)")):
        ax.plot(col(data, key), [np.nan if v is None else v for v in col(data, "perilune_alt_km")],
                color=C[0], marker="o", ms=4)
        ax.axhline(0, color="#555", lw=1, ls="--")
        ax.set(xlabel=label, ylabel="perilune altitude (km, <0 = impact)")
    fig.suptitle("Translunar sensitivity (nominal perilune 100 km)")
    fig.tight_layout()
    fig.savefig(OUT / "tli_sensitivity.png")
    plt.close(fig)
    return rows, phase


def make_set(n, inc, planes=2, apo=8000, peri=500, mask=10, raans=None):
    # same force model and element reference plane as the configured mission set
    default = lun.default_constellation()
    return {"model": default["model"], "reference_plane": default["reference_plane"], "mask_deg": mask, "satellites": [
        {"id": f"LR-{k + 1}", "alt_peri_km": peri, "alt_apo_km": apo, "inc_deg": inc,
         "raan_deg": (k % planes) * 180.0 / planes, "argp_deg": 90, "mean_anomaly_deg": k * 360.0 / n}
        for k in range(n)]}


def cov_row(cfg, hours=168, **extra):
    c = lun.coverage(cfg, duration_h=hours)
    f = np.array(c["grid"]["fraction"])
    lat = np.array(c["grid"]["lat"])
    w = np.cos(np.radians(lat))[:, None] * np.ones_like(f)      # area weighting
    w[lat <= -90] = np.cos(np.radians(89.5))
    return dict(extra, grid_mean_pct=round(float((f * w).sum() / w.sum() * 100), 2),
                grid_worst_pct=round(float(f.min() * 100), 2), site_availability_pct=c["availability_pct"],
                longest_gap_h=round(c["longest_gap_s"] / 3600, 2), gaps=len(c["gaps"]),
                handovers_per_day=round(len(c["handovers"]) / (hours / 24), 2),
                site_mean_visible=round(float(np.mean(c["timeline"]["visible_count"])), 2))


def exp_constellation():
    nsats = {}
    for mask in (10, 30):
        for label, inc in (("i90", 90.0), ("e-matched", I_MATCHED)):
            nsats[(label, mask)] = [cov_row(make_set(n, inc, mask=mask), n_sats=n, design=label,
                                            inc_deg=round(inc, 2), mask_deg=mask) for n in range(1, 9)]
    table("coverage_vs_nsats", [r for v in nsats.values() for r in v])
    x = list(range(1, 9))
    panels("coverage_vs_nsats", "Satellites vs south-polar coverage (7 days, 2 planes)", x, "satellites",
           [(f"{what} (%), mask {m} deg", [(f"i=90", col(nsats[("i90", m)], k)),
                                          (f"i={I_MATCHED:.2f}", col(nsats[("e-matched", m)], k))])
            for what, k, m in (("grid mean coverage", "grid_mean_pct", 10), ("site availability", "site_availability_pct", 30))])
    panels("gaps_handovers_vs_nsats", "Outages and handovers (mask 30 deg)", x, "satellites",
           [(lab, [("i=90", col(nsats[("i90", 30)], k)), (f"i={I_MATCHED:.2f}", col(nsats[("e-matched", 30)], k))])
            for lab, k in (("longest site gap (h)", "longest_gap_h"), ("handovers per day", "handovers_per_day"))])

    incs = [40, 45, 50, I_MATCHED, 60, 70, 80, 90]
    inc_rows = {m: [cov_row(make_set(3, i, mask=m), inc_deg=round(i, 2), mask_deg=m) for i in incs] for m in (10, 30)}
    table("inclination_vs_coverage", inc_rows[10] + inc_rows[30])
    panels("inclination_vs_coverage", "Inclination vs coverage (3 satellites)", incs, "inclination (deg)",
           [("grid mean coverage (%)", [("mask 10", col(inc_rows[10], "grid_mean_pct")),
                                       ("mask 30", col(inc_rows[30], "grid_mean_pct"))]),
            ("longest site gap (h)", [("mask 10", col(inc_rows[10], "longest_gap_h")),
                                      ("mask 30", col(inc_rows[30], "longest_gap_h"))])])

    default = lun.default_constellation()
    scen = [("configured set", default),
            ("same elements referred to the lunar equator", dict(default, reference_plane="equator")),
            ("same elements, two-body Kepler model", dict(default, model="kepler")),
            ("1 plane, 120 deg phasing", make_set(3, I_MATCHED, planes=1)),
            ("single relay", dict(default, satellites=default["satellites"][:1])),
            ("3 x 1000 km circular, i=90", make_set(3, 90, planes=1, apo=1000, peri=1000))]
    rows = [cov_row(cfg, scenario=name, mask_deg=m) for m in (10, 30)
            for name, cfg0 in scen for cfg in [dict(cfg0, mask_deg=m)]]
    table("scenario_comparison", rows)

    c = lun.coverage()
    fig, ax = plt.subplots(figsize=(8.8, 3.2))
    t = np.array(c["timeline"]["t_s"]) / 3600
    for k, (sid, el) in enumerate(c["timeline"]["el_deg"].items()):
        ax.plot(t, el, color=C[k % 3], label=sid, lw=1.5)
    ax.axhline(c["mask_deg"], color="#555", lw=1, ls="--")
    ax.set(xlabel="hours from surface epoch", ylabel="elevation (deg)", title="Default relays at the south-polar site")
    ax.legend(ncol=3)
    fig.tight_layout()
    fig.savefig(OUT / "site_elevation_timeline.png")
    plt.close(fig)
    return nsats, inc_rows, rows


def relay_perturbation(days=365):
    """What the perturbed model (Earth, J2, C22) does to the configured elements over a year,
    for both choices of reference plane, and how far the two-body model drifts from it."""
    default = lun.default_constellation()
    t = np.arange(0.0, days * 86400.0 + 1.0, 3 * 3600.0)
    rows, series = [], {}
    for plane, label in (("earth_orbit", "Earth orbit plane (configured)"), ("equator", "lunar equator")):
        con = Constellation(dict(default, reference_plane=plane))
        p = con.positions_inertial(np.concatenate([t - 1.0, t, t + 1.0])).reshape(3, t.size, -1, 3)
        hits = {h["id"]: h["t_s"] for h in con.impacts(float(t[-1]))}
        for k, sid in enumerate(con.ids):
            keep = t < hits.get(sid, np.inf) - 1.0
            r, v = p[1, keep, k], (p[2, keep, k] - p[0, keep, k]) / 2.0
            rn = np.linalg.norm(r, axis=1)
            a = 1 / (2 / rn - np.sum(v * v, axis=1) / MU_MOON)
            e = np.linalg.norm(np.cross(v, np.cross(r, v)) / MU_MOON - r / rn[:, None], axis=1)
            hp = a * (1 - e) - R_MOON
            series[(label, sid)] = (t[keep] / 86400, e, hp)
            rows.append({"reference_plane": label, "satellite": sid, "e_min": round(float(e.min()), 3),
                         "e_max": round(float(e.max()), 3), "periselene_min_km": round(float(hp.min()), 1),
                         "periselene_max_km": round(float(hp.max()), 1),
                         "impact_day": round(hits[sid] / 86400, 1) if sid in hits else None})
    table("relay_perturbation", rows)
    pert, kep = Constellation(default), Constellation(dict(default, model="kepler"))
    model_gap = []
    for d in (1, 3, 30):
        tt = np.arange(0.0, d * 86400.0 + 1, 600.0)
        err = np.linalg.norm(pert.positions_inertial(tt) - kep.positions_inertial(tt), axis=-1).max(axis=0)
        model_gap.append({"days": d, **{sid: round(float(x), 0) for sid, x in zip(pert.ids, err)}})
    table("kepler_vs_perturbed_km", model_gap)
    fig, axes = plt.subplots(2, 2, figsize=(8.8, 6), sharex=True, sharey="col")
    for row, label in zip(axes, ("Earth orbit plane (configured)", "lunar equator")):
        for k, sid in enumerate(pert.ids):
            td, e, hp = series[(label, sid)]
            row[0].plot(td, e, color=C[k], label=sid, lw=1)
            row[1].plot(td, hp, color=C[k], lw=1)
        row[0].set(ylabel="eccentricity", title=f"referred to the {label}")
        row[1].set(ylabel="periselene altitude (km)")
        row[1].axhline(0, color="#555", lw=1, ls="--")
    for ax in axes[1]:
        ax.set_xlabel("days from the surface epoch")
    axes[0][0].legend(ncol=3)
    fig.suptitle("Relay orbits under Earth, J2 and C22 perturbations")
    fig.tight_layout()
    fig.savefig(OUT / "relay_perturbation.png")
    plt.close(fig)
    return rows, model_gap


def md(rows, keys):
    out = ["| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)]
    out += ["| " + " | ".join("-" if r[k] is None else str(round(r[k], 2) if isinstance(r[k], float) else r[k])
                              for k in keys) + " |" for r in rows]
    return "\n".join(out)


def main():
    t0 = time.time()
    nom, tr, cov = simulate(), transfer.translunar(), lun.coverage()
    timeline = build_timeline(nom, tr, cov, None)
    (OUT / "nominal_mission.json").write_text(json.dumps(
        {"rocket": nom, "transfer": tr, "coverage": cov, "timeline": timeline}, allow_nan=False))
    s = nom["series"]
    panels("nominal_ascent", "Nominal ascent", s["t_s"], "time (s)",
           [("altitude (km)", [("altitude", s["alt_km"])]), ("inertial speed (m/s)", [("speed", s["vel_ms"])]),
            ("dynamic pressure (kPa)", [("q", s["q_kpa"])])])
    tj = tr["trajectory"]
    fig, ax = plt.subplots(figsize=(5, 4.6))
    ax.plot(np.array(tj["x_km"]) / 1e3, np.array(tj["y_km"]) / 1e3, color=C[0], label="spacecraft")
    ax.plot(np.array(tj["moon_x_km"]) / 1e3, np.array(tj["moon_y_km"]) / 1e3, color=C[1], label="Moon")
    ax.plot(0, 0, "o", color="#333")
    ax.set(aspect="equal", xlabel="x (1000 km)", ylabel="y (1000 km)", title="Nominal translunar trajectory (Earth-centred)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "nominal_transfer.png")
    plt.close(fig)

    prop, pay, stag, park = exp_propellant(), exp_payload(), exp_staging(), exp_parking()
    tli, phase = exp_tli()
    nsats, incs, scen = exp_constellation()
    drift, model_gap = relay_perturbation()
    ledger = build_ledger(nom["dv"]["remaining_ms"], tr, nom["payload_kg"])

    d, o = nom["dv"], nom["orbit"]
    ve_all = 320 * G0
    summary = f"""# Mission design results (generated by experiments/run_mission.py)

Educational simulation with illustrative values; not flight software.

## Nominal ascent
- {o['outcome']}: {o['perigee_km']} x {o['apogee_km']} km, {o['velocity_ms']} m/s, burn end {nom['guidance']['burn_end_s']} s
- Ideal delta-v {d['ideal_total_ms']} m/s; used {d['ideal_used_ms']}; left {d['remaining_ms']} ({nom['remaining_prop_kg']} kg)
- Losses: gravity {d['gravity_loss_ms']}, drag {d['drag_loss_ms']}, steering {d['steering_loss_ms']} m/s; rotation assist {d['rotation_assist_ms']}; closure error {d['closure_error_ms']}
- Max-q {nom['guidance']['max_q_kpa']} kPa, max sensed acceleration {nom['guidance']['max_accel_g']} g, pitch-over {nom['guidance']['kick_deg']} deg

## Nominal translunar transfer
- TLI {tr['dv_tli_ms']} m/s, TOF {tr['tof_h']} h, v_inf {tr['arrival']['v_inf_kms']} km/s, perilune {tr['arrival']['perilune_alt_km']} km, LOI {tr['arrival']['loi_dv_ms']} m/s
- Analytic Hohmann check: {tr['hohmann_reference']['dv_ms']} m/s, {tr['hohmann_reference']['tof_h']} h (nominal is faster, so burns slightly more)
- Vehicle margin after TLI: {d['remaining_ms'] - tr['dv_tli_ms']:.0f} m/s

## Delta-v ledger (lander {ledger['lander']['wet_kg']:.0f} kg, {ledger['lander']['propellant_kg']:.0f} kg propellant, Isp {ledger['lander']['isp_s']:.0f} s: all assumed)
{md(ledger['rows'], ['step', 'stage', 'dv_ms', 'balance_ms', 'basis'])}

Ledger closes: {ledger['closes']}. {ledger['not_budgeted']}

## Stage 2 propellant
{md(prop, ['stage2_prop_t', 'achieved', 'ideal_dv_ms', 'remaining_dv_ms'])}

## Payload
{md(pay, ['payload_t', 'achieved', 'perigee_km', 'remaining_dv_ms', 'remaining_prop_kg'])}

## Staging (same stage mass, structure fraction, Isp {ve_all / G0:.0f} s, 4 t payload)
{md(stag, ['stages', 'achieved', 'ideal_dv_ms', 'gravity_loss_ms', 'remaining_dv_ms'])}

## Parking orbit (direct ascent to altitude)
{md(park, ['alt_km', 'achieved', 'remaining_dv_ms', 'tli_dv_ms', 'tof_h', 'margin_after_tli_ms'])}

## TLI delta-v error (Moon phase held)
{md(tli, ['dv_offset_ms', 'reaches_moon', 'perilune_alt_km', 'impact', 'tof_h'])}

## Departure phase error
{md(phase, ['phase_error_deg', 'timing_error_h', 'perilune_alt_km'])}

## Satellites vs coverage (7 days; grid = lat -90..-60, area weighted)
Constellation sweeps use the configured force model and reference plane (inclinations are measured from that plane).
"e-matched" means e^2 + (5/3) cos^2 i = 1 for the default eccentricity.
{md(nsats[('i90', 10)] + nsats[('i90', 30)] + nsats[('e-matched', 30)], ['design', 'mask_deg', 'n_sats', 'grid_mean_pct', 'grid_worst_pct', 'site_availability_pct', 'longest_gap_h', 'handovers_per_day'])}

## Inclination (3 satellites)
{md(incs[10] + incs[30], ['mask_deg', 'inc_deg', 'grid_mean_pct', 'grid_worst_pct', 'site_availability_pct', 'longest_gap_h', 'handovers_per_day'])}

## Scenarios
{md(scen, ['scenario', 'mask_deg', 'grid_mean_pct', 'grid_worst_pct', 'site_availability_pct', 'gaps', 'longest_gap_h', 'handovers_per_day'])}

## Relay orbits over 365 days (Earth third body, J2, C22, DE421; no Sun or higher harmonics; not validated against GMAT)
{md(drift, ['reference_plane', 'satellite', 'e_min', 'e_max', 'periselene_min_km', 'periselene_max_km', 'impact_day'])}

## Largest position difference, two-body Kepler vs perturbed (km)
{md(model_gap, list(model_gap[0]))}
"""
    (OUT / "SUMMARY.md").write_text(summary)
    print(f"done in {time.time() - t0:.1f} s -> {OUT}")


if __name__ == "__main__":
    main()
