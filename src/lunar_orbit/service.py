"""JSON-serialisable lunar relay services (docs/interfaces.md, Agent 2).

Handover rule: the terminal keeps its active satellite while it stays above the
elevation mask, and only switches early if another visible satellite is higher by
more than the hysteresis margin (config "handover_hysteresis_deg", default 5 deg).
When the active satellite sets, the highest visible one is taken. A handover is a
direct id -> id switch between consecutive samples; re-acquisition after an outage
is not counted (it appears in "gaps").
"""
import copy
import json

import numpy as np

from common.lunar_frame import latlon_to_mcmf, mcmf_to_latlon
from common.paths import CONFIGS

from .constellation import Constellation, _number, look_angles

# Illustrative south-polar site near the Shackleton rim region (assumption).
DEFAULT_SITE = {"lat": -89.45, "lon": -137.3}
DEFAULT_HYSTERESIS_DEG = 5.0
MAX_SAMPLES = 5000
GRID_LAT = np.arange(-90.0, -59.9, 2.0)
GRID_LON = np.arange(-180.0, 180.0, 10.0)


def default_constellation() -> dict:
    with open(CONFIGS / "mission.json") as fh:
        return copy.deepcopy(json.load(fh)["constellation"])


def _times(duration_h, step_s):
    duration_s, step_s = float(duration_h) * 3600.0, float(step_s)
    if not (np.isfinite(duration_s) and np.isfinite(step_s) and duration_s > 0 and step_s > 0):
        raise ValueError("duration_h and step_s must be positive")
    n = int(np.ceil(duration_s / step_s - 1e-9))
    if n > MAX_SAMPLES:
        raise ValueError(f"too many samples ({n} > {MAX_SAMPLES}); increase step_s")
    return np.arange(n) * step_s


def _r(a, nd=3):
    return np.round(np.asarray(a, dtype=float), nd).tolist()


def propagate(config=None, duration_h=24, step_s=300) -> dict:
    con = Constellation(config or default_constellation())
    t = _times(duration_h, step_s)
    xyz = con.positions_mcmf(t)
    lat, lon, alt = mcmf_to_latlon(xyz)
    return {"t_s": _r(t, 1),
            "impacts": con.impacts(float(t[-1])),
            "satellites": [{"id": sid, "period_h": round(con.periods_s[k] / 3600.0, 4),
                            "r_mcmf_km": _r(xyz[:, k]), "lat": _r(lat[:, k]),
                            "lon": _r(lon[:, k]), "alt_km": _r(alt[:, k])}
                           for k, sid in enumerate(con.ids)]}


def select_active(el, mask_deg, hysteresis_deg):
    """el (n_t, n_sat) -> active index per sample (-1 = none visible)."""
    active = np.full(len(el), -1, dtype=int)
    cur = -1
    for i, row in enumerate(el):
        best = int(np.argmax(row))
        if row[best] < mask_deg:
            cur = -1
        elif cur < 0 or row[cur] < mask_deg or row[best] > row[cur] + hysteresis_deg:
            cur = best
        active[i] = cur
    return active


def find_gaps(t, visible_any, step_s):
    """Outage intervals [start_s, end_s); end is the first sample with a link again."""
    out = np.concatenate([[False], ~np.asarray(visible_any, bool), [False]])
    edges = np.flatnonzero(out[1:] != out[:-1])
    ends = np.append(t, t[-1] + step_s)
    return [{"start_s": float(t[i]), "end_s": float(ends[j])}
            for i, j in zip(edges[::2], edges[1::2])]


def grid_coverage(con, xyz, mask_deg, lat=GRID_LAT, lon=GRID_LON):
    """(fraction of time with >= 1 satellite, mean visible count), each (n_lat, n_lon)."""
    glat, glon = np.meshgrid(lat, lon, indexing="ij")
    sites = latlon_to_mcmf(glat.ravel(), glon.ravel())          # (n_p, 3)
    up = sites / np.linalg.norm(sites, axis=1, keepdims=True)
    radius = np.linalg.norm(sites[0])
    sin_mask = np.sin(np.radians(mask_deg))
    count = np.zeros((xyz.shape[0], len(sites)), dtype=np.int16)
    for k in range(xyz.shape[1]):
        s = xyz[:, k]                                           # (n_t, 3)
        dot = s @ up.T                                          # (n_t, n_p)
        rng = np.sqrt(np.sum(s * s, axis=1)[:, None] - 2 * radius * dot + radius ** 2)
        count += (dot - radius) >= sin_mask * rng
    shape = (len(lat), len(lon))
    return (count > 0).mean(axis=0).reshape(shape), count.mean(axis=0).reshape(shape)


def coverage(config=None, site=None, duration_h=72, step_s=300) -> dict:
    cfg = config or default_constellation()
    con = Constellation(cfg)
    site = site or DEFAULT_SITE
    site = {"lat": float(site["lat"]), "lon": float(site["lon"])}
    mask = con.mask_deg
    hyst = _number(cfg.get("handover_hysteresis_deg", DEFAULT_HYSTERESIS_DEG), "handover_hysteresis_deg", 0.0, 90.0)
    t = _times(duration_h, step_s)
    xyz = con.positions_mcmf(t)

    el = look_angles(site["lat"], site["lon"], xyz)[0]          # (n_t, n_sat)
    n_vis = (el >= mask).sum(axis=1)
    active = select_active(el, mask, hyst)
    ids = con.ids
    gaps = find_gaps(t, n_vis > 0, float(step_s))
    handovers = [{"t_s": float(t[i]), "from": ids[active[i - 1]], "to": ids[active[i]]}
                 for i in range(1, len(t))
                 if active[i] >= 0 and active[i - 1] >= 0 and active[i] != active[i - 1]]
    frac, mean_vis = grid_coverage(con, xyz, mask)
    return {"site": site, "mask_deg": mask,
            "grid": {"lat": _r(GRID_LAT), "lon": _r(GRID_LON),
                     "fraction": _r(frac, 4), "mean_visible": _r(mean_vis, 4)},
            "timeline": {"t_s": _r(t, 1), "visible_count": n_vis.astype(int).tolist(),
                         "active_sat": [ids[a] if a >= 0 else None for a in active],
                         "el_deg": {sid: _r(el[:, k], 2) for k, sid in enumerate(ids)}},
            "availability_pct": round(float((n_vis > 0).mean() * 100.0), 3),
            "gaps": gaps,
            "impacts": con.impacts(float(t[-1])),
            "longest_gap_s": float(max((g["end_s"] - g["start_s"] for g in gaps), default=0.0)),
            "handovers": handovers}
