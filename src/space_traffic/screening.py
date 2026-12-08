"""Educational all-on-all conjunction screen: KD-tree sieve plus TCA refinement."""
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.spatial import cKDTree

from orbit import frames

V_REL_MAX = 16.0      # km/s, above the head-on LEO closing speed
CURVATURE_KM = 5.0    # allowance for the straight-line approximation over half a step
COLOCATED_KM, COLOCATED_KMS = 1.0, 0.01


def _state(sat, t0, s):
    jd, fr = frames.jd_pair(t0, s)
    err, r, v = sat.sgp4(jd[0], fr[0])
    if err:
        return np.full(3, np.nan), np.full(3, np.nan)
    return np.array(r), np.array(v)


def coarse_hits(sats, t0, duration_s, threshold_km, step_s=30.0, chunk=120):
    """{(i, j): [estimated TCA offsets]} for pairs whose linearised miss is small."""
    from sgp4.api import SatrecArray
    arr = SatrecArray(sats)
    times = np.arange(0.0, duration_s + step_s, step_s)
    radius = threshold_km + V_REL_MAX * step_s / 2.0
    hits = {}
    for start in range(0, len(times), chunk):
        block = times[start:start + chunk]
        jd, fr = frames.jd_pair(t0, block)
        err, r, v = arr.sgp4(jd, fr)
        for k, t in enumerate(block):
            valid = np.flatnonzero((err[:, k] == 0) & np.isfinite(r[:, k, 0]))
            if len(valid) < 2:
                continue
            pairs = cKDTree(r[valid, k]).query_pairs(radius, output_type="ndarray")
            if not len(pairs):
                continue
            i, j = valid[pairs[:, 0]], valid[pairs[:, 1]]
            dr, dv = r[j, k] - r[i, k], v[j, k] - v[i, k]
            vv = np.maximum(np.einsum("ij,ij->i", dv, dv), 1e-12)
            tau = np.clip(-np.einsum("ij,ij->i", dr, dv) / vv, -step_s / 2, step_s / 2)
            miss = np.linalg.norm(dr + tau[:, None] * dv, axis=1)
            for m in np.flatnonzero(miss < threshold_km + CURVATURE_KM):
                hits.setdefault((int(i[m]), int(j[m])), []).append(float(t + tau[m]))
    return hits


def refine(sat_a, sat_b, t0, guess, half_width, duration_s):
    """Minimise separation near guess. Returns (t, miss_km, rel_speed_kms)."""
    def dist(s):
        d = np.linalg.norm(_state(sat_b, t0, s)[0] - _state(sat_a, t0, s)[0])
        return d if np.isfinite(d) else 1e12
    lo, hi = max(0.0, guess - half_width), min(duration_s, guess + half_width)
    best = minimize_scalar(dist, bounds=(lo, hi), method="bounded", options={"xatol": 1e-3})
    speed = np.linalg.norm(_state(sat_b, t0, best.x)[1] - _state(sat_a, t0, best.x)[1])
    return float(best.x), float(best.fun), float(speed)


def run(sats, t0, hours, threshold_km, step_s=30.0):
    """Returns (events [(i, j, t, miss, vrel)], n_pairs_refined, n_colocated_pairs)."""
    duration = hours * 3600.0
    hits = coarse_hits(sats, t0, duration, threshold_km, step_s)
    events, colocated, refined = [], 0, 0
    for (i, j), ts in hits.items():
        r_a, v_a = _state(sats[i], t0, ts[0])
        r_b, v_b = _state(sats[j], t0, ts[0])
        if np.linalg.norm(r_b - r_a) < COLOCATED_KM and np.linalg.norm(v_b - v_a) < COLOCATED_KMS:
            colocated += 1       # docked modules / identical element sets
            continue
        refined += 1
        # merge samples that belong to the same approach; slow formations are
        # reported at most once per 45 minutes
        clusters = []
        for t in sorted(ts):
            if clusters and t - clusters[-1][-1] <= 2 * step_s and t - clusters[-1][0] < 2700:
                clusters[-1].append(t)
            else:
                clusters.append([t])
        found = []
        for cl in clusters:
            t, miss, vrel = refine(sats[i], sats[j], t0, 0.5 * (cl[0] + cl[-1]),
                                   0.5 * (cl[-1] - cl[0]) + step_s, duration)
            if miss <= threshold_km and not any(abs(t - f[2]) < 60 for f in found):
                found.append((i, j, t, miss, vrel))
        events.extend(found)
    events.sort(key=lambda e: e[3])
    return events, refined, colocated
