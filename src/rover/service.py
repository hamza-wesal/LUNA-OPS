"""Rover planning service (JSON-serialisable; see docs/interfaces.md)."""
import json
import math
from dataclasses import asdict
from functools import lru_cache

import numpy as np

from terrain.dem import load_terrain
from terrain.sun import SunModel, mission_config, parse_utc, surface_epoch

from .comm import LINK, RelayModel
from .energy import RoverParams
from .mission import DEFAULT_WEIGHTS, STRATEGIES, Env, endpoints, evaluate, run_strategy

DEFAULT_START = [0.58, 0.74]
DEFAULT_GOAL = [0.80, 0.28]
MAX_SNAP_M = 250.0  # larger moves of a start/goal are refused rather than silently applied

ASSUMPTIONS = [
    "Terrain: LOLA 5 m/pix Site01 LDEM block-averaged to 50 m; ~90 % of 5 m pixels are interpolated, so small rocks/craters are NOT resolved.",
    "Cell slope = worst of four 25 m-baseline slopes; cells above max_slope_deg are impassable. All strategies avoid exactly these cells and nothing else is hard-blocked.",
    "Energy, mass, speed, solar and battery values are engineering estimates; no thermal model, no regeneration, constant speed, no waiting.",
    "Sun from DE421 + lunar orientation kernel (MOON_ME); shadows from a 72-azimuth terrain horizon out to 300 km; linear solar-disk fraction.",
    "Relay positions follow the configured propagation model; relay link = elevation >= max(mask, terrain horizon) and an assumed S-band budget margin >= 0.",
    "A* is optimal for static costs; with time-varying light/comm terms it keeps one label per cell (approximation; this service uses 15-min bins and 100 m link sampling in the search).",
]


def default_rover() -> dict:
    p = asdict(RoverParams())
    return {**p, "start": list(DEFAULT_START), "goal": list(DEFAULT_GOAL), "weights": dict(DEFAULT_WEIGHTS)}


@lru_cache(maxsize=1)
def _sun():
    return SunModel(t_max=45 * 86400.0)   # latest departure (25 d) plus a very slow traverse


@lru_cache(maxsize=3)
def _env(constellation_json):
    return Env(load_terrain(), _sun(), RelayModel.from_config(json.loads(constellation_json)), bin_s=900.0,
               link_stride=2)


def clean(v):
    """numpy -> plain JSON types; NaN/inf -> None."""
    if isinstance(v, dict):
        return {k: clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, np.ndarray):
        return clean(v.tolist())
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return round(float(v), 4) if math.isfinite(v) else None
    return v


def _uv_to_idx(t, uv):
    if not isinstance(uv, (list, tuple)) or len(uv) != 2 or not all(
            isinstance(x, (int, float)) and not isinstance(x, bool) for x in uv):
        raise ValueError("start/goal must be [u, v] numbers")
    u, v = uv
    if not (0 <= u <= 1 and 0 <= v <= 1):
        raise ValueError("start/goal must be [u, v] within [0, 1]")
    return int(min(v * t.ny, t.ny - 1)) * t.nx + int(min(u * t.nx, t.nx - 1))


def _idx_to_uv(t, idx):
    r, c = np.divmod(np.asarray(idx), t.nx)
    return np.stack([(c + 0.5) / t.nx, (r + 0.5) / t.ny], axis=-1)


