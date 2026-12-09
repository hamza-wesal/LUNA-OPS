"""Planar translunar transfer: spacecraft under Earth + circularly orbiting Moon gravity.

Earth-centred non-rotating frame, so the indirect term (Earth's acceleration toward
the Moon) is included:
    a = -muE r/|r|^3 - muM (r - rm)/|r - rm|^3 - muM rm/|rm|^3
Departure is an impulsive tangential burn from a circular parking orbit at (r0, 0).
The nominal burn gives a two-body apogee of NOMINAL_APOGEE_KM; the Moon's initial
phase is then solved so the pass reaches the requested perilune altitude (passing
ahead of the Moon, i.e. retrograde about it). dv_offset_ms perturbs the burn while
keeping that phase, which exposes the real sensitivity of the transfer.
"""
import math
from functools import lru_cache

from scipy.optimize import brentq

from common.constants import EARTH_MOON_DIST as D
from common.constants import MU_EARTH, MU_MOON, R_EARTH, R_MOON

NOMINAL_APOGEE_KM = 480000.0
SOI_MOON_KM = D * (MU_MOON / MU_EARTH) ** 0.4   # Laplace sphere of influence
W_MOON = math.sqrt((MU_EARTH + MU_MOON) / D ** 3)
MAX_T_S = 7 * 86400.0  # first outbound encounter only
ETA = 0.012  # step size as a fraction of the local dynamical time


def _accel(x, y, t, th0):
    th = th0 + W_MOON * t
    mx, my = D * math.cos(th), D * math.sin(th)
    r3 = math.hypot(x, y) ** 3
    dx, dy = x - mx, y - my
    d3 = math.hypot(dx, dy) ** 3
    k = MU_MOON / D ** 3
    return (-MU_EARTH * x / r3 - MU_MOON * dx / d3 - k * mx,
            -MU_EARTH * y / r3 - MU_MOON * dy / d3 - k * my)


def _moon_rel(s, t, th0):
    th = th0 + W_MOON * t
    c, sn = math.cos(th), math.sin(th)
    return (s[0] - D * c, s[1] - D * sn, s[2] + D * W_MOON * sn, s[3] - D * W_MOON * c)


def integrate(r0, v0, th0, after_s=0.0, record=False):
    """RK4 with step proportional to the local dynamical time. Returns closest approach."""
    s = (r0, 0.0, 0.0, v0)
    t = 0.0
    best = None  # (distance, t, rel state)
    path = []
    stop_at = MAX_T_S
    while t < stop_at:
        rx, ry, _, _ = rel = _moon_rel(s, t, th0)
        d = math.hypot(rx, ry)
        r = math.hypot(s[0], s[1])
        if best is None or d < best[0]:
            best = (d, t, rel)
        elif best[0] < SOI_MOON_KM and d > best[0] * 1.02 and stop_at == MAX_T_S:
            stop_at = best[1] + after_s
        if record:
            path.append((t, s[0], s[1]))
        if r < R_EARTH or d < 100.0:
            break
        h = ETA * min(math.sqrt(r ** 3 / MU_EARTH), math.sqrt(d ** 3 / MU_MOON))
        h = min(max(h, 1.0), 1800.0)
        if t >= stop_at:
            break
        x, y, vx, vy = s
        a1 = _accel(x, y, t, th0)
        a2 = _accel(x + 0.5 * h * vx, y + 0.5 * h * vy, t + 0.5 * h, th0)
        a3 = _accel(x + 0.5 * h * vx + 0.25 * h * h * a1[0], y + 0.5 * h * vy + 0.25 * h * h * a1[1],
                    t + 0.5 * h, th0)
        a4 = _accel(x + h * vx + 0.5 * h * h * a2[0], y + h * vy + 0.5 * h * h * a2[1], t + h, th0)
        s = (x + h * vx + h * h / 6 * (a1[0] + a2[0] + a3[0]),
             y + h * vy + h * h / 6 * (a1[1] + a2[1] + a3[1]),
             vx + h / 6 * (a1[0] + 2 * a2[0] + 2 * a3[0] + a4[0]),
             vy + h / 6 * (a1[1] + 2 * a2[1] + 2 * a3[1] + a4[1]))
        t += h

    # periselene from the osculating Moon-centred conic at the closest sample
    d, tc, (rx, ry, vx, vy) = best
    h_ang = rx * vy - ry * vx
    en = 0.5 * (vx * vx + vy * vy) - MU_MOON / d
    ecc = math.sqrt(max(1 + 2 * en * h_ang ** 2 / MU_MOON ** 2, 0.0))
    rp = h_ang ** 2 / MU_MOON / (1 + ecc) if d < SOI_MOON_KM else d
    return {"rp": rp, "signed_rp": math.copysign(rp, h_ang), "t": tc, "energy_moon": en,
            "reaches": d < SOI_MOON_KM, "path": path}


def injection_speed(r0, apogee_km=NOMINAL_APOGEE_KM):
    return math.sqrt(2 * MU_EARTH * apogee_km / (r0 * (r0 + apogee_km)))


