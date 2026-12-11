"""Rover experiments -> outputs/rover/. Usage: . ./env.sh && python experiments/run_rover.py [--quick]

Research question: does jointly optimising rover motion and orbital relay availability improve
mission-level connectivity and resource efficiency? The design allows "no" as an answer:
comm-aware planning is compared, pair by pair, with an otherwise identical planner whose comm
weight is zero, and with simply choosing a better departure time.
"""
import argparse
import copy
import json
import multiprocessing as mp
import os
import time

os.environ.setdefault("OMP_NUM_THREADS", "1")
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LightSource  # noqa: E402

from common.paths import OUTPUTS  # noqa: E402
from rover.comm import RelayModel  # noqa: E402
from rover.energy import RoverParams  # noqa: E402
from rover.mission import (DEFAULT_WEIGHTS, STRATEGIES, Env, endpoints, evaluate, passable_mask,  # noqa: E402
                           search)
from rover.planner import components  # noqa: E402
from rover.service import DEFAULT_GOAL, DEFAULT_START, _uv_to_idx  # noqa: E402
from terrain.analysis import classify  # noqa: E402
from terrain.dem import load_terrain  # noqa: E402
from terrain.sun import SunModel, elevation_gridaz, illumination, mission_config  # noqa: E402

OUT = OUTPUTS / "rover"
ROVER = RoverParams()
SEED = 42
START_H = [0.0, 17.0, 40.0]
DELAYS_H = list(range(12))
COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]
BASE_ACTIVE = ("slope", "rough", "climb", "shadow")   # "full" minus the comm term
FULL_ACTIVE = BASE_ACTIVE + ("comm",)
# name: (satellite indices, mask). Chosen to include coverage gaps and location-dependent cases.
CASES = {"1relay_m10": ([0], 10.0), "2relay_m10": ([0, 2], 10.0), "3relay_m10": ([0, 1, 2], 10.0),
         "1relay_m0_terrain": ([0], 0.0), "3relay_m45": ([0, 1, 2], 45.0)}
KEYS = ["comm_pct", "blackout_min", "longest_blackout_min", "length_m", "time_h", "energy_drive_wh",
        "energy_net_wh", "illumination_pct", "min_battery_wh", "slope_exposure_m", "risk_cost", "feasible"]

T = SUN = None
PAIRS = []


def case_config(name):
    ids, mask = CASES[name]
    c = copy.deepcopy(mission_config()["constellation"])
    c["satellites"] = [c["satellites"][i] for i in ids]
    c["mask_deg"] = mask
    return c


def make_pairs(n):
    """Seeded random start/goal pairs, 3-9 km apart, inside the largest passable region."""
    lab = components(passable_mask(T, ROVER))
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0
    cells = np.nonzero((lab == sizes.argmax()).ravel())[0]
    rng = np.random.default_rng(SEED)
    out = []
    while len(out) < n:
        a, b = rng.choice(cells, 2, replace=False)
        d = np.hypot(T.x[a] - T.x[b], T.y[a] - T.y[b])
        if 3000 <= d <= 9000:
            out.append((int(a), int(b)))
    return out


def row_of(env, path, t0, **extra):
    m = evaluate(env, ROVER, path, t0)[0]
    return {**extra, **{k: m[k] for k in KEYS}}


