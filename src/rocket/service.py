"""JSON-serialisable rocket ascent service. Illustrative vehicle, not flight software."""
import copy
import math

from common.constants import G0

from .dynamics import RE, MU, ascent

STEP_S = 0.5

_DEFAULT = {
    "name": "LUNA-OPS illustrative two-stage launcher",
    "payload_kg": 4000.0, "fairing_kg": 1900.0, "fairing_jettison_alt_km": 110.0,
    "diameter_m": 3.7, "cd": 0.4,
    "stages": [
        {"name": "Stage 1", "dry_kg": 25000.0, "prop_kg": 400000.0, "thrust_kN": 7400.0, "isp_s": 300.0},
        {"name": "Stage 2", "dry_kg": 4500.0, "prop_kg": 105000.0, "thrust_kN": 950.0, "isp_s": 345.0},
    ],
    "launch_lat_deg": 28.5, "earth_rotation": True,
    "vertical_rise_s": 10.0, "pitch_over_s": 10.0, "kick_deg": None,
    "max_accel_g": 6.0, "stage_sep_coast_s": 5.0,
}


def default_vehicle() -> dict:
    return copy.deepcopy(_DEFAULT)


def _num(d, key, lo, hi, where="vehicle"):
    try:
        val = float(d[key])
    except (KeyError, TypeError, ValueError, OverflowError):
        raise ValueError(f"{where}.{key} must be a number") from None
    if not (math.isfinite(val) and lo <= val <= hi):
        raise ValueError(f"{where}.{key}={val} outside [{lo}, {hi}]")
    return val


def _validate(vehicle):
    if vehicle is not None and not isinstance(vehicle, dict):
        raise ValueError("vehicle must be an object")
    v = default_vehicle()
    v.update(copy.deepcopy(vehicle or {}))
    for key, lo, hi in (("payload_kg", 0, 1e6), ("fairing_kg", 0, 1e5),
                        ("fairing_jettison_alt_km", 0, 2000), ("diameter_m", 0.1, 30),
                        ("cd", 0, 5), ("launch_lat_deg", -90, 90), ("vertical_rise_s", 1, 60),
                        ("pitch_over_s", 1, 60), ("max_accel_g", 1.5, 20),
                        ("stage_sep_coast_s", 0, 60)):
        v[key] = _num(v, key, lo, hi)
    if v.get("kick_deg") is not None:
        v["kick_deg"] = _num(v, "kick_deg", 0, 45)
    if not isinstance(v["stages"], list) or not 1 <= len(v["stages"]) <= 5:
        raise ValueError("vehicle.stages must contain 1 to 5 stages")
    if not isinstance(v["earth_rotation"], bool):
        raise ValueError("vehicle.earth_rotation must be true or false")
    for i, st in enumerate(v["stages"]):
        if not isinstance(st, dict):
            raise ValueError(f"stages[{i}] must be an object")
        name = st.setdefault("name", f"Stage {i + 1}")
        if not isinstance(name, str) or not (0 < len(name) <= 60 and name.isprintable()):
            raise ValueError(f"stages[{i}].name must be 1-60 printable characters")
        for key, lo, hi in (("dry_kg", 1, 1e7), ("prop_kg", 1, 1e7),
                            ("thrust_kN", 0.1, 1e5), ("isp_s", 50, 1000)):
            st[key] = _num(st, key, lo, hi, f"stages[{i}]")
    return v


def ideal_dv_per_stage(v) -> list:
    """Tsiolkovsky dv per stage (m/s); fairing counted during stage 1 only."""
    out = []
    stages = v["stages"]
    for i, st in enumerate(stages):
        m0 = v["payload_kg"] + sum(s["dry_kg"] + s["prop_kg"] for s in stages[i:])
        if i == 0:
            m0 += v["fairing_kg"]
        out.append(st["isp_s"] * G0 * math.log(m0 / (m0 - st["prop_kg"])))
    return out


def _score(res):
    if res["achieved"]:
        # most propellant left (expressed as mass fraction left in the final stage)
        return (2, res["stage"] * -1.0, res["prop_left"])
    return (1, 0.0, res["perigee_m"]) if res["status"] != "impact" else (0, 0.0, res["t_s"])


def _find_kick(v, target_m):
    """Deterministic 1-D search of the pitch-over angle: coarse log grid, then refine."""
    cache = {}

    def run(k):
        if k not in cache:
            cache[k] = _score(ascent(v, target_m, k, STEP_S))
        return cache[k]

    grid = [0.1 * (300.0 ** (i / 15)) for i in range(16)]  # 0.1 .. 30 deg
    for k in grid:
        run(k)
    best = max(cache, key=cache.get)
    i = grid.index(best)
    lo, hi = grid[max(i - 1, 0)], grid[min(i + 1, len(grid) - 1)]
    for _ in range(2):
        pts = [lo + (hi - lo) * j / 6 for j in range(1, 6)]
        for k in pts:
            run(k)
        best = max(cache, key=cache.get)
        half = (hi - lo) / 6
        lo, hi = max(best - half, 0.05), best + half
    return max(cache, key=cache.get)


