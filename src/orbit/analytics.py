"""Population statistics over the merged catalog (mean elements)."""
import numpy as np

from common.constants import MU_EARTH, R_EARTH

NOTE = ("Counts cover only objects in the downloaded CelesTrak groups (active payloads, "
        "listed constellations, three fragmentation debris clouds, rocket bodies by name), "
        "not the full tracked catalog. Altitude = semi-major axis minus 6378.137 km. "
        "The last altitude bin (2000 km upward) is an overflow bin. The heatmap covers "
        "0-2000 km only. Velocity is the mean circular speed sqrt(mu/a).")

ALT_EDGES = np.arange(0.0, 2000.1, 50.0)


def _hist(values, edges):
    counts, edges = np.histogram(values, bins=edges)
    return {"edges": [round(float(e), 4) for e in edges], "counts": [int(c) for c in counts]}


def _tally(values):
    out = {}
    for v in values:
        if v is not None:
            out[v] = out.get(v, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def shell_rows(mean_alt, lo=200.0, hi=2000.0, width=50.0):
    """Objects per spherical shell and number density per 1e9 km^3."""
    edges = np.arange(lo, hi + width / 2, width)
    counts = np.histogram(mean_alt, bins=edges)[0]
    vol = 4.0 / 3.0 * np.pi * np.diff((R_EARTH + edges) ** 3)
    return [{"alt_lo": float(a), "alt_hi": float(b), "count": int(c),
             "density_per_1e9_km3": round(float(c / v * 1e9), 4)}
            for a, b, c, v in zip(edges[:-1], edges[1:], counts, vol)]


def population(cat):
    alt = cat.a_km - R_EARTH
    heat, a_e, i_e = np.histogram2d(alt, cat.inc, bins=[ALT_EDGES, np.arange(0.0, 180.1, 5.0)])
    alt_hist_edges = np.append(ALT_EDGES, max(400000.0, float(alt.max()) + 1) if len(alt) else 400000.0)
    return {
        "total": len(cat.ids),
        "by_regime": _tally(cat.regime),
        "by_type": _tally(cat.type),
        "by_constellation": _tally(cat.constellation),
        "hist": {
            "altitude_km": _hist(alt, alt_hist_edges),
            "inclination_deg": _hist(cat.inc, np.arange(0.0, 180.1, 2.0)),
            "period_min": _hist(cat.period_min, np.append(np.arange(80.0, 140.1, 2.0),
                                                          [200, 400, 700, 800, 1400, 1470, 100000])),
            "eccentricity": _hist(cat.ecc, [0, .001, .002, .005, .01, .02, .05, .1, .25, .5, .75, 1.0]),
            "velocity_kms": _hist(np.sqrt(MU_EARTH / cat.a_km), np.arange(0.0, 8.01, 0.2)),
            "raan_deg": _hist(cat.raan, np.arange(0.0, 360.1, 10.0)),
        },
        "alt_inc_heatmap": {"alt_edges": [float(x) for x in a_e], "inc_edges": [float(x) for x in i_e],
                            "counts": [[int(c) for c in row] for row in heat]},
        "shells": shell_rows(alt),
        "note": NOTE,
    }


def parking_orbit(cat, alt_km, inc_deg, raan_deg=0.0, ecc=0.0, half_band_km=25.0):
    a = R_EARTH + alt_km
    lo = a * (1 - ecc) - R_EARTH - half_band_km
    hi = a * (1 + ecc) - R_EARTH + half_band_km
    crossing = np.flatnonzero((cat.perigee <= hi) & (cat.apogee >= lo))
    mean_alt = cat.a_km - R_EARTH
    shells = shell_rows(mean_alt, lo=100.0, hi=2000.0)
    dens = np.array([s["density_per_1e9_km3"] for s in shells])
    percentile = None
    here = [s for s in shells if s["alt_lo"] <= alt_km < s["alt_hi"]]
    if here:
        d = here[0]["density_per_1e9_km3"]
        percentile = round(float(100.0 * np.mean(dens < d)), 1)
    score = np.abs(cat.a_km[crossing] - a) / half_band_km + np.abs(cat.inc[crossing] - inc_deg) / 5.0
    near = crossing[np.argsort(score, kind="stable")][:25]
    return {
        "query": {"alt_km": float(alt_km), "inc_deg": float(inc_deg),
                  "raan_deg": float(raan_deg), "ecc": float(ecc)},
        "band_km": [round(float(lo), 1), round(float(hi), 1)],
        "neighbours_count": int(len(crossing)),
        "density_percentile": percentile,
        "nearby": [{"id": cat.ids[i], "name": cat.name[i], "type": cat.type[i],
                    "perigee_km": round(float(cat.perigee[i]), 1),
                    "apogee_km": round(float(cat.apogee[i]), 1),
                    "inc_deg": round(float(cat.inc[i]), 2)} for i in near],
        "shell_profile": [s for s in shells
                          if s["alt_hi"] > alt_km - 300 and s["alt_lo"] < alt_km + 300],
        "caveats": [
            "Neighbours are objects whose perigee-apogee range overlaps the band; this is not a conjunction prediction.",
            "Only the downloaded CelesTrak groups are counted; most tracked debris and all untracked debris are absent.",
            "Density percentile ranks this 50 km shell (by mean altitude) among shells from 100 to 2000 km.",
            "RAAN is recorded but not used: plane orientation drifts and differs per object.",
            "Atmospheric drag lifetime of a low parking orbit is not modelled.",
        ],
    }