def comm_task(t_h):
    """All pairs x all relay cases for one departure time (shares illumination bins)."""
    t0 = t_h * 3600.0
    envs = {n: Env(T, SUN, RelayModel.from_config(case_config(n))) for n in CASES}
    lit = {}
    for e in envs.values():
        e._lit = lit
    any_env = envs["1relay_m10"]
    rows = []
    for p, (s, g) in enumerate(PAIRS):
        base = search(any_env, ROVER, "full", s, g, t0, active=BASE_ACTIVE)["path"]
        for name, env in envs.items():
            meta = dict(pair=p, start_h=t_h, case=name)
            rows.append(row_of(env, base, t0, variant="no_comm", wait_h=0, path_changed=0, **meta))
            for variant, w in (("comm_w2", 2.0), ("comm_w20", 20.0)):
                path = search(env, ROVER, "full", s, g, t0, {"comm": w}, active=FULL_ACTIVE)["path"]
                rows.append(row_of(env, path, t0, variant=variant, wait_h=0,
                                   path_changed=int(path != base), **meta))
            # schedule only: keep the comm-blind route, pick the departure delay with most coverage
            tries = [(row_of(env, base, t0 + 3600.0 * d), d) for d in DELAYS_H]
            best, d = max(tries, key=lambda x: (round(x[0]["comm_pct"], 2), -x[1]))
            # Waiting is charged hotel power (no solar credit during the wait), so timing is not a free lunch.
            best = {**best, "energy_net_wh": best["energy_net_wh"] + ROVER.hotel_w * d}
            rows.append({**meta, **best, "variant": "schedule_only", "wait_h": d, "path_changed": 0})
            path = search(env, ROVER, "full", s, g, t0 + 3600.0 * d, active=FULL_ACTIVE)["path"]
            row = row_of(env, path, t0 + 3600.0 * d, variant="schedule+comm_w2", wait_h=d,
                         path_changed=int(path != base), **meta)
            row["energy_net_wh"] += ROVER.hotel_w * d
            rows.append(row)
        print(f"  t0={t_h:g} h pair {p + 1}/{len(PAIRS)}", flush=True) if p % 6 == 0 else None
    return rows


def strategy_task(t_h):
    """Four contract strategies + single-objective variants (3-relay config for strategies' comm)."""
    t0 = t_h * 3600.0
    env = Env(T, SUN, RelayModel.from_config(case_config("1relay_m10")))
    variants = {"shortest": (), "terrain": STRATEGIES["terrain"][1], "energy_solar": STRATEGIES["energy_solar"][1],
                "full": FULL_ACTIVE, "only_slope": ("slope",), "only_climb": ("climb",),
                "only_shadow": ("shadow",), "only_comm": ("comm",)}
    rows = []
    for p, (s, g) in enumerate(PAIRS):
        for name, active in variants.items():
            path = search(env, ROVER, "full", s, g, t0, active=active)["path"]
            rows.append(row_of(env, path, t0, pair=p, start_h=t_h, variant=name))
    return rows


def boot_ci(per_pair, n=5000):
    rng = np.random.default_rng(SEED)
    v = np.asarray(per_pair, float)
    means = v[rng.integers(0, v.size, (n, v.size))].mean(1)
    return [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))]


def paired(df, variant, ref, metric, by=()):
    """Mean paired difference (variant - ref), bootstrap CI resampling start/goal pairs."""
    key = ["pair", "start_h", *by]
    a = df[df.variant == variant].set_index(key)[metric].astype(float)
    b = df[df.variant == ref].set_index(key)[metric].astype(float)
    per_pair = (a - b).groupby("pair").mean()
    return {"mean": float(per_pair.mean()), "ci95": boot_ci(per_pair), "median": float(per_pair.median()),
            "pairs_up": int((per_pair > 1e-6).sum()), "pairs_down": int((per_pair < -1e-6).sum()),
            "n_pairs": int(per_pair.size)}


