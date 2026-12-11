"""Ground tracks and station passes for a single Satrec."""
from datetime import timedelta

import numpy as np

from orbit import frames


def states(sat, t0, offsets_s):
    """ECEF states at t0+offsets. Samples with SGP4 errors become NaN."""
    offsets_s = np.atleast_1d(np.asarray(offsets_s, dtype=float))
    jd, fr = frames.jd_pair(t0, offsets_s)
    err, r, v = sat.sgp4_array(jd, fr)
    r[err != 0] = np.nan
    v[err != 0] = np.nan
    r_e, v_e = frames.teme_to_ecef(r, v, jd, fr)
    return r_e, v_e


def _elevation(sat, t0, station, offsets):
    r, _ = states(sat, t0, offsets)
    return frames.look_angles(station["lat"], station["lon"], station["alt_m"] / 1000.0, r)[0]


def _crossing(sat, t0, station, mask, lo, hi):
    """Bisection for el == mask between a below and an above sample (either order)."""
    lo_above = _elevation(sat, t0, station, lo)[0] >= mask
    for _ in range(25):
        mid = 0.5 * (lo + hi)
        if (_elevation(sat, t0, station, mid)[0] >= mask) == lo_above:
            lo = mid
        else:
            hi = mid
        if hi - lo < 0.05:
            break
    return 0.5 * (lo + hi)


def find_passes(sat, t0, station, hours=24.0, mask_deg=10.0, step_s=20.0):
    """Passes above mask. Grazing passes shorter than step_s can be missed."""
    t = np.arange(0.0, hours * 3600.0 + step_s, step_s)
    t[-1] = min(t[-1], hours * 3600.0)
    el = _elevation(sat, t0, station, t)
    above = np.nan_to_num(el, nan=-90.0) >= mask_deg
    edges = np.flatnonzero(np.diff(above.astype(np.int8)))
    starts = list(edges[~above[edges]] + 1)
    ends = list(edges[above[edges]])
    if above[0]:
        starts.insert(0, 0)
    if above[-1]:
        ends.append(len(t) - 1)
    out = []
    for i, j in zip(starts, ends):
        rise = t[0] if i == 0 else _crossing(sat, t0, station, mask_deg, t[i - 1], t[i])
        setting = t[-1] if j == len(t) - 1 else _crossing(sat, t0, station, mask_deg, t[j], t[j + 1])
        k = i + int(np.nanargmax(el[i:j + 1]))
        fine = np.linspace(max(rise, t[k] - step_s), min(setting, t[k] + step_s), 401)
        fine_el = _elevation(sat, t0, station, fine)
        m = int(np.nanargmax(fine_el))
        r, _ = states(sat, t0, [rise, setting])
        az = frames.look_angles(station["lat"], station["lon"], station["alt_m"] / 1000.0, r)[1]
        out.append({
            # True when the satellite was already above the mask at the window start, so "rise" is not a rise.
            "in_progress": bool(i == 0),
            "rise": frames.iso(t0 + timedelta(seconds=float(rise))),
            "culminate": frames.iso(t0 + timedelta(seconds=float(fine[m]))),
            "set": frames.iso(t0 + timedelta(seconds=float(setting))),
            "duration_s": round(float(setting - rise), 1),
            "max_el_deg": round(float(fine_el[m]), 2),
            "az_rise_deg": round(float(az[0]), 1),
            "az_set_deg": round(float(az[1]), 1),
        })
    return out
