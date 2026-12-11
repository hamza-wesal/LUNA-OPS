"""Moon Atlas: curated mission history and where lunar orbiters are now.

Positions are Moon-fixed (MCMF, see src/common/lunar_frame.py axes) in km. Real ephemerides come
from JPL Horizons (ICRF vectors rotated with the IAU lunar orientation model, main terms only).
Live downloads are cached in data/live/; data/curated/moon_ephemeris.json.gz is the offline copy.
"""
import gzip
import json
import os
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from fastapi import APIRouter

router = APIRouter(prefix="/api/atlas")

ROOT = Path(__file__).resolve().parents[2]
CURATED = ROOT / "data" / "curated"
SNAPSHOT = CURATED / "moon_ephemeris.json.gz"
CACHE = ROOT / "data" / "live" / "moon_ephemeris.json.gz"
HORIZONS = "https://ssd.jpl.nasa.gov/api/horizons.api"
R_MOON, MU_MOON = 1737.4, 4902.800
DAYS_BACK, DAYS_AHEAD, STEP_S = 2, 20, 360
TDB_MINUS_UTC = 69.184
_lock = threading.Lock()
_last_attempt = 0.0


def _load(name):
    return json.loads((CURATED / name).read_text(encoding="utf-8"))


def icrf_to_moon_fixed(xyz, unix_s):
    """Rotate ICRF vectors (N, 3) into the Moon body frame (IAU WGCCRE, largest libration terms)."""
    d = np.asarray(unix_s, dtype=float) / 86400.0 + 2440587.5 - 2451545.0
    T = d / 36525.0
    e1 = np.radians(125.045 - 0.0529921 * d)
    e2 = np.radians(250.089 - 0.1059842 * d)
    e3 = np.radians(260.008 + 13.0120009 * d)
    e4 = np.radians(176.625 + 13.3407154 * d)
    ra = np.radians(269.9949 + 0.0031 * T - 3.8787 * np.sin(e1) - 0.1204 * np.sin(e2)
                    + 0.0700 * np.sin(e3) - 0.0172 * np.sin(e4))
    dec = np.radians(66.5392 + 0.0130 * T + 1.5419 * np.cos(e1) + 0.0239 * np.cos(e2)
                     - 0.0278 * np.cos(e3) + 0.0068 * np.cos(e4))
    w = np.radians(38.3213 + 13.17635815 * d + 3.5610 * np.sin(e1) + 0.1208 * np.sin(e2)
                   - 0.0642 * np.sin(e3) + 0.0158 * np.sin(e4))
    x, y, z = np.asarray(xyz, dtype=float).T

    def rz(a, x, y):
        return np.cos(a) * x + np.sin(a) * y, -np.sin(a) * x + np.cos(a) * y

    x, y = rz(ra + np.pi / 2, x, y)
    y, z = rz(np.pi / 2 - dec, y, z)
    x, y = rz(w, x, y)
    return np.stack([x, y, z], axis=-1)


def parse_vectors(text):
    """Horizons CSV VECTORS table (VEC_TABLE=1) -> (unix seconds UTC, ICRF km)."""
    if "$$SOE" not in text:
        raise ValueError("Horizons returned no ephemeris")
    rows = [r.split(",") for r in text.split("$$SOE")[1].split("$$EOE")[0].strip().splitlines()]
    t = np.array([(float(r[0]) - 2440587.5) * 86400.0 - TDB_MINUS_UTC for r in rows])
    return t, np.array([[float(v) for v in r[2:5]] for r in rows])


def _fetch_one(code, start, stop):
    stamp = lambda s: "'" + time.strftime("%Y-%m-%d %H:%M", time.gmtime(s)) + "'"
    query = urllib.parse.urlencode(dict(
        format="text", COMMAND=f"'{code}'", EPHEM_TYPE="VECTORS", CENTER="'500@301'", REF_PLANE="FRAME",
        VEC_TABLE="1", CSV_FORMAT="YES", OBJ_DATA="NO", START_TIME=stamp(start), STOP_TIME=stamp(stop),
        STEP_SIZE=f"'{STEP_S // 60} m'"))
    with urllib.request.urlopen(f"{HORIZONS}?{query}", timeout=25) as r:
        t, xyz = parse_vectors(r.read().decode("utf-8", "replace"))
    fixed = icrf_to_moon_fixed(xyz, t)
    return {"t0": round(float(t[0]), 1), "step_s": STEP_S, "xyz": np.round(fixed).astype(int).tolist()}