def terrain_weight_and_checks():
    env = Env(T, SUN, RelayModel(None))
    sens, dj, straight = [], [], []
    passable = passable_mask(T, ROVER).ravel()
    for p, (s, g) in enumerate(PAIRS):
        for w in (0, 1, 4, 16, 64):
            path = search(env, ROVER, "terrain", s, g, weights={"slope": float(w)})["path"]
            sens.append(row_of(env, path, 0, pair=p, w_slope=w))
        tic = time.perf_counter()
        a = search(env, ROVER, "shortest", s, g)
        ta = time.perf_counter() - tic
        tic = time.perf_counter()
        d = search(env, ROVER, "shortest", s, g, heuristic=False)
        dj.append(dict(pair=p, cost_diff_m=a["cost"] - d["cost"], astar_expanded=a["expanded"],
                       dijkstra_expanded=d["expanded"], astar_s=ta, dijkstra_s=time.perf_counter() - tic))
        # unconstrained straight line: how much of it would cross impassable cells
        r0, c0 = divmod(s, T.nx)
        r1, c1 = divmod(g, T.nx)
        n = 4 * max(abs(r1 - r0), abs(c1 - c0)) + 1
        idx = np.round(np.linspace(r0, r1, n)).astype(int) * T.nx + np.round(np.linspace(c0, c1, n)).astype(int)
        dist = float(np.hypot(r1 - r0, c1 - c0) * T.cell_m)
        straight.append(dict(pair=p, straight_m=dist, frac_hazard=float((~passable[idx]).mean()),
                             shortest_over_straight=a["cost"] / dist))
    slopes = []
    for ms in (10.0, 15.0, 20.0):
        r = RoverParams(max_slope_deg=ms)
        lab = components(passable_mask(T, r))
        flat = lab.ravel()
        ok = sum(flat[s] > 0 and flat[s] == flat[g] for s, g in PAIRS)
        slopes.append(dict(max_slope_deg=ms, passable_fraction=float((lab > 0).mean()),
                           pairs_connected=int(ok), n_pairs=len(PAIRS)))
    return pd.DataFrame(sens), pd.DataFrame(dj), pd.DataFrame(straight), slopes


def spatial_controllability():
    """How much can *where you are* change the link? Sampled over passable cells and 96 h."""
    idx = np.nonzero(passable_mask(T, ROVER).ravel())[0][::17]
    out = {}
    for name in CASES:
        r = RelayModel.from_config(case_config(name))
        link = np.stack([r.evaluate(T, idx, s)[0].any(1) for s in np.arange(0, 96 * 3600, 1200.0)])
        f = link.mean(1)
        out[name] = {"availability_pct": float(100 * link.mean()),
                     "cell_min_pct": float(100 * link.mean(0).min()), "cell_max_pct": float(100 * link.mean(0).max()),
                     "time_location_matters_pct": float(100 * ((f > 0.02) & (f < 0.98)).mean())}
    return out