def plan(request: dict | None = None, constellation: dict | None = None) -> dict:
    """request: default_rover() keys to override, plus optional strategies:[key] and
    start_offset_h or start_utc (departure relative to the surface epoch)."""
    req = request or {}
    if not isinstance(req, dict):
        raise ValueError("request must be an object")
    rover = RoverParams.from_dict(req)
    wanted = req.get("weights") or {}
    if not isinstance(wanted, dict):
        raise ValueError("weights must be an object")
    try:
        weights = {**DEFAULT_WEIGHTS, **{k: float(v) for k, v in wanted.items() if k in DEFAULT_WEIGHTS}}
        offset_h = float(req.get("start_offset_h", 0.0))
    except (TypeError, ValueError, OverflowError):
        raise ValueError("weights and start_offset_h must be numbers") from None
    if any(not (0 <= v < 1e4) for v in weights.values()):
        raise ValueError("weights must be non-negative")
    # validate the strategy list before any search: repeats would multiply the run time
    keys = req.get("strategies") or list(STRATEGIES)
    if not isinstance(keys, list) or not all(isinstance(k, str) for k in keys):
        raise ValueError("strategies must be a list of strategy keys")
    keys = list(dict.fromkeys(keys))
    unknown = [k for k in keys if k != "dijkstra" and k not in STRATEGIES]
    if unknown:
        raise ValueError(f"unknown strategy {unknown[0][:40]!r}")
    if req.get("start_utc"):
        t0 = (parse_utc(req["start_utc"]) - surface_epoch()).total_seconds()
    else:
        t0 = 3600.0 * offset_h
    if not -47 * 3600 <= t0 <= 25 * 86400:
        raise ValueError("departure must be within -47 h .. +25 d of the surface epoch")
    env = _env(json.dumps(constellation or mission_config()["constellation"], sort_keys=True))
    env._lit.clear()
    env._link.clear()
    t = env.t
    s0 = _uv_to_idx(t, req.get("start") or DEFAULT_START)
    g0 = _uv_to_idx(t, req.get("goal") or DEFAULT_GOAL)
    s, g = endpoints(env, rover, s0, g0)
    for name, want, got in (("Start", s0, s), ("Goal", g0, g)):
        moved = math.hypot(*np.subtract(divmod(got, t.nx), divmod(want, t.nx))) * t.cell_m
        if moved > MAX_SNAP_M:
            raise ValueError(f"{name} is not reachable at a {rover.max_slope_deg:g} deg slope limit: the nearest "
                             f"reachable ground is {moved:.0f} m away. Pick another point or raise the limit.")
    out = []
    for key in keys:
        if key == "dijkstra":
            from .mission import search
            import time
            tic = time.perf_counter()
            res = search(env, rover, "shortest", s, g, t0, weights, heuristic=False)
            sec, label = time.perf_counter() - tic, "Dijkstra (distance only, no heuristic)"
        else:
            res, sec = run_strategy(env, rover, key, s, g, t0, weights)
            label = STRATEGIES[key][0]
        item = {"key": key, "label": label, "found": res is not None, "path_uv": [], "path_elev_m": [],
                "metrics": None, "profile": None, "events": []}
        if res is not None:
            metrics, profile, events = evaluate(env, rover, res["path"], t0)
            if t0 + metrics["time_h"] * 3600.0 > env.sun.t[-1]:
                raise ValueError("this traverse runs past the end of the Sun table; depart earlier or drive faster")
            if (s, g) != (s0, g0):
                events.insert(0, {"t_s": 0.0, "kind": "snap",
                                  "text": "Start/goal moved to nearest reachable terrain"})
            events = [{**e, "t_s": e["t_s"] + t0} for e in events]  # relative to surface epoch
            item.update(path_uv=_idx_to_uv(t, res["path"]), path_elev_m=profile["elev_m"],
                        metrics={**metrics, "compute_s": sec}, profile=profile, events=events)
        out.append(item)
    return clean({"grid": {"width": t.nx, "height": t.ny, "cell_m": t.cell_m},
                  "start": _idx_to_uv(t, s), "goal": _idx_to_uv(t, g), "strategies": out, "weights": weights,
                  "assumptions": ASSUMPTIONS + [f"Assumed link budget: {LINK['frequency_hz'] / 1e9:g} GHz, {LINK['tx_power_w']:g} W, "
                                                f"{LINK['tx_gain_dbi']:g} dBi, G/T {LINK['rx_g_over_t_dbk']:g} dB/K, "
                                                f"{LINK['data_rate_bps'] / 1000:g} kbps.",
                                                f"Departure at t = {t0 / 3600:.1f} h after the surface epoch."]
                  + (["SYNTHETIC TERRAIN - not real lunar data."] if t.is_synthetic else [])})
