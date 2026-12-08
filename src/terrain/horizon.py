"""Terrain horizon by ray marching over a spherical Moon.

Azimuths are *grid* azimuths (clockwise from stereographic +y); local azimuth A at a cell of
longitude lon is grid azimuth A + lon. Stereographic distance is used as ground distance
(scale error < 1 % within 300 km of the pole).
"""
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from common.constants import R_MOON

R_M = R_MOON * 1000.0


def ray_distances(first=50.0, step_min=50.0, growth=0.03, reach=300e3):
    d, out = first, []
    while d <= reach:
        out.append(d)
        d += max(step_min, growth * d)
    return np.array(out)


def compute_horizon(x, y, obs_h, height, n_az=72, distances=None, threads=4, verbose=False):
    """(n_az, len(x)) horizon elevation in degrees. height(x, y) -> metres; obs_h in metres."""
    distances = ray_distances() if distances is None else distances
    r_obs = R_M + obs_h

    def one(k):
        g = 2 * np.pi * k / n_az
        sx, sy = np.sin(g), np.cos(g)
        best = np.full(x.shape, -np.inf)
        for d in distances:
            r_t = R_M + height(x + d * sx, y + d * sy)
            th = d / R_M
            np.maximum(best, (r_t * np.cos(th) - r_obs) / (r_t * np.sin(th)), out=best)
        if verbose and k % 12 == 0:
            print("horizon azimuth", k, flush=True)
        return np.degrees(np.arctan(best)).astype(np.float32)

    with ThreadPoolExecutor(threads) as ex:
        return np.stack(list(ex.map(one, range(n_az))))
