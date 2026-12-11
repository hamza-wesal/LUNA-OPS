"""Sun direction in the Moon-fixed MOON_ME_DE421 frame (the frame of the LOLA products)
from JPL DE421 + the lunar principal-axis orientation kernel, via Skyfield.
Local elevation/azimuth then follow from each cell's ENU basis; terrain gives the shadows.
"""
import datetime as dt
import json
from functools import lru_cache

import numpy as np

from common.paths import CONFIGS, DATA_RAW

EPH = DATA_RAW / "rover" / "ephem"
SUN_RADIUS_DEG = 0.2666


def mission_config():
    return json.loads((CONFIGS / "mission.json").read_text())


def parse_utc(s):
    """ISO 8601 -> aware UTC. A timestamp without an offset is taken as UTC, not local time."""
    if not isinstance(s, str):
        raise ValueError("timestamp must be an ISO 8601 string")
    t = dt.datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
    return t.replace(tzinfo=dt.timezone.utc) if t.tzinfo is None else t.astimezone(dt.timezone.utc)


def surface_epoch():
    return parse_utc(mission_config()["surface_epoch_utc"])


@lru_cache(maxsize=1)
def _skyfield():
    from skyfield.api import PlanetaryConstants, load
    pc = PlanetaryConstants()
    with open(EPH / "moon_080317.tf", "rb") as f:
        pc.read_text(f)
    pc.read_binary(open(EPH / "moon_pa_de421_1900-2050.bpc", "rb"))
    return load.timescale(), load(str(EPH / "de421.bsp")), pc.build_frame_named("MOON_ME_DE421")


def sun_unit_exact(t_s):
    """(n, 3) unit vectors Moon->Sun in MOON_ME at mission times t_s (s after surface epoch)."""
    ts, eph, frame = _skyfield()
    t = np.atleast_1d(np.asarray(t_s, dtype=float))
    e = surface_epoch()
    times = ts.utc(e.year, e.month, e.day, e.hour, e.minute, e.second + t)
    v = (eph["sun"] - eph["moon"]).at(times).frame_xyz(frame).km.T
    return v / np.linalg.norm(v, axis=1, keepdims=True)


class SunModel:
    """Hourly table + linear interpolation (the Sun moves ~0.5 deg of azimuth per hour)."""

    def __init__(self, t_min=-48 * 3600.0, t_max=30 * 86400.0, step=3600.0):
        self.t = np.arange(t_min, t_max + step, step)
        self.u = sun_unit_exact(self.t)

    def __call__(self, t_s):
        t = np.asarray(t_s, dtype=float)
        v = np.stack([np.interp(t, self.t, self.u[:, k]) for k in range(3)], axis=-1)
        return v / np.linalg.norm(v, axis=-1, keepdims=True)


class FixedSun:
    """Test helper: constant Sun direction (SYNTHETIC)."""

    def __init__(self, unit):
        self.u = np.asarray(unit, dtype=float) / np.linalg.norm(unit)

    def __call__(self, t_s):
        return np.broadcast_to(self.u, np.shape(t_s) + (3,))


def elevation_gridaz(terrain, idx, direction):
    """Elevation and grid azimuth (deg) of direction vectors (broadcast with cells idx)."""
    d = np.asarray(direction, dtype=float)
    d = d / np.sqrt(np.einsum("...i,...i->...", d, d))[..., None]
    el = np.degrees(np.arcsin(np.clip(np.einsum("...i,...i->...", d, terrain.up[idx]), -1, 1)))
    az = np.degrees(np.arctan2(np.einsum("...i,...i->...", d, terrain.gx[idx]),
                               np.einsum("...i,...i->...", d, terrain.gy[idx])))
    return el, az


def illumination(terrain, sun, idx, t_s):
    """Visible fraction of the solar disk (0..1, linear approximation) for cells idx at t_s."""
    el, az = elevation_gridaz(terrain, idx, sun(t_s))
    hor = terrain.horizon_at(az, idx)
    return np.clip((el - hor) / (2 * SUN_RADIUS_DEG) + 0.5, 0.0, 1.0)