def fetch_ephemeris(now=None):
    now = now or time.time()
    start = (now // 3600) * 3600 - DAYS_BACK * 86400
    stop = start + (DAYS_BACK + DAYS_AHEAD) * 86400
    wanted = [o for o in _load("moon_status.json")["orbiters"] if "horizons" in o and not o.get("list_only")]

    tracks = {}
    for o in wanted:  # one at a time: Horizons rejects parallel requests
        for attempt in range(3):
            try:
                tracks[o["id"]] = _fetch_one(o["horizons"], start, stop)
                break
            except Exception:  # one missing target must not lose the others
                time.sleep(1 + attempt * 2)
    if not tracks:
        raise ValueError("no ephemerides retrieved")
    return {"retrieved_unix": round(now), "tracks": tracks}


def _read(path):
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write_ephemeris(data, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"))
    tmp.replace(path)


def _refresh():
    try:
        write_ephemeris(fetch_ephemeris(), CACHE)
    except Exception:
        pass  # the stored copy keeps being served
    finally:
        _lock.release()


def ephemeris():
    """Answers at once with the best stored copy; a stale one is refreshed in the background.
    Returns (data, origin)."""
    global _last_attempt
    if os.environ.get("LUNA_OFFLINE") == "1":
        return _read(SNAPSHOT), "snapshot"
    cached = _read(CACHE)
    if cached and time.time() - cached["retrieved_unix"] < 86400:
        return cached, "live"
    if time.time() - _last_attempt > 900 and _lock.acquire(blocking=False):
        _last_attempt = time.time()
        threading.Thread(target=_refresh, daemon=True).start()
    if cached:
        return cached, "cache"
    return _read(SNAPSHOT), "snapshot"


def kepler_ellipse(k, points=361):
    """One two-body ellipse with the published size and tilt, for illustration only. Node, orientation
    and perturbations are unknown, so it is drawn as a fixed outline with no position along it."""
    rp, ra = R_MOON + k["peri_alt_km"], R_MOON + k["apo_alt_km"]
    a, e = (rp + ra) / 2, (ra - rp) / (ra + rp)
    E = np.linspace(0, 2 * np.pi, points)
    x, y = a * (np.cos(E) - e), a * np.sqrt(1 - e * e) * np.sin(E)
    w, inc, node = (np.radians(k[key]) for key in ("argp_deg", "inc_deg", "raan_deg"))
    x, y = x * np.cos(w) - y * np.sin(w), x * np.sin(w) + y * np.cos(w)
    y, z = y * np.cos(inc), y * np.sin(inc)
    xyz = np.stack([x * np.cos(node) - y * np.sin(node), x * np.sin(node) + y * np.cos(node), z], axis=-1)
    return {"t0": 0, "step_s": 0, "period_s": round(float(2 * np.pi * np.sqrt(a**3 / MU_MOON))),
            "xyz": np.round(xyz).astype(int).tolist()}


@router.get("/data")
def data():
    return {**_load("moon_missions.json"), "discoveries": _load("moon_discoveries.json"),
            "status": _load("moon_status.json")}


@router.get("/orbiters")
def orbiters():
    eph, origin = ephemeris()
    eph = eph or {"retrieved_unix": None, "tracks": {}}
    craft = []
    for o in _load("moon_status.json")["orbiters"]:
        item = {k: o[k] for k in ("id", "name", "country", "color", "note", "source")}
        if o.get("list_only"):
            item["method"] = "not drawn"
        elif "kepler" in o:
            item.update(method="approximate", track=kepler_ellipse(o["kepler"]))
        elif o["id"] in eph["tracks"]:
            item.update(method="ephemeris", track=eph["tracks"][o["id"]])
        else:
            item["method"] = "not drawn"
        craft.append(item)
    return {"origin": origin, "retrieved_unix": eph["retrieved_unix"], "craft": craft}