@lru_cache(maxsize=64)
def nominal_phase(parking_alt_km: float, perilune_alt_km: float) -> float:
    """Moon angle at TLI (rad) giving a retrograde pass at the target perilune."""
    r0 = R_EARTH + parking_alt_km
    v0 = injection_speed(r0)
    target = -(R_MOON + perilune_alt_km)

    def f(th):
        return integrate(r0, v0, th)["signed_rp"] - target

    # first-guess lead angle: two-body arrival at the lunar distance
    e = (NOMINAL_APOGEE_KM - r0) / (NOMINAL_APOGEE_KM + r0)
    a = 0.5 * (NOMINAL_APOGEE_KM + r0)
    nu = math.acos((r0 * (1 + e) / D - 1) / e)
    ea = 2 * math.atan(math.sqrt((1 - e) / (1 + e)) * math.tan(nu / 2))
    t_x = (ea - e * math.sin(ea)) * math.sqrt(a ** 3 / MU_EARTH)
    guess = math.degrees(nu - W_MOON * t_x)
    prev = None
    for k in range(121):
        th = math.radians(guess - 30 + 0.5 * k)
        res = integrate(r0, v0, th)
        val = res["signed_rp"] - target if res["reaches"] else None
        if prev is not None and val is not None and prev[1] * val < 0:
            root = brentq(f, prev[0], th, xtol=1e-10, maxiter=80)
            if abs(f(root)) < 50.0:
                return root
        prev = None if val is None else (th, val)
    raise ValueError("no translunar phase angle found for these parameters")


def hohmann_reference(parking_alt_km=200.0):
    """Analytic Earth-only Hohmann to the lunar distance: (dv m/s, tof h)."""
    r0 = R_EARTH + parking_alt_km
    dv = (injection_speed(r0, D) - math.sqrt(MU_EARTH / r0)) * 1000.0
    return dv, math.pi * math.sqrt(((r0 + D) / 2) ** 3 / MU_EARTH) / 3600.0


def translunar(parking_alt_km=200, dv_offset_ms=0.0, perilune_alt_km=100,
               vehicle_remaining_dv_ms=None) -> dict:
    alt, dv_off, hp = float(parking_alt_km), float(dv_offset_ms), float(perilune_alt_km)
    if not (130 <= alt <= 5000 and -1000 <= dv_off <= 1000 and 10 <= hp <= 20000):
        raise ValueError("parking_alt_km 130..5000, dv_offset_ms +-1000, perilune_alt_km 10..20000")
    r0 = R_EARTH + alt
    v_circ = math.sqrt(MU_EARTH / r0)
    v0 = injection_speed(r0) + dv_off / 1000.0
    th0 = nominal_phase(round(alt, 3), round(hp, 3))
    res = integrate(r0, v0, th0, after_s=10 * 3600.0, record=True)

    reaches = bool(res["reaches"])
    peri_alt = res["rp"] - R_MOON if reaches else None
    impact = reaches and peri_alt < 0
    v_inf = loi = None
    if reaches:
        v_inf = math.sqrt(2 * res["energy_moon"]) if res["energy_moon"] > 0 else None  # None: captured, not a flyby
        if not impact:
            v_p = math.sqrt(2 * (res["energy_moon"] + MU_MOON / res["rp"]))
            loi = (v_p - math.sqrt(MU_MOON / res["rp"])) * 1000.0
    dv_tli = (v0 - v_circ) * 1000.0
    path = res["path"]
    stride = max(1, len(path) // 500)
    pts = path[::stride] + ([path[-1]] if (len(path) - 1) % stride else [])
    hoh_dv, hoh_tof = hohmann_reference(alt)

    def rn(v, nd=2):
        return None if v is None else round(float(v), nd)

    return {
        "v_circ_ms": rn(v_circ * 1000), "v_esc_ms": rn(math.sqrt(2) * v_circ * 1000),
        "dv_tli_ms": rn(dv_tli), "tof_h": rn(res["t"] / 3600.0, 3), "reaches_moon": reaches,
        "arrival": {"v_inf_kms": rn(v_inf, 4), "perilune_alt_km": rn(peri_alt, 1),
                    "loi_dv_ms": rn(loi), "impact": bool(impact)},
        "trajectory": {"t_h": [round(p[0] / 3600.0, 3) for p in pts],
                       "x_km": [round(p[1], 1) for p in pts],
                       "y_km": [round(p[2], 1) for p in pts],
                       "moon_x_km": [round(D * math.cos(th0 + W_MOON * p[0]), 1) for p in pts],
                       "moon_y_km": [round(D * math.sin(th0 + W_MOON * p[0]), 1) for p in pts]},
        "moon_phase_at_tli_deg": rn(math.degrees(th0), 4),
        "hohmann_reference": {"dv_ms": rn(hoh_dv), "tof_h": rn(hoh_tof)},
        "vehicle_dv_margin_ms": None if vehicle_remaining_dv_ms is None
        else rn(float(vehicle_remaining_dv_ms) - dv_tli),
        "method": "RK4 numerical integration, Earth + circular-orbit Moon (planar), Moon phase targeted by Brent root-find",
        "assumptions": [
            "Coplanar Earth parking orbit and lunar orbit; Moon on a circular orbit of 384,400 km.",
            "No Sun, no Earth J2, no lunar eccentricity or inclination, no mid-course corrections.",
            "Impulsive TLI and LOI burns (no finite-burn losses).",
            f"Nominal TLI targets a two-body apogee of {NOMINAL_APOGEE_KM:,.0f} km; dv offsets keep the nominal Moon phase.",
            "LOI is a single burn at perilune into a circular lunar orbit at that altitude.",
        ],
    }