def simulate(vehicle: dict | None = None, target_alt_km=200) -> dict:
    v = _validate(vehicle)
    target = _num({"target_alt_km": target_alt_km}, "target_alt_km", 130, 2000, "request")
    target_m = target * 1e3
    kick = v["kick_deg"] if v["kick_deg"] is not None else _find_kick(v, target_m)
    res = ascent(v, target_m, kick, STEP_S, record=True)

    rows = res["series"]
    stride = max(1, len(rows) // 600)
    keep = sorted(set(range(0, len(rows), stride)) | {len(rows) - 1} if rows else set())
    keys = ("t_s", "alt_km", "downrange_km", "vel_ms", "accel_g", "mass_kg", "q_kpa",
            "fpa_deg", "x_km", "y_km", "stage")
    series = {k: [] for k in keys}
    for i in keep:
        t, x, y, vx, vy, m, acc, q, stage, th_e = rows[i]
        r, sp = math.hypot(x, y), math.hypot(vx, vy)
        fpa = math.degrees(math.asin(max(-1.0, min(1.0, (x * vx + y * vy) / (r * sp))))) if sp > 1e-6 else 90.0
        vals = (t, (r - RE) / 1e3, RE * (math.atan2(x, y) - th_e) / 1e3, sp, acc / G0, m,
                q / 1e3, fpa, x / 1e3, y / 1e3, stage)
        for k, val in zip(keys, vals):
            series[k].append(int(val) if k == "stage" else round(val, 4))

    # propellant / delta-v still available after cutoff (incl. unlit stages)
    remaining_prop, remaining_dv = 0.0, 0.0
    if res["status"] in ("cutoff", "depleted"):
        k = res["stage"]
        m, prop = res["mass"], res["prop_left"]
        while True:
            remaining_prop += prop
            remaining_dv += v["stages"][k]["isp_s"] * G0 * math.log(m / (m - prop))
            m -= prop + v["stages"][k]["dry_kg"]
            k += 1
            if k >= len(v["stages"]):
                break
            prop = v["stages"][k]["prop_kg"]

    per_stage = ideal_dv_per_stage(v)
    closure = (res["ideal_used"] - res["gravity"] - res["drag"] - res["steering"]
               - (res["v_ms"] - res["v0_ms"]))
    outcome = ("parking orbit achieved" if res["achieved"] else
               {"no_liftoff": "FAILED: no liftoff (thrust below weight)",
                "impact": "FAILED: vehicle fell back to the surface",
                "depleted": "FAILED: propellant exhausted before reaching the target orbit",
                "cutoff": "FAILED: orbital energy reached but orbit not within tolerance",
                "timeout": "FAILED: simulation time limit"}[res["status"]])
    return {
        "series": series,
        "events": res["events"],
        "orbit": {"achieved": bool(res["achieved"]),
                  "perigee_km": round(res["perigee_m"] / 1e3, 3),
                  "apogee_km": None if res["apogee_m"] is None else round(res["apogee_m"] / 1e3, 3),
                  "velocity_ms": round(res["v_ms"], 2),
                  "circular_velocity_ms": round(math.sqrt(MU / res["r_m"]), 2),
                  "target_alt_km": target, "outcome": outcome},
        "dv": {"ideal_per_stage_ms": [round(x, 2) for x in per_stage],
               "ideal_total_ms": round(sum(per_stage), 2),
               "gravity_loss_ms": round(res["gravity"], 2),
               "drag_loss_ms": round(res["drag"], 2),
               "steering_loss_ms": round(res["steering"], 2),
               "ideal_used_ms": round(res["ideal_used"], 2),
               "rotation_assist_ms": round(res["v0_ms"], 2),
               "closure_error_ms": round(closure, 3),
               "remaining_ms": round(remaining_dv, 2)},
        "payload_kg": v["payload_kg"],
        "remaining_prop_kg": round(remaining_prop, 1),
        "guidance": {"kick_deg": round(kick, 4), "max_q_kpa": round(res["max_q"] / 1e3, 2),
                     "max_accel_g": round(res["max_acc"] / G0, 3), "burn_end_s": round(res["t_s"], 1)},
        "assumptions": [
            "Planar 2D ascent, spherical Earth, point-mass gravity (no J2), no winds.",
            f"Rotation {'on' if v['earth_rotation'] else 'off'}: eastward speed at lat {v['launch_lat_deg']} deg; co-rotating atmosphere.",
            "US Standard Atmosphere 1976 to 86 km, exponential tail above; constant Cd and reference area.",
            "Constant effective thrust and Isp per stage (no sea-level/vacuum variation); throttled only to the g-limit.",
            "Gravity turn then closed-loop upper-stage pitch guidance; pitch-over angle chosen by 1-D search.",
            "Delta-v losses are booked against inertial velocity; ideal per-stage values count the fairing in stage 1 only.",
            "Illustrative vehicle values; not any real launcher and not flight software.",
        ],
    }
