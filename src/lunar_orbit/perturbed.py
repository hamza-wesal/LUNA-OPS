"""Perturbed lunar relay propagation: Moon point mass + J2 + C22 + Earth third body.

Inertial frame = MOON_ME(DE421) axes frozen at the surface epoch (t = 0). Earth positions
and the Moon's orientation come from DE421, so libration is included. Adaptive DOP853
for all satellites at once, with dense output, in fixed 4-day chunks that are cached and
chained (a result does not depend on how long a span was asked for).

A satellite that reaches the reference sphere has IMPACTED: from then on it is held at the
impact point on the surface (so it is never visible above an elevation mask) and reported
by impacts().

Not modelled: Sun, solar radiation pressure, gravity terms above degree 2.
Not validated against an external propagator (e.g. GMAT).
"""
import threading
from collections import OrderedDict
from functools import lru_cache
from math import sqrt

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
MAX_EVALS_PER_CHUNK = 600_000   # guards against pathological orbits hanging a request
MAX_CACHED_ORBIT_SETS = 4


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


def _accel(r, ex, ey, ez, M, earth_on, harmonics_on):
    """r: flat list [x, y, z, ...] inertial km; M: 9 row-major elements of inertial -> body.

    Returns the flat acceleration list in km/s^2. Plain floats on purpose: for a handful of
    satellites this is several times faster than NumPy.
    """
    out = []
    if earth_on:
        re2 = ex * ex + ey * ey + ez * ez
        ie = MU_EARTH / (re2 * sqrt(re2))
    m00, m01, m02, m10, m11, m12, m20, m21, m22 = M
    j2 = -1.5 * J2_MOON * MU_MOON * REF_RADIUS ** 2
    c22 = 3.0 * MU_MOON * REF_RADIUS ** 2 * C22_MOON
    core2 = (0.5 * R_MOON) ** 2
    for k in range(0, len(r), 3):
        x, y, z = r[k], r[k + 1], r[k + 2]
        r2 = x * x + y * y + z * z
        if r2 < core2:      # already impacted; avoid the singularity at the centre
            out += (0.0, 0.0, 0.0)
            continue
        rn = sqrt(r2)
        g = -MU_MOON / (r2 * rn)
        ax, ay, az = g * x, g * y, g * z
        if earth_on:
            dx, dy, dz = ex - x, ey - y, ez - z
            d2 = dx * dx + dy * dy + dz * dz
            d3 = MU_EARTH / (d2 * sqrt(d2))
            ax += d3 * dx - ie * ex
            ay += d3 * dy - ie * ey
            az += d3 * dz - ie * ez
        if harmonics_on:
            X = m00 * x + m01 * y + m02 * z                # Moon-fixed
            Y = m10 * x + m11 * y + m12 * z
            Z = m20 * x + m21 * y + m22 * z
            i5 = 1.0 / (r2 * r2 * rn)
            q = 5.0 * Z * Z / r2
            a = j2 * i5
            gx, gy, gz = a * X * (1 - q), a * Y * (1 - q), a * Z * (3 - q)
            b = 5.0 * (X * X - Y * Y) / r2
            c = c22 * i5
            gx += c * (2 * X - b * X)
            gy += c * (-2 * Y - b * Y)
            gz += c * (-b * Z)
            ax += m00 * gx + m10 * gy + m20 * gz
            ay += m01 * gx + m11 * gy + m21 * gz
            az += m02 * gx + m12 * gy + m22 * gz
        out += (ax, ay, az)
    return out


@lru_cache(maxsize=128)
def _environment(t_lo, t_hi):
    """(t0, coefficients) of cubic splines for Earth position (3) and body rotation (9)."""
    t = np.arange(t_lo - 7200.0, t_hi + 7201.0, 3600.0)
    table = np.hstack([earth_inertial(t), body_matrices(t).reshape(len(t), 9)])
    return float(t[0]), np.moveaxis(CubicSpline(t, table).c, 1, 0)      # (n_int, 4, 12)


