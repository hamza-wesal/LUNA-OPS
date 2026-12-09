"""Orbit service functions (contract: docs/interfaces.md). All outputs JSON-safe."""
from datetime import timedelta

import numpy as np

from data_sources import celestrak
from data_sources.omm import NUMERIC
from orbit import analytics, catalog, frames
from orbit.passes import find_passes, states

DISCLAIMER = ("Positions are SGP4 propagations of public CelesTrak GP mean elements, "
              "not GPS telemetry or operator ephemerides. Accuracy is typically of order "
              "kilometres near the element epoch and degrades with age and manoeuvres. "
              "Not for operational use.")


def _lst(arr, nd=3):
    """Rounded list with non-finite values mapped to None."""
    a = np.round(np.asarray(arr, dtype=float), nd)
    if np.isfinite(a).all():
        return a.tolist()
    obj = a.astype(object)
    obj[~np.isfinite(a)] = None
    return obj.tolist()


def _num(x, nd=3):
    return round(float(x), nd) if np.isfinite(x) else None


def catalog_status() -> dict:
    cat = catalog.get()
    groups, stamps, failed = [], [], False
    for name in celestrak.GP_GROUPS:
        meta = celestrak.read_meta(name)
        url = celestrak.SOURCES[name][0]
        groups.append({"name": name, "count": len(cat.group_ids.get(name, [])),
                       "retrieved_utc": meta.get("retrieved_utc"), "url": url,
                       "status": celestrak.status_of(name)})
        if meta.get("retrieved_utc"):
            stamps.append(meta["retrieved_utc"])
        failed |= celestrak.status_of(name) != "fresh"
    for name, (parent, _) in catalog.DERIVED.items():
        meta = celestrak.read_meta(parent)
        groups.append({"name": name, "count": len(cat.group_ids.get(name, [])),
                       "retrieved_utc": meta.get("retrieved_utc"),
                       "url": celestrak.SOURCES[parent][0],
                       "status": celestrak.status_of(parent), "derived_from": parent})
    ages = (frames.parse_utc().timestamp() - cat.epoch_unix) / 3600.0
    has = len(cat.ids) > 0
    return {
        "source": "CelesTrak GP data (OMM keywords, CSV)",
        "source_url": "https://celestrak.org/NORAD/elements/",
        "retrieved_utc": min(stamps) if stamps else None,
        "count": len(cat.ids),
        "groups": groups,
        "newest_epoch": cat.epoch[int(np.argmax(cat.epoch_unix))] if has else None,
        "oldest_epoch": cat.epoch[int(np.argmin(cat.epoch_unix))] if has else None,
        "median_age_h": round(float(np.median(ages)), 2) if has else None,
        "n_epoch_after_now": int(np.sum(ages < 0)) if has else 0,
        "epoch_note": "A few catalogue entries carry predicted elements with epochs later than the retrieval time; "
                      "their data age is shown as 0." if has and np.any(ages < 0) else None,
        "stale": bool(failed or not has),
        "model": "SGP4",
        "disclaimer": DISCLAIMER,
    }


def refresh(force: bool = False) -> dict:
    """Fetch whatever is due. Without force, groups younger than 24 h are left alone;
    with force, anything older than the 2 h CelesTrak interval is re-requested."""
    names = list(celestrak.GP_GROUPS) + ["satcat"]
    if not force:
        names = [n for n in names if celestrak.status_of(n) != "fresh"]
    if names:
        celestrak.fetch_many(names)
    return catalog_status()


def objects_table() -> dict:
    c = catalog.get()
    return {
        "ids": list(c.ids), "name": list(c.name), "intl": list(c.intl), "type": list(c.type),
        "regime": list(c.regime), "constellation": list(c.constellation),
        "groups": [list(g) for g in c.groups],
        "inc_deg": _lst(c.inc, 4), "ecc": _lst(c.ecc, 7), "period_min": _lst(c.period_min, 3),
        "apogee_km": _lst(c.apogee, 1), "perigee_km": _lst(c.perigee, 1),
        "raan_deg": _lst(c.raan, 4), "epoch": list(c.epoch),
    }


def positions(t_utc: str | None = None) -> dict:
    c = catalog.get()
    t = frames.parse_utc(t_utc)
    ok, r, v, jd, fr = c.propagate_all(t)
    r, v = r[ok], v[ok]
    r_e, v_e = frames.teme_to_ecef(r, v, jd[0], fr[0])
    alt = frames.ecef_to_geodetic(r_e)[2] if len(r) else np.zeros(0)
    return {
        "t_utc": frames.iso(t, ms=True), "n": int(ok.sum()),
        "ids": [c.ids[i] for i in np.flatnonzero(ok)],
        "r_ecef_km": _lst(r_e.ravel(), 3), "v_ecef_kms": _lst(v_e.ravel(), 5),
        "speed_inertial_kms": _lst(np.linalg.norm(v, axis=1), 4),
        "alt_km": _lst(alt, 2), "failed": int((~ok).sum()),
    }


