"""Policy-respecting download cache for CelesTrak (and optional SatNOGS) data.

Rules enforced here (https://celestrak.org/usage-policy.php):
* a query is requested at most once per its minimum interval (GP 2 h,
  SATCAT 12 h, SOCRATES 14 h), counting failed attempts too;
* a pause between requests;
* any non-200 answer stops all further CelesTrak requests (2 h cool-down),
  with no retries; cached data keep being served.
Every file has a sidecar ``<file>.meta.json``.
"""
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from common.paths import DATA_RAW

BASE = "https://celestrak.org"
GP = BASE + "/NORAD/elements/gp.php?{q}&FORMAT=CSV"
HOUR = 3600.0
STALE_H = 24.0
DELAY_S = 3.0
USER_AGENT = "luna-ops-edu/0.1"

# name -> (url, min interval s, text the first line must contain)
SOURCES = {name: (GP.format(q=f"GROUP={name}"), 2 * HOUR, "NORAD_CAT_ID") for name in (
    "active", "stations", "gnss", "weather", "oneweb",
    "fengyun-1c-debris", "iridium-33-debris", "cosmos-2251-debris")}
# No rocket-body GROUP exists; a NAME query returns objects whose name contains "R/B".
SOURCES["rocket-bodies"] = (GP.format(q="NAME=R%2FB"), 2 * HOUR, "NORAD_CAT_ID")
GP_GROUPS = tuple(SOURCES)
SOURCES["satcat"] = (BASE + "/pub/satcat.csv", 12 * HOUR, "NORAD_CAT_ID")
SOURCES["socrates"] = (BASE + "/SOCRATES/sort-minRange.csv", 14 * HOUR, "NORAD_CAT_ID_1")

_last_request = 0.0


def raw_dir() -> Path:
    """Cache directory; LUNA_ORBIT_RAW overrides it (offline tests use fixtures)."""
    return Path(os.environ.get("LUNA_ORBIT_RAW") or DATA_RAW / "orbit")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def age_s(stamp):
    if not stamp:
        return None
    then = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    return (utcnow() - then).total_seconds()


def data_path(name: str) -> Path:
    return raw_dir() / f"{name}.csv"


def read_meta(name: str) -> dict:
    p = raw_dir() / f"{name}.csv.meta.json"
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return {}


def _write_meta(name, meta):
    raw_dir().mkdir(parents=True, exist_ok=True)
    (raw_dir() / f"{name}.csv.meta.json").write_text(json.dumps(meta, indent=1))


def status_of(name: str) -> str:
    """'fresh' | 'stale' | 'missing' for one cached query."""
    meta = read_meta(name)
    if not data_path(name).exists():
        return "missing"
    a = age_s(meta.get("retrieved_utc"))
    if a is None or a > STALE_H * HOUR or meta.get("error"):
        return "stale"
    return "fresh"


def _cooldown_active() -> bool:
    try:
        stamp = json.loads((raw_dir() / "_cooldown.json").read_text())["since_utc"]
    except (OSError, ValueError, KeyError):
        return False
    return age_s(stamp) < 2 * HOUR


def fetch(name: str, session=None) -> str:
    """Refresh one source if allowed. Returns what happened; never raises on HTTP trouble."""
    global _last_request
    url, min_interval, marker = SOURCES[name]
    meta = read_meta(name)
    for key in ("retrieved_utc", "last_attempt_utc"):
        a = age_s(meta.get(key))
        if a is not None and a < min_interval:
            return "cached (inside minimum interval)"
    if _cooldown_active():
        return "skipped (cool-down after an earlier HTTP error)"
    time.sleep(max(0.0, DELAY_S - (time.monotonic() - _last_request)))
    meta.update(url=url, last_attempt_utc=iso(utcnow()))
    _write_meta(name, meta)  # recorded before the request, so a crash cannot cause a repeat
    http = session or requests
    try:
        resp = http.get(url, timeout=120, headers={"User-Agent": USER_AGENT},
                        allow_redirects=False)
    except requests.RequestException as exc:
        meta["error"] = f"{type(exc).__name__}"
        _write_meta(name, meta)
        return f"failed ({meta['error']})"
    finally:
        _last_request = time.monotonic()
    body = resp.content
    if resp.status_code != 200:
        meta["error"] = f"HTTP {resp.status_code}: {resp.text[:300]}"
        _write_meta(name, meta)
        (raw_dir() / "_cooldown.json").write_text(
            json.dumps({"since_utc": iso(utcnow()), "url": url, "error": meta["error"]}))
        return f"failed ({meta['error']})"
    if marker.encode() not in body[:600]:
        meta["error"] = "unexpected response: " + body[:200].decode("utf-8", "replace")
        _write_meta(name, meta)
        return f"failed ({meta['error']})"
    tmp = data_path(name).with_suffix(".tmp")
    tmp.write_bytes(body)
    tmp.replace(data_path(name))
    (raw_dir() / "_cooldown.json").unlink(missing_ok=True)  # the service answers again
    meta.update(retrieved_utc=iso(utcnow()), bytes=len(body),
                last_modified=resp.headers.get("Last-Modified"), error=None)
    _write_meta(name, meta)
    return f"downloaded {len(body)} bytes"


def fetch_many(names, log=None) -> dict:
    out = {}
    with requests.Session() as session:
        for name in names:
            out[name] = fetch(name, session)
            if log:
                log(f"{name}: {out[name]}")
    return out