def _integrate(y0, t_a, t_b, earth_on, harmonics_on, hit):
    """Adaptive DOP853 from t_a to t_b (either order). Returns (dense solution, y_end, impacts)."""
    n = y0.size // 6
    start, coeffs = _environment(min(t_a, t_b), max(t_a, t_b))
    last = len(coeffs) - 1
    evals = [0]

    def f(t, y):
        evals[0] += 1
        if evals[0] > MAX_EVALS_PER_CHUNK:
            raise ValueError("relay propagation failed: orbit too extreme to integrate")
        i = min(max(int((t - start) // 3600.0), 0), last)
        u = t - start - 3600.0 * i
        c = coeffs[i]
        env = (((c[0] * u + c[1]) * u + c[2]) * u + c[3]).tolist()
        v = y.tolist()
        return np.array(v[3 * n:] + _accel(v[:3 * n], env[0], env[1], env[2], env[3:], earth_on, harmonics_on))

    watch = []
    if t_b > t_a:      # impacts are only meaningful forwards in time
        for k in range(n):
            if k not in hit:
                def surface(t, y, k=k):
                    return sqrt(y[3 * k] ** 2 + y[3 * k + 1] ** 2 + y[3 * k + 2] ** 2) - R_MOON
                surface.direction = -1
                watch.append((k, surface))
    sol = solve_ivp(f, (t_a, t_b), y0, method="DOP853", rtol=1e-10, atol=1e-8, dense_output=True,
                    events=[w[1] for w in watch] or None)
    if not sol.success:
        raise ValueError(f"relay propagation failed: {sol.message}")
    impacts = {}
    for (k, _), t_ev, y_ev in zip(watch, sol.t_events or [], sol.y_events or []):
        if len(t_ev):
            M = body_matrices(t_ev[0])[0]
            impacts[k] = (float(t_ev[0]), M @ y_ev[0][3 * k:3 * k + 3])
    return sol.sol, sol.y[:, -1], impacts


_tracks: OrderedDict = OrderedDict()
_lock = threading.Lock()


def _track(y0, earth_on, harmonics_on, n_fwd, n_back):
    """Cached chunk lists, extended as needed: (forward, backward, impacts)."""
    key = (y0.tobytes(), earth_on, harmonics_on)
    with _lock:
        tr = _tracks.pop(key, None) or ([], [], {})
        _tracks[key] = tr
        while len(_tracks) > MAX_CACHED_ORBIT_SETS:
            _tracks.popitem(last=False)
        fwd, back, hit = tr
        for chunks, need, sign in ((fwd, n_fwd, 1), (back, n_back, -1)):
            while len(chunks) < need:
                k = len(chunks)
                start = chunks[-1][1] if chunks else y0
                sol, end, new = _integrate(start, sign * k * CHUNK_S, sign * (k + 1) * CHUNK_S,
                                           earth_on, harmonics_on, hit)
                chunks.append((sol, end))
                hit.update(new)
        return list(fwd), list(back), dict(hit)


def _prepare(r0, v0, t_s, earth, harmonics):
    t = np.atleast_1d(np.asarray(t_s, dtype=float))
    if not np.all(np.isfinite(t)) or np.max(np.abs(t), initial=0.0) > MAX_SPAN_S:
        raise ValueError("perturbed propagation is limited to 400 days from the epoch")
    y0 = np.concatenate([np.ravel(r0), np.ravel(v0)]).astype(float)
    n_fwd = max(1, int(np.ceil(t.max(initial=0.0) / CHUNK_S)))
    n_back = int(np.ceil(-t.min(initial=0.0) / CHUNK_S))
    return t, _track(y0, bool(earth), bool(harmonics), n_fwd, n_back)


def impacts(r0, v0, t_max_s, earth=True, harmonics=True) -> dict:
    """{satellite index: impact time in s} for impacts between the epoch and t_max_s."""
    _, (_, _, hit) = _prepare(r0, v0, [max(float(t_max_s), 0.0)], earth, harmonics)
    return {k: v[0] for k, v in sorted(hit.items()) if v[0] <= t_max_s}


def propagate_states(r0, v0, t_s, earth=True, harmonics=True):
    """Positions (n_t, n_sat, 3) km, inertial, from epoch states r0, v0 (n_sat, 3)."""
    t, (fwd, back, hit) = _prepare(r0, v0, t_s, earth, harmonics)
    n = len(r0)
    out = np.empty((t.size, n, 3))
    for chunks, side, sign in ((fwd, t >= 0, 1), (back, t < 0, -1)):
        if not side.any():
            continue
        which = np.minimum((np.abs(t) // CHUNK_S).astype(int), len(chunks) - 1)
        for k in np.unique(which[side]):
            mask = side & (which == k)
            out[mask] = chunks[k][0](t[mask])[:3 * n].T.reshape(-1, n, 3)
    for k, (t_hit, body_xyz) in hit.items():
        after = t >= t_hit
        if after.any():
            out[after, k] = np.einsum("tij,i->tj", body_matrices(t[after]), body_xyz)
    return out
