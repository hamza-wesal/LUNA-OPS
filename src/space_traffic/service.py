"""Space-traffic service functions (contract: docs/interfaces.md)."""
import time
from datetime import timedelta

import numpy as np

from data_sources import celestrak
from data_sources.omm import norm_id
from orbit import catalog, frames
from space_traffic import screening
from space_traffic import socrates as soc

SOCRATES_NOTE = ("Rows are CelesTrak SOCRATES Plus assessments, copied unchanged: SGP4 screening of "
                 "public GP data, threshold 5 km, active payloads against the catalog. Maximum "
                 "probability is an upper bound from assumed covariance, not an operational Pc. "
                 "Sorted by minimum range.")
DISCLAIMER = ("Educational screen of SGP4-propagated public elements. Element errors are typically "
              "kilometres, no covariance is available and no collision probability is computed. "
              "A listed approach is not a collision warning and absence is not clearance.")
MAX_OBJECTS_CAP = 3000


def socrates(refresh: bool = False, limit: int = 500, min_rel_speed_kms: float = 0.1,
             upcoming_only: bool = False) -> dict:
    """Closest `limit` encounter rows of the cached report (the full file has ~2e5 rows).

    Rows slower than `min_rel_speed_kms` are docked or co-orbiting pairs and are
    counted in `colocated_hidden` instead of listed. With `upcoming_only`, encounters whose
    closest approach has already happened are counted in `past_hidden`.
    """
    if refresh:
        celestrak.fetch("socrates")
    meta = celestrak.read_meta("socrates")
    df = soc.load()
    out = {"source_url": celestrak.SOURCES["socrates"][0],
           "retrieved_utc": meta.get("retrieved_utc"), "available": df is not None,
           "rows": [], "note": SOCRATES_NOTE}
    if df is not None:
        total = int(len(df))
        if upcoming_only:
            now = celestrak.utcnow().strftime("%Y-%m-%d %H:%M:%S")
            df = df[df["TCA"] > now]
            out["past_hidden"] = total - int(len(df))
        rows, hidden, start = [], 0, 0
        while len(rows) < int(limit) and start < len(df):
            for row in soc.to_rows(df.iloc[start:start + 2000]):
                if (row["rel_speed_kms"] or 0) < min_rel_speed_kms:
                    hidden += 1
                else:
                    rows.append(row)
                    if len(rows) >= int(limit):
                        break
            start += 2000
        out["rows"], out["colocated_hidden"] = rows, hidden
        out["total_rows"] = total
        out["stale"] = celestrak.status_of("socrates") != "fresh"
    return out


def _select(cat, group_or_ids):
    if isinstance(group_or_ids, str) and group_or_ids in cat.group_ids:
        return [cat.index[i] for i in cat.group_ids[group_or_ids] if i in cat.index]
    items = group_or_ids.split(",") if isinstance(group_or_ids, str) else group_or_ids
    idx = []
    for item in items:
        try:
            idx.append(cat.lookup(norm_id(item)))
        except (ValueError, KeyError):
            raise KeyError(f"unknown group or catalog id: {item}") from None
    return list(dict.fromkeys(idx))


def screen(group_or_ids="stations", hours: float = 24, threshold_km: float = 10,
           max_objects: int = 400, t_utc: str | None = None) -> dict:
    """Screen a bounded subset. Larger selections are thinned evenly (deterministic)."""
    clock = time.perf_counter()
    cat = catalog.get()
    idx = _select(cat, group_or_ids)
    limit = max(2, min(int(max_objects), MAX_OBJECTS_CAP))
    n_selected = len(idx)
    if n_selected > limit:
        idx = [idx[k] for k in np.linspace(0, n_selected - 1, limit).round().astype(int)]
    t0 = frames.parse_utc(t_utc)
    hours = min(float(hours), 72.0)
    sats = [cat.sats[i] for i in idx]
    events, refined, colocated = [], 0, 0
    if len(sats) >= 2:
        events, refined, colocated = screening.run(sats, t0, hours, float(threshold_km))
    cands = [{"a_id": cat.ids[idx[i]], "a_name": cat.name[idx[i]],
              "b_id": cat.ids[idx[j]], "b_name": cat.name[idx[j]],
              "tca": frames.iso(t0 + timedelta(seconds=t), ms=True),
              "miss_km": round(miss, 4), "rel_speed_kms": round(vrel, 4)}
             for i, j, t, miss, vrel in events[:200]]
    track = None
    if events:
        i, j, t, _, _ = events[0]
        offs = np.arange(-60.0, 60.1, 2.0)
        jd, fr = frames.jd_pair(t0, t + offs)
        rel = sats[j].sgp4_array(jd, fr)[1] - sats[i].sgp4_array(jd, fr)[1]
        track = {"t_s": [float(x) for x in offs], "rel_km": np.round(rel, 4).tolist(),
                 "frame": "TEME, b minus a, t relative to TCA"}
    return {"n_objects": len(sats), "n_selected": n_selected,
            "n_pairs_possible": len(sats) * (len(sats) - 1) // 2,
            "n_pairs_refined": refined, "n_colocated_excluded": colocated,
            "n_events": len(events), "t_start": frames.iso(t0), "horizon_h": hours,
            "threshold_km": float(threshold_km), "candidates": cands, "closest_track": track,
            "elapsed_s": round(time.perf_counter() - clock, 2), "disclaimer": DISCLAIMER}