def sun_report():
    idx = np.nonzero(passable_mask(T, ROVER).ravel())[0][::23]
    centre = np.array([T.n // 2 + T.nx // 2])
    long = SunModel(t_min=0, t_max=370 * 86400.0, step=6 * 3600.0)
    days = np.arange(0, 355, 3)
    lit = []
    for d in days:
        lit.append(np.mean([illumination(T, long, idx, (d + h / 24) * 86400.0) for h in (0, 24, 48, 72)]))
    best = int(days[int(np.argmax(lit))])
    epoch = pd.Timestamp(mission_config()["surface_epoch_utc"])
    el = [float(elevation_gridaz(T, centre, SUN(h * 3600.0))[0][0]) for h in (0, 24, 48, 72)]
    return {"sun_elevation_deg_site_centre_at_0_24_48_72h": el,
            "lit_fraction_passable_epoch_window": float(lit[0]),
            "best_72h_window_start_within_1y": (epoch + pd.Timedelta(days=best)).strftime("%Y-%m-%d"),
            "lit_fraction_best_window": float(max(lit))}


def uv(path):
    r, c = np.divmod(np.asarray(path), T.nx)
    return (c + 0.5) * T.cell_m / 1000, (r + 0.5) * T.cell_m / 1000


def figures(sens, comm):
    ext = (0, T.nx * T.cell_m / 1000, T.ny * T.cell_m / 1000, 0)
    shade = LightSource(315, 35).hillshade(T.z, vert_exag=2, dx=T.cell_m, dy=T.cell_m)
    idx = np.arange(T.n)
    env = Env(T, SUN, RelayModel.from_config(case_config("1relay_m0_terrain")))
    lit = np.mean([illumination(T, SUN, idx, h * 3600.0) for h in range(0, 72, 3)], axis=0).reshape(T.z.shape)
    link = np.mean([env.relays.evaluate(T, idx, h * 3600.0)[0].any(1) for h in np.arange(0, 72, 0.5)],
                   axis=0).reshape(T.z.shape)
    layers = [("Elevation (m)", T.z, "gray"), ("Slope (deg, 50 m baseline)", T.slope, "Blues"),
              ("Roughness (m RMS, detrended)", np.minimum(T.rough, 1.5), "Blues"),
              ("Terrain class (0 flat .. 3 hazard)", classify(T.slope, ROVER.max_slope_deg), "Blues"),
              ("Sunlit fraction, first 72 h", lit, "cividis"),
              ("Link fraction, 1 relay, 0 deg mask, 72 h", link, "cividis")]
    fig, axes = plt.subplots(2, 3, figsize=(16, 10))
    for ax, (title, a, cmap) in zip(axes.ravel(), layers):
        im = ax.imshow(a, extent=ext, cmap=cmap)
        ax.set_title(title)
        ax.set_xlabel("km east of left edge (stereographic)")
        fig.colorbar(im, ax=ax, shrink=0.8)
    fig.suptitle("LOLA Site01 (connecting ridge), 50 m planning grid")
    fig.tight_layout()
    fig.savefig(OUT / "terrain_overlays.png", dpi=110)
    plt.close(fig)

    env = Env(T, SUN, RelayModel.from_config(case_config("1relay_m10")))
    s, g = endpoints(env, ROVER, _uv_to_idx(T, DEFAULT_START), _uv_to_idx(T, DEFAULT_GOAL))
    fig, ax = plt.subplots(figsize=(10, 10))
    ax.imshow(shade, extent=ext, cmap="gray")
    haz = ~passable_mask(T, ROVER)
    ax.imshow(np.ma.masked_where(~haz, haz), extent=ext, cmap="Reds", vmin=0, vmax=1.4, alpha=0.45)
    rows = []
    for (key, (label, _)), color, ls in zip(STRATEGIES.items(), COLORS, ["-", "--", "-.", ":"]):
        path = search(env, ROVER, key, s, g)["path"]
        m = evaluate(env, ROVER, path)[0]
        rows.append(dict(strategy=key, **{k: m[k] for k in KEYS}))
        ax.plot(*uv(path), color=color, ls=ls, lw=2.4, label=f"{key}: {m['length_m'] / 1000:.2f} km, "
                f">10 deg {m['slope_exposure_m'] / 1000:.1f} km, lit {m['illumination_pct']:.0f} %")
    for p, mark, name in ((s, "o", "start"), (g, "*", "goal")):
        ax.plot(*uv([p]), mark, color="white", mec="black", ms=14)
        ax.annotate(name, (uv([p])[0][0] + 0.15, uv([p])[1][0]), color="white")
    ax.legend(loc="upper left")
    ax.set_title("Default pair, one relay (red = impassable, slope > 15 deg)")
    fig.tight_layout()
    fig.savefig(OUT / "route_comparison.png", dpi=110)
    plt.close(fig)
    pd.DataFrame(rows).to_csv(OUT / "default_pair_strategies.csv", index=False)

    m = sens.groupby("w_slope")[["length_m", "slope_exposure_m"]].mean() / 1000
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, col, title in zip(axes, m.columns, ["Mean route length (km)", "Mean distance on > 10 deg (km)"]):
        ax.plot(range(len(m)), m[col], "o-", color=COLORS[0], lw=2)
        ax.set_xticks(range(len(m)), [str(i) for i in m.index])
        ax.set_xlabel("slope weight")
        ax.set_title(title)
        ax.set_ylim(0)
        ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(OUT / "weight_sensitivity.png", dpi=110)
    plt.close(fig)

    variants = ["comm_w2", "comm_w20", "schedule_only", "schedule+comm_w2"]
    fig, axes = plt.subplots(1, len(CASES), figsize=(18, 4.5), sharey=True)
    for ax, case in zip(axes, CASES):
        d = comm[comm.case == case].set_index(["variant", "pair", "start_h"]).comm_pct
        data = [(d.loc[v] - d.loc["no_comm"]).groupby("pair").mean().values for v in variants]
        bp = ax.boxplot(data, patch_artist=True, showmeans=True)
        for box, c in zip(bp["boxes"], COLORS):
            box.set_facecolor(c)
        ax.set_xticklabels(["route\nw=2", "route\nw=20", "wait\nonly", "wait +\nroute"])
        ax.axhline(0, color="#666666", lw=0.8)
        ax.set_title(case)
        ax.grid(axis="y", alpha=0.25)
    axes[0].set_ylabel("change in linked time vs comm-blind route (points)")
    fig.tight_layout()
    fig.savefig(OUT / "comm_effect.png", dpi=110)
    plt.close(fig)
    return rows


def main():
    global T, SUN, PAIRS
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="4 pairs, 1 start time (smoke test)")
    ap.add_argument("--workers", type=int, default=3)
    args = ap.parse_args()
    tic = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    T = load_terrain()
    assert not T.is_synthetic, "real LOLA terrain is required for these experiments (run scripts/fetch_data.py)"
    SUN = SunModel()
    PAIRS = make_pairs(4 if args.quick else 36)
    starts = START_H[:1] if args.quick else START_H

    with mp.get_context("fork").Pool(args.workers) as pool:
        comm_async = pool.map_async(comm_task, starts, chunksize=1)
        strat_async = pool.map_async(strategy_task, starts, chunksize=1)
        comm = pd.DataFrame([r for rows in comm_async.get() for r in rows])
        strat = pd.DataFrame([r for rows in strat_async.get() for r in rows])
    comm.to_csv(OUT / "comm_experiment.csv", index=False)
    strat.to_csv(OUT / "strategy_multi_pair.csv", index=False)
    sens, dj, straight, slopes = terrain_weight_and_checks()
    sens.to_csv(OUT / "terrain_weight_sensitivity.csv", index=False)
    dj.to_csv(OUT / "astar_vs_dijkstra.csv", index=False)
    straight.to_csv(OUT / "straight_line_unconstrained.csv", index=False)
    spatial = spatial_controllability()
    sun = sun_report()
    default_rows = figures(sens, comm)

    stats = {"n_pairs": len(PAIRS), "start_offsets_h": starts, "seed": SEED,
             "weights": DEFAULT_WEIGHTS, "cases": {k: case_config(k) for k in CASES},
             "spatial_controllability": spatial, "sun": sun, "max_slope_sensitivity": slopes, "comm": {},
             "strategies_vs_shortest": {}}
    metrics = ["comm_pct", "blackout_min", "longest_blackout_min", "length_m", "energy_drive_wh",
               "energy_net_wh", "illumination_pct", "min_battery_wh"]
    for case in CASES:
        d = comm[comm.case == case]
        stats["comm"][case] = {
            v: {**{m: paired(d, v, "no_comm", m) for m in metrics},
                "routes_changed_pct": float(100 * d[d.variant == v].path_changed.mean()),
                "mean_wait_h": float(d[d.variant == v].wait_h.mean())}
            for v in ("comm_w2", "comm_w20", "schedule_only", "schedule+comm_w2")}
        stats["comm"][case]["no_comm_mean"] = {m: float(d[d.variant == "no_comm"][m].mean()) for m in metrics}
    for v in strat.variant.unique():
        d = strat[strat.variant == v]
        stats["strategies_vs_shortest"][v] = {
            "mean": {m: float(d[m].mean()) for m in KEYS if m != "feasible"},
            "feasible_pct": float(100 * d.feasible.mean()),
            "paired_diff": {m: paired(strat, v, "shortest", m) for m in
                            ["length_m", "slope_exposure_m", "energy_drive_wh", "energy_net_wh",
                             "illumination_pct", "comm_pct"]} if v != "shortest" else None}
    stats["astar_vs_dijkstra"] = {"max_abs_cost_diff_m": float(dj.cost_diff_m.abs().max()),
                                  **{k: float(dj[k].mean()) for k in
                                     ["astar_expanded", "dijkstra_expanded", "astar_s", "dijkstra_s"]}}
    stats["unconstrained_straight_line"] = {
        "pairs_crossing_impassable": int((straight.frac_hazard > 0).sum()),
        "mean_fraction_impassable": float(straight.frac_hazard.mean()),
        "mean_shortest_over_straight": float(straight.shortest_over_straight.mean())}
    stats["runtime_s"] = time.time() - tic
    (OUT / "stats.json").write_text(json.dumps(stats, indent=1))
    write_summary(stats, default_rows)
    print(f"done in {stats['runtime_s']:.0f} s -> {OUT}")


def ci(p, nd=2):
    return f"{p['mean']:+.{nd}f} [{p['ci95'][0]:+.{nd}f}, {p['ci95'][1]:+.{nd}f}]"


def answer(s):
    """Plain-language reading of the paired statistics (all numbers come from stats)."""
    gap = [c for c in CASES if s["comm"][c]["no_comm_mean"]["comm_pct"] < 99.9]

    def rng(variant, metric, nd=1):
        v = [s["comm"][c][variant][metric]["mean"] for c in gap]
        return f"{min(v):+.{nd}f} to {max(v):+.{nd}f}"

    waits = [s["comm"][c]["schedule_only"]["mean_wait_h"] for c in gap]

    return ["## Research question", "",
            "*Does jointly optimising rover motion and relay availability improve connectivity and resource "
            "efficiency?* In this model: route shaping alone (a planner that cannot wait) gave **no material gain**, and "
            "not for resources. Choosing a departure time is a different, wait-capable decision, and its search is an "
            "exhaustive best of 12 delays scored with the exact evaluator, so it is not a like-for-like contest "
            "against a one-shot binned route search.", "",
            f"- Route only (cases with gaps): linked time {rng('comm_w2', 'comm_pct', 2)} points (w=2), "
            f"{rng('comm_w20', 'comm_pct', 2)} (w=20); blackout {rng('comm_w20', 'blackout_min')} min (w=20); "
            f"net energy {rng('comm_w20', 'energy_net_wh', 0)} Wh (positive = worse).",
            f"- Departure timing only: linked time {rng('schedule_only', 'comm_pct')} points, blackout "
            f"{rng('schedule_only', 'blackout_min')} min, for a "
            f"{min(waits):.1f}-{max(waits):.1f} h average wait and "
            f"{rng('schedule_only', 'energy_net_wh', 0)} Wh net energy (hotel load during the wait is charged, solar credit during the wait is not).",
            f"- Timing plus comm-aware route: {rng('schedule+comm_w2', 'comm_pct')} points, no better than timing alone.",
            "- Full coverage (3 relays, 10 deg): nothing to optimise; routes are unchanged.",
            "- Why: gaps come mainly from relay orbit phase, which affects the whole site at once. Much of the "
            "blackout-minute reduction comes with shorter routes, not better-connected places.", ""]


def write_summary(s, default_rows):
    L = ["# Rover experiment results (generated by experiments/run_rover.py)", "",
         f"Real LOLA Site01 terrain (nominal 5 m product, about 90 % of pixels interpolated), 50 m planning grid. {s['n_pairs']} seeded start/goal pairs (3-9 km), departures "
         f"{s['start_offsets_h']} h after the surface epoch. Intervals are 95 % bootstrap CIs over pairs. "
         "Simulation results with assumed rover, relay and radio parameters; not validated performance.", "",
         *answer(s), "## Can location change the link at all?", "",
         "| case | availability % | worst-best cell % | % of time location matters |", "|---|---|---|---|"]
    for k, v in s["spatial_controllability"].items():
        L.append(f"| {k} | {v['availability_pct']:.1f} | {v['cell_min_pct']:.1f} - {v['cell_max_pct']:.1f} | "
                 f"{v['time_location_matters_pct']:.1f} |")
    L += ["", "## Comm-aware routing and scheduling vs the identical comm-blind planner", "",
          "| case | variant | linked time (points) | blackout (min) | length (m) | net energy (Wh) | routes changed % | wait h |",
          "|---|---|---|---|---|---|---|---|"]
    for case, d in s["comm"].items():
        b = d["no_comm_mean"]
        L.append(f"| {case} | comm-blind (absolute) | {b['comm_pct']:.2f} % | {b['blackout_min']:.1f} | "
                 f"{b['length_m']:.0f} | {b['energy_net_wh']:.0f} | - | 0 |")
        for v, x in d.items():
            if v != "no_comm_mean":
                L.append(f"| {case} | {v} | {ci(x['comm_pct'])} | {ci(x['blackout_min'], 1)} | {ci(x['length_m'], 0)} | "
                         f"{ci(x['energy_net_wh'], 0)} | {x['routes_changed_pct']:.0f} | {x['mean_wait_h']:.1f} |")
    L += ["", "Net energy = consumption minus solar input (negative = surplus; battery capped, so surplus "
          "can be unusable).", "", "## Strategies over all pairs (comm = 1 relay, 10 deg mask)", "",
          "| variant | length m | m on >10 deg | drive Wh | net Wh | lit % | linked % | feasible % |",
          "|---|---|---|---|---|---|---|---|"]
    for v, x in s["strategies_vs_shortest"].items():
        m = x["mean"]
        L.append(f"| {v} | {m['length_m']:.0f} | {m['slope_exposure_m']:.0f} | {m['energy_drive_wh']:.0f} | "
                 f"{m['energy_net_wh']:.0f} | {m['illumination_pct']:.1f} | {m['comm_pct']:.1f} | {x['feasible_pct']:.0f} |")
    L += ["", "Paired differences vs shortest:", "",
          "| variant | length m | m on >10 deg | lit % points | net Wh |", "|---|---|---|---|---|"]
    for v in ("terrain", "energy_solar", "full"):
        p = s["strategies_vs_shortest"][v]["paired_diff"]
        L.append(f"| {v} | {ci(p['length_m'], 0)} | {ci(p['slope_exposure_m'], 0)} | "
                 f"{ci(p['illumination_pct'])} | {ci(p['energy_net_wh'], 0)} |")
    u, a, sun = s["unconstrained_straight_line"], s["astar_vs_dijkstra"], s["sun"]
    L += ["", "## Baselines and checks", "",
          f"- 'shortest' minimises distance and avoids only cells with slope > {ROVER.max_slope_deg:g} deg (and "
          "diagonal corner cutting). An unconstrained straight line would cross impassable cells for "
          f"{u['pairs_crossing_impassable']}/{s['n_pairs']} pairs ({100 * u['mean_fraction_impassable']:.0f} % of its "
          f"length on average); the hazard-avoiding path is {u['mean_shortest_over_straight']:.2f}x the straight distance.",
          f"- A* vs Dijkstra: max cost difference {a['max_abs_cost_diff_m']:.2e} m; expanded nodes "
          f"{a['astar_expanded']:.0f} vs {a['dijkstra_expanded']:.0f}; {a['astar_s']:.2f} s vs {a['dijkstra_s']:.2f} s.",
          "- Max-slope sensitivity: " + "; ".join(
              f"{x['max_slope_deg']:g} deg: {100 * x['passable_fraction']:.0f} % passable, "
              f"{x['pairs_connected']}/{x['n_pairs']} pairs connected" for x in s["max_slope_sensitivity"]) + ".",
          "- Sun elevation at site centre at 0/24/48/72 h: "
          + ", ".join(f"{e:.2f}" for e in sun["sun_elevation_deg_site_centre_at_0_24_48_72h"])
          + f" deg; sunlit fraction of passable terrain {100 * sun['lit_fraction_passable_epoch_window']:.0f} % "
          f"(best 72 h window within a year: {sun['best_72h_window_start_within_1y']}, "
          f"{100 * sun['lit_fraction_best_window']:.0f} %).", "",
          "## Default pair (one relay)", "", "| strategy | length m | m >10 deg | lit % | linked % | min battery Wh |",
          "|---|---|---|---|---|---|"]
    for r in default_rows:
        L.append(f"| {r['strategy']} | {r['length_m']:.0f} | {r['slope_exposure_m']:.0f} | "
                 f"{r['illumination_pct']:.1f} | {r['comm_pct']:.1f} | {r['min_battery_wh']:.0f} |")
    L += ["", "Files: stats.json, *.csv, terrain_overlays.png, route_comparison.png, weight_sensitivity.png, "
          "comm_effect.png"]
    (OUT / "SUMMARY.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
