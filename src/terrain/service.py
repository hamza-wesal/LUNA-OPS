"""Terrain service functions (JSON-serialisable; see docs/interfaces.md)."""
import json
from functools import lru_cache

import numpy as np

from common.lunar_frame import stereo_south_to_latlon

from .analysis import hazard_mask
from .dem import SITE_URL, load_terrain
from .sun import SunModel, illumination, mission_config

DEFAULT_MAX_SLOPE = 15.0


def terrain_meta() -> dict:
    t = load_terrain()
    xmax, ymin = t.x_left + t.nx * t.cell_m, t.y_top - t.ny * t.cell_m
    lat, lon = stereo_south_to_latlon((t.x_left + xmax) / 2, (ymin + t.y_top) / 2)
    synth = t.is_synthetic
    return {
        "source": "SYNTHETIC fixture (no real data found)" if synth else
        "NASA GSFC PGDA, LRO LOLA 5 m/pix Site01 (connecting ridge) LDEM, Barker et al. 2021",
        "product": "synthetic" if synth else "Site01_final_adj_5mpp_surf.tif (+ LDEM_75S_240M for horizons)",
        "url": None if synth else SITE_URL, "is_synthetic": bool(synth),
        "resolution_m": float(t.cell_m), "nominal_resolution_m": float(t.cell_m if synth else 5.0),
        "interpolated_fraction": None if synth else 0.9,
        "shape": [int(t.ny), int(t.nx)],
        "projection": "South polar stereographic, sphere R=1737.4 km, true scale at pole, MOON_ME (DE421)",
        "extent_m": {"xmin": float(t.x_left), "xmax": float(xmax), "ymin": float(ymin), "ymax": float(t.y_top)},
        "center": {"lat": float(lat), "lon": float(lon)},
        "elev_min_m": float(t.z.min()), "elev_max_m": float(t.z.max())}


@lru_cache(maxsize=4)
def _grid(max_size, constellation_json):
    from rover.comm import RelayModel
    t = load_terrain()
    w, h = min(max_size, t.nx), min(max_size, t.ny)
    # Layers are area-averaged to the served size: dropping rows/columns caused striping.
    rows = ((np.arange(h) + 0.5) * t.ny / h).astype(int)
    cols = ((np.arange(w) + 0.5) * t.nx / w).astype(int)
    idx = (rows[:, None] * t.nx + cols[None, :]).ravel()
    cfg = mission_config()
    relays = RelayModel.from_config(json.loads(constellation_json))
    dur = cfg["surface_duration_h"] * 3600.0
    sun = SunModel(t_min=0.0, t_max=dur + 3600)
    lit = np.mean([illumination(t, sun, idx, s) for s in np.arange(1800, dur, 3600.0)], axis=0)
    # relay visibility varies slowly in space: evaluate every 2nd cell and replicate
    sub = idx.reshape(h, w)[::2, ::2]
    times = np.arange(450, dur, 900.0)
    sats = relays.c.positions_mcmf(times)
    comm = np.mean([relays.evaluate(t, sub.ravel(), s, sats[k:k + 1])[0].any(1) for k, s in enumerate(times)], axis=0)
    comm = np.repeat(np.repeat(comm.reshape(sub.shape), 2, 0), 2, 1)[:h, :w].ravel()
    def shrink(a):
        if (h, w) == (t.ny, t.nx):
            return a.ravel()
        r0, c0 = (np.arange(h) * t.ny) // h, (np.arange(w) * t.nx) // w
        total = np.add.reduceat(np.add.reduceat(a.astype(float), r0, 0), c0, 1)
        count = np.add.reduceat(np.add.reduceat(np.ones(a.shape), r0, 0), c0, 1)
        return (total / count).ravel()

    slope = shrink(t.slope)
    r = lambda a, n=2: np.round(a.astype(float), n).tolist()
    return {"width": int(w), "height": int(h), "cell_m": float(t.nx * t.cell_m / w),
            "elevation_m": r(shrink(t.z), 1), "slope_deg": r(slope), "roughness_m": r(shrink(t.rough)),
            "hazard": hazard_mask(slope, DEFAULT_MAX_SLOPE).astype(int).tolist(),
            "illumination": r(lit, 3), "comm": r(comm, 3)}


def terrain_grid(max_size=256, constellation: dict | None = None) -> dict:
    """illumination / comm are time fractions over the surface window from the surface epoch."""
    if max_size < 2:
        raise ValueError("max_size must be >= 2")
    c = constellation or mission_config()["constellation"]
    # shallow copy: callers only serialise it, and a deep copy costs over a second
    return dict(_grid(int(max_size), json.dumps(c, sort_keys=True)))
