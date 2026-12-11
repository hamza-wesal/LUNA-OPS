"""Perturbed lunar relay propagation: Moon point mass + J2 + C22 + Earth third body.

Inertial frame = MOON_ME(DE421) axes frozen at the surface epoch (t = 0). Earth positions
and the Moon's orientation come from DE421, so libration is included. Adaptive DOP853
for all satellites at once, with dense output.

Not modelled: Sun, solar radiation pressure, gravity terms above degree 2.
Not validated against an external propagator (e.g. GMAT).
"""
from functools import lru_cache

import numpy as np
from scipy.integrate import solve_ivp
from scipy.interpolate import CubicSpline

from common.constants import MU_EARTH, MU_MOON, R_MOON
from terrain.sun import _skyfield, surface_epoch

J2_MOON = 2.033e-4     # unnormalised, GRAIL-class values
C22_MOON = 22.38977e-6
REF_RADIUS = 1738.0    # km
CHUNK_S = 86400.0 * 4  # propagation is extended in whole chunks so caching is effective
MAX_SPAN_S = 86400.0 * 400


def _times(t_s):
    ts = _skyfield()[0]
    e = surface_epoch()
    return ts.utc(e.year, e.month, e.day, e.hour, e.minute, e.second + np.asarray(t_s, dtype=float))


@lru_cache(maxsize=1)
def _frame_at_epoch():
    """ICRF -> inertial (= body axes at t = 0)."""
    return _skyfield()[2].rotation_at(_times(0.0))


def body_matrices(t_s):
    """(n, 3, 3) inertial -> Moon-fixed (MOON_ME) rotation at times t_s."""
    Rt = _skyfield()[2].rotation_at(_times(np.atleast_1d(t_s)))
    return np.einsum("ijn,kj->nik", Rt, _frame_at_epoch())


def earth_inertial(t_s):
    """(n, 3) km Earth position relative to the Moon in the inertial frame."""
    eph = _skyfield()[1]
    d = (eph["earth"] - eph["moon"]).at(_times(np.atleast_1d(t_s))).position.km
    return (_frame_at_epoch() @ d).T


@lru_cache(maxsize=1)
def earth_orbit_basis():
    """Columns: node on the lunar equator, in-plane normal to it, orbit normal.

    Orbit plane of the Earth about the Moon, averaged over the month after the epoch.
    Maps elements referred to that plane into the inertial frame.
    """
    t = np.arange(0.0, 27.32 * 86400.0, 21600.0)
    h = np.cross(earth_inertial(t - 600.0), earth_inertial(t + 600.0))
    h = (h / np.linalg.norm(h, axis=1, keepdims=True)).mean(axis=0)
    h /= np.linalg.norm(h)
    node = np.cross([0.0, 0.0, 1.0], h)
    node /= np.linalg.norm(node)
    return np.column_stack([node, np.cross(h, node), h])


def _accel(r, earth, M, earth_on, harmonics_on):
    """r (n_sat, 3) inertial km -> acceleration km/s^2."""
    rn = np.linalg.norm(r, axis=1, keepdims=True)
    a = -MU_MOON * r / rn ** 3
    if earth_on:
        d = earth - r
        a += MU_EARTH * (d / np.linalg.norm(d, axis=1, keepdims=True) ** 3
                         - earth / np.linalg.norm(earth) ** 3)
    if harmonics_on:
        x = r @ M.T                                   # Moon-fixed
        X, Y, Z = x[:, 0:1], x[:, 1:2], x[:, 2:3]
        R2 = REF_RADIUS ** 2
        q = 5.0 * Z * Z / rn ** 2
        g = -1.5 * J2_MOON * MU_MOON * R2 / rn ** 5 * np.hstack([X * (1 - q), Y * (1 - q), Z * (3 - q)])
        c = 3.0 * MU_MOON * R2 * C22_MOON
        g += c * (np.hstack([2 * X, -2 * Y, 0 * Z]) / rn ** 5 - 5 * (X * X - Y * Y) * x / rn ** 7)
        a += g @ M
    return a


@lru_cache(maxsize=16)
def _environment(t_lo, t_hi):
    """Splines of the Earth position and body rotation (hourly DE421 samples)."""
    t = np.arange(t_lo - 7200.0, t_hi + 7201.0, 3600.0)
    return CubicSpline(t, earth_inertial(t)), CubicSpline(t, body_matrices(t).reshape(len(t), 9))


def _integrate(r0, v0, t_end, earth_on, harmonics_on):
    """Adaptive DOP853 from t = 0 to t_end (either sign) with dense output."""
    n = len(r0)
    earth, rot = _environment(min(0.0, t_end), max(0.0, t_end))

    def f(t, y):
        r = y[:3 * n].reshape(n, 3)
        a = _accel(r, earth(t), rot(t).reshape(3, 3), earth_on, harmonics_on)
        return np.concatenate([y[3 * n:], a.ravel()])

    sol = solve_ivp(f, (0.0, t_end), np.concatenate([r0.ravel(), v0.ravel()]), method="DOP853",
                    rtol=1e-10, atol=1e-8, dense_output=True)
    if not sol.success:
        raise ValueError(f"relay propagation failed: {sol.message}")
    return sol.sol


@lru_cache(maxsize=24)
def _solution(state_bytes, n_sat, t_lo, t_hi, earth_on, harmonics_on):
    y = np.frombuffer(state_bytes).reshape(2, n_sat, 3)
    fwd = _integrate(y[0], y[1], t_hi, earth_on, harmonics_on)
    back = _integrate(y[0], y[1], t_lo, earth_on, harmonics_on) if t_lo < 0 else None
    return fwd, back


def propagate_states(r0, v0, t_s, earth=True, harmonics=True):
    """Positions (n_t, n_sat, 3) km, inertial, from epoch states r0, v0 (n_sat, 3)."""
    t = np.atleast_1d(np.asarray(t_s, dtype=float))
    if not np.all(np.isfinite(t)) or np.max(np.abs(t), initial=0.0) > MAX_SPAN_S:
        raise ValueError("perturbed propagation is limited to 400 days from the epoch")
    n = len(r0)
    hi = CHUNK_S * max(1, int(np.ceil(t.max(initial=0.0) / CHUNK_S)))
    lo = CHUNK_S * min(0, int(np.floor(t.min(initial=0.0) / CHUNK_S)))
    y = np.stack([r0, v0]).astype(float)
    fwd, back = _solution(y.tobytes(), n, float(lo), float(hi), bool(earth), bool(harmonics))
    out = np.empty((t.size, n, 3))
    for mask, sol in ((t >= 0, fwd), (t < 0, back)):
        if mask.any():
            out[mask] = sol(t[mask])[:3 * n].T.reshape(-1, n, 3)
    return out
