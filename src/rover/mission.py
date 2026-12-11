"""Strategy cost construction, route search and route evaluation (battery, light, comms)."""
import math
import time

import numpy as np

from lunar_orbit.service import DEFAULT_HYSTERESIS_DEG, select_active
from terrain.analysis import hazard_mask
from terrain.sun import illumination

from .energy import motion_power_w
from .planner import astar, components, snap_to

DEFAULT_WEIGHTS = {"slope": 4.0, "rough": 1.0, "climb": 1.0, "shadow": 2.0, "comm": 2.0}
ROUGH_REF_M = 1.0
BIN_S = 600.0
STRATEGIES = {  # key: (label, active weight names)
    "shortest": ("Shortest (distance only; avoids only slope > max)", ()),
    "terrain": ("Terrain-safe (slope + roughness)", ("slope", "rough")),
    "energy_solar": ("Energy + illumination (climb + shadow)", ("climb", "shadow")),
    "full": ("Terrain + energy + illumination + relay comms", ("slope", "rough", "climb", "shadow", "comm")),
}


class Env:
    """Terrain + Sun + relays with per-time-bin caches of illumination and link state."""

    def __init__(self, terrain, sun, relays, bin_s=BIN_S, link_stride=1):
        """link_stride > 1 evaluates relay links for the SEARCH on every n-th cell (faster);
        route metrics are always evaluated exactly."""
        self.t, self.sun, self.relays, self.bin_s = terrain, sun, relays, bin_s
        self._lit, self._link = {}, {}
        self._all = np.arange(terrain.n)
        grid = self._all.reshape(terrain.ny, terrain.nx)[::link_stride, ::link_stride]
        self._sub, self._sub_shape, self._stride = grid.ravel(), grid.shape, link_stride

    def lit_bin(self, b):
        v = self._lit.get(b)
        if v is None:
            v = self._lit[b] = np.round(illumination(self.t, self.sun, self._all, (b + 0.5) * self.bin_s) * 255
                                        ).astype(np.uint8)
        return v

    def link_bin(self, b):
        v = self._link.get(b)
        if v is None:
            v = self.relays.evaluate(self.t, self._sub, (b + 0.5) * self.bin_s)[0].any(1)
            if self._stride > 1:
                n = self._stride
                v = np.repeat(np.repeat(v.reshape(self._sub_shape), n, 0), n, 1)[:self.t.ny, :self.t.nx].ravel()
            self._link[b] = v
        return v


def passable_mask(terrain, rover):
    return ~hazard_mask(terrain.slope, rover.max_slope_deg)


def static_factor(terrain, rover, weights, active):
    f = np.ones(terrain.z.shape)
    if "slope" in active:
        f += weights["slope"] * np.minimum(terrain.slope / rover.max_slope_deg, 1.0) ** 2
    if "rough" in active:
        f += weights["rough"] * np.minimum(terrain.rough / ROUGH_REF_M, 2.0)
    return f


def search(env, rover, key, start, goal, t0=0.0, weights=None, heuristic=True, active=None):
    """Run one strategy (flat start/goal indices). Returns astar() result or None."""
    w = {**DEFAULT_WEIGHTS, **(weights or {})}
    active = STRATEGIES[key][1] if active is None else active
    ws = w["shadow"] if "shadow" in active else 0.0
    wc = w["comm"] if "comm" in active and env.relays.ids else 0.0
    dyn = None
    if ws or wc:
        def dyn(b):
            extra = np.zeros(env.t.n)
            if ws:
                extra += ws * (1.0 - env.lit_bin(b) / 255.0)
            if wc:
                extra += wc * ~env.link_bin(b)
            # a float32 view indexes like a list at a fraction of the memory (slow routes span
            # hundreds of time bins; lists of 100k floats each exhausted a 4 GB machine)
            return memoryview(extra.astype(np.float32))
    return astar(passable_mask(env.t, rover), static_factor(env.t, rover, w, active), env.t.cell_m,
                 start, goal, z=env.t.z, climb_w=(w["climb"] / rover.crr) if "climb" in active else 0.0,
                 dyn=dyn, speed=rover.speed_mps, t0=t0, bin_s=env.bin_s, heuristic=heuristic)


def endpoints(env, rover, start, goal):
    """Snap endpoints onto the largest connected passable region."""
    lab = components(passable_mask(env.t, rover))
    sizes = np.bincount(lab.ravel())
    sizes[0] = 0
    main = lab == sizes.argmax() if sizes.max() else lab > 0
    return snap_to(main, start), snap_to(main, goal)