def object_detail(cat_id: str, t_utc: str | None = None) -> dict:
    c = catalog.get()
    i = c.lookup(cat_id)
    t = frames.parse_utc(t_utc)
    jd, fr = frames.jd_pair(t)
    err, r, v = c.sats[i].sgp4(jd[0], fr[0])
    row = c.rows[i]
    elements = {k: (float(row[k]) if k in NUMERIC else row[k]) for k in row}
    elements["NORAD_CAT_ID"] = c.ids[i]
    state = dict.fromkeys(("r_teme_km", "v_teme_kms", "r_ecef_km", "v_ecef_kms", "lat_deg",
                           "lon_deg", "alt_km", "speed_inertial_kms", "speed_ecef_kms"))
    if err == 0:
        r_e, v_e = frames.teme_to_ecef(r, v, jd[0], fr[0])
        lat, lon, alt = frames.ecef_to_geodetic(r_e)
        state = {"r_teme_km": _lst(r), "v_teme_kms": _lst(v, 6), "r_ecef_km": _lst(r_e),
                 "v_ecef_kms": _lst(v_e, 6), "lat_deg": _num(lat, 5), "lon_deg": _num(lon, 5),
                 "alt_km": _num(alt), "speed_inertial_kms": _num(np.linalg.norm(v), 5),
                 "speed_ecef_kms": _num(np.linalg.norm(v_e), 5)}
    group = "active" if "active" in c.groups[i] else c.groups[i][0]
    return {
        "id": c.ids[i], "name": c.name[i], "intl": c.intl[i], "type": c.type[i],
        "regime": c.regime[i], "constellation": c.constellation[i],
        "elements": elements,
        "derived": {"period_min": _num(c.period_min[i]), "apogee_km": _num(c.apogee[i], 1),
                    "perigee_km": _num(c.perigee[i], 1)},
        "state": state,
        "provenance": {
            "source": f"CelesTrak GP, group {group}",
            "retrieved_utc": celestrak.read_meta(group).get("retrieved_utc"),
            "element_epoch": c.epoch[i], "propagation_time": frames.iso(t, ms=True),
            "data_age_h": max(0.0, round((t.timestamp() - float(c.epoch_unix[i])) / 3600.0, 2)),
            "model": "SGP4" if err == 0 else f"SGP4 (error code {err})",
        },
    }


def ground_track(cat_id: str, t_utc: str | None = None, minutes: float | None = None,
                 step_s: float = 30) -> dict:
    c = catalog.get()
    i = c.lookup(cat_id)
    t0 = frames.parse_utc(t_utc)
    span = 60.0 * float(minutes if minutes is not None else c.period_min[i])
    step = max(float(step_s), span / 5000.0, 1.0)
    off = np.arange(0.0, span + step * 0.999, step)
    off[-1] = span
    r, _ = states(c.sats[i], t0, off)
    good = np.isfinite(r).all(axis=1)
    off, r = off[good], r[good]
    lat, lon, alt = frames.ecef_to_geodetic(r)
    return {"t": [frames.iso(t0 + timedelta(seconds=float(s))) for s in off],
            "lat": _lst(lat, 4), "lon": _lst(lon, 4), "alt_km": _lst(alt, 2),
            "r_ecef_km": _lst(r)}


def _station(station: dict) -> dict:
    out = {"lat": float(station["lat"]), "lon": float(station["lon"]),
           "alt_m": float(station.get("alt_m", 0.0))}
    if station.get("name"):
        out["name"] = str(station["name"])
    return out


def passes(cat_id: str, station: dict, t_utc: str | None = None, hours: float = 24,
           mask_deg: float = 10) -> dict:
    c = catalog.get()
    i = c.lookup(cat_id)
    st = _station(station)
    hours = min(float(hours), 240.0)
    found = find_passes(c.sats[i], frames.parse_utc(t_utc), st, hours, float(mask_deg))
    return {"passes": found, "station": st, "mask_deg": float(mask_deg),
            "element_epoch": c.epoch[i],
            "note": "Geometric passes (no refraction, terrain or sunlight check) from SGP4. "
                    "A pass touching the window start or end is truncated there."}


def pass_profile(cat_id: str, station: dict, t_start: str, t_end: str,
                 freq_hz: float | None = None) -> dict:
    c = catalog.get()
    i = c.lookup(cat_id)
    st = _station(station)
    t0, t1 = frames.parse_utc(t_start), frames.parse_utc(t_end)
    span = max((t1 - t0).total_seconds(), 0.0)
    step = max(1.0, span / 900.0)
    off = np.append(np.arange(0.0, span, step), span)
    r, v = states(c.sats[i], t0, off)
    el, az, rng, rate = frames.look_angles(st["lat"], st["lon"], st["alt_m"] / 1000.0, r, v)
    freq = float(freq_hz) if freq_hz else None
    return {"t": [frames.iso(t0 + timedelta(seconds=float(s))) for s in off],
            "el_deg": _lst(el, 3), "az_deg": _lst(az, 3), "range_km": _lst(rng, 3),
            "range_rate_kms": _lst(rate, 5),
            "doppler_hz": _lst(frames.doppler_hz(freq, rate), 1) if freq else None,
            "freq_hz": freq, "freq_source": "user-illustrative" if freq else None}


def population_analytics() -> dict:
    return analytics.population(catalog.get())


def parking_orbit_report(alt_km: float, inc_deg: float, raan_deg: float = 0,
                         ecc: float = 0) -> dict:
    return analytics.parking_orbit(catalog.get(), float(alt_km), float(inc_deg),
                                   float(raan_deg), float(ecc))