def evaluate(env, rover, path, t0=0.0):
    """Exact (un-binned) simulation of a route. Times in the profile are relative to departure."""
    t = env.t
    idx = np.asarray(path)
    row, col = np.divmod(idx, t.nx)
    dr, dc = np.diff(row), np.diff(col)
    seg = np.hypot(dr, dc) * t.cell_m
    z = t.z.ravel()[idx]
    grade = np.arctan(np.diff(z) / np.where(seg > 0, seg, 1))
    heading = np.arctan2(dc, -dr)
    turn = np.zeros_like(seg)
    if seg.size > 1:
        turn[1:] = np.abs((np.diff(heading) + math.pi) % (2 * math.pi) - math.pi)
    dt = seg / rover.speed_mps + np.degrees(turn) / rover.turn_rate_dps
    dist = np.concatenate([[0], np.cumsum(seg)])
    ts = np.concatenate([[0], np.cumsum(dt)])
    mid = t0 + 0.5 * (ts[:-1] + ts[1:])
    # state is sampled at segment midpoints, on the destination cell
    cells = idx[1:] if seg.size else idx[:0]
    if seg.size:
        lit = illumination(t, env.sun, cells, mid)
        link, margin = env.relays.evaluate(t, cells, mid)
    else:
        lit, link, margin = np.zeros(0), np.zeros((0, len(env.relays.ids)), bool), np.zeros((0, len(env.relays.ids)))
    linked = link.any(1)
    drive_wh = motion_power_w(rover, grade) * (seg / rover.speed_mps) / 3600 + turn * rover.turn_wh_per_rad
    use_wh = drive_wh + (rover.hotel_w + rover.comm_w * linked) * dt / 3600
    gain_wh = rover.solar_w * lit * dt / 3600
    batt = [rover.battery_wh]
    for u, g in zip(use_wh, gain_wh):
        batt.append(min(rover.battery_wh, batt[-1] - u + g))
    batt = np.array(batt)
    total_t = float(ts[-1])
    slope = t.slope.ravel()[idx]
    sm = 0.5 * (slope[1:] + slope[:-1])
    rough = t.rough.ravel()[idx]
    rm = 0.5 * (rough[1:] + rough[:-1])
    black = np.where(linked, 0.0, dt)
    longest = run = 0.0
    for b in black:
        run = run + b if b > 0 else 0.0
        longest = max(longest, run)
    metrics = {
        "length_m": float(dist[-1]), "time_h": total_t / 3600,
        "max_slope_deg": float(slope.max()),
        "mean_slope_deg": float((sm * seg).sum() / seg.sum()) if seg.size else float(slope[0]),
        "slope_exposure_m": float(seg[sm > 10.0].sum()),
        "risk_cost": float((seg * ((sm / rover.max_slope_deg) ** 2 + np.minimum(rm / ROUGH_REF_M, 2))).sum()),
        "energy_drive_wh": float(drive_wh.sum()), "energy_net_wh": float((use_wh - gain_wh).sum()),
        "illumination_pct": float(100 * (lit * dt).sum() / total_t) if total_t else 0.0,
        "comm_pct": float(100 * (linked * dt).sum() / total_t) if total_t else 0.0,
        "blackout_min": float(black.sum() / 60), "longest_blackout_min": float(longest / 60),
        "feasible": bool(batt.min() >= 0 and slope.max() <= rover.max_slope_deg + 1e-6),
        "min_battery_wh": float(batt.min())}
    nvis = link.sum(1)
    first = lambda a: np.concatenate([a[:1], a]) if a.size else np.zeros(1)
    profile = {"dist_m": dist, "t_s": ts, "elev_m": z, "slope_deg": slope, "battery_wh": batt,
               "visible_relays": first(nvis).astype(int), "sunlit": (first(lit) > 0.5).astype(int)}
    # same active-relay rule as the lunar coverage service (highest, with hysteresis)
    el = env.relays.elevations(t, cells, mid) if seg.size else np.zeros_like(margin)
    active = (select_active(np.where(link, el, -999.0), -998.0, DEFAULT_HYSTERESIS_DEG)
              if link.shape[1] else np.full(len(lit), -1))
    profile["battery_wh"] = np.maximum(batt, 0.0)
    empty = np.nonzero(batt < 0)[0]
    metrics["depleted_at_m"] = float(dist[empty[0]]) if empty.size else None
    return metrics, profile, _events(env, rover, ts, active, lit, batt)


def _events(env, rover, ts, active, lit, batt):
    ev = [(0.0, "depart", "Rover departs")]
    prev, was_lit, low = None, None, False
    for k in range(len(lit)):
        s = float(ts[k])
        cur = int(active[k])
        if cur >= 0:
            name = env.relays.ids[cur]
            if prev is None:
                ev.append((s, "comm_acquired", f"Link via {name}"))
            elif prev < 0:
                ev.append((s, "comm_acquired", f"Link restored via {name}"))
            elif cur != prev:
                ev.append((s, "handover", f"Handover {env.relays.ids[prev]} -> {name}"))
        elif prev is None or prev >= 0:
            ev.append((s, "comm_lost", "No relay link (blackout)"))
        prev = cur
        sunny = bool(lit[k] > 0.5)
        if was_lit is not None and sunny != was_lit:
            ev.append((s, "sunlit" if sunny else "shadow", "Entered sunlight" if sunny else "Entered shadow"))
        was_lit = sunny
        if not low and batt[k + 1] < 0.2 * rover.battery_wh:
            ev.append((s, "battery_low", "Battery below 20 %"))
            low = True
        if batt[k + 1] < 0:
            # the rover stops here; nothing after this point happens
            ev.append((s, "battery_empty", "Battery depleted: rover stops here, goal not reached"))
            break
    else:
        ev.append((float(ts[-1]), "arrive", "Rover reaches the goal"))
    return [{"t_s": float(a), "kind": b, "text": c} for a, b, c in ev]


def run_strategy(env, rover, key, start, goal, t0=0.0, weights=None):
    t_start = time.perf_counter()
    res = search(env, rover, key, start, goal, t0, weights)
    return res, time.perf_counter() - t_start
