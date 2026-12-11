"""NOAA Space Weather Prediction Center feeds (public JSON, no key).

https://services.swpc.noaa.gov/ - US government data. Each feed is cached on disk with its own
retrieval time, so the UI can always say whether a value is live, cached or missing. Nothing is
ever filled in: a feed that was never retrieved is reported as null.
"""
import json
import os
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from common.paths import PROJECT_ROOT

from .celestrak import USER_AGENT, age_s, iso, utcnow

BASE = "https://services.swpc.noaa.gov/"
SOURCE = {"name": "NOAA Space Weather Prediction Center", "url": "https://www.swpc.noaa.gov/"}
MIN_INTERVAL_S = 300      # never ask for a feed more often than this
LIVE_S = 900              # a value fetched within this window, without a later error, is "live"
OBS_MAX_AGE_S = 7200      # older proton measurements cannot describe present conditions
TIMEOUT_S = 6
# NOAA solar radiation storm scale: S1 starts at 10 pfu, S2 at 100 pfu (protons >= 10 MeV).
S1_PFU, S2_PFU = 10.0, 100.0

_lock = threading.Lock()


def cache_file() -> Path:
    return Path(os.environ.get("LUNA_LIVE_DIR") or PROJECT_ROOT / "data" / "live") / "spaceweather.json"


def offline_mode() -> bool:
    return os.environ.get("LUNA_OFFLINE") == "1"


def _utc(stamp: str) -> str:
    """SWPC times are UTC, with or without a suffix."""
    t = datetime.fromisoformat(str(stamp).strip().replace("Z", "+00:00"))
    return iso(t if t.tzinfo else t.replace(tzinfo=timezone.utc))


def parse_kp(data):
    rows = [r for r in data if isinstance(r, dict) and r.get("Kp") is not None]
    last = rows[-1]
    return {"kp": float(last["Kp"]), "time_utc": _utc(last["time_tag"]),
            "history": [[_utc(r["time_tag"]), float(r["Kp"])] for r in rows[-24:]]}


def parse_scales(data):
    now = data["0"]
    return {k: int(now[k]["Scale"]) for k in ("R", "S", "G") if now[k].get("Scale") is not None}


def parse_wind(data):
    return {"speed_kms": float(data[0]["proton_speed"]), "time_utc": _utc(data[0]["time_tag"])}


def parse_mag(data):
    return {"bt_nt": float(data[0]["bt"]), "bz_nt": float(data[0]["bz_gsm"]), "time_utc": _utc(data[0]["time_tag"])}


def parse_protons(data):
    rows = [r for r in data if r.get("energy") == ">=10 MeV" and r.get("flux") is not None]
    last = max(rows, key=lambda r: r["time_tag"])
    flux = float(last["flux"])
    if not 0 <= flux < 1e9:
        raise ValueError("implausible proton flux")
    return {"flux_pfu": flux, "time_utc": _utc(last["time_tag"])}


def parse_xray(data):
    return {"current_class": str(data[0]["current_class"])[:8], "time_utc": _utc(data[0]["time_tag"])}


def parse_alerts(data, now=None):
    """Headlines of messages issued in the last 72 hours, newest first."""
    now = now or utcnow()
    out = []
    for item in data:
        issued = _utc(item["issue_datetime"])
        if now - datetime.fromisoformat(issued.replace("Z", "+00:00")) > timedelta(hours=72):
            continue
        for line in str(item["message"]).splitlines():
            head = line.strip()
            if head.split(":")[0].endswith(("ALERT", "WARNING", "WATCH", "SUMMARY")) and ":" in head:
                out.append({"issued_utc": issued, "headline": head[:160]})
                break
    return sorted(out, key=lambda a: a["issued_utc"], reverse=True)[:6]


FEEDS = {
    "kp": ("products/noaa-planetary-k-index.json", parse_kp),
    "scales": ("products/noaa-scales.json", parse_scales),
    "wind": ("products/summary/solar-wind-speed.json", parse_wind),
    "mag": ("products/summary/solar-wind-mag-field.json", parse_mag),
    "protons": ("json/goes/primary/integral-protons-6-hour.json", parse_protons),
    "xray": ("json/goes/primary/xray-flares-latest.json", parse_xray),
    "alerts": ("products/alerts.json", parse_alerts),
}


def _read() -> dict:
    try:
        data = json.loads(cache_file().read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(cache: dict) -> None:
    path = cache_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(cache))
    tmp.replace(path)


def refresh(session=None) -> dict:
    """Fetch every feed that is due. Failures keep the previous value and record the error."""
    cache = _read()
    due = [n for n in FEEDS
           if (a := age_s(cache.get(n, {}).get("last_attempt_utc"))) is None or a >= MIN_INTERVAL_S]
    if not due or offline_mode():
        return cache
    http, unreachable = session or requests, None
    for name in due:
        path, parse = FEEDS[name]
        entry = cache.setdefault(name, {})
        entry["last_attempt_utc"] = iso(utcnow())
        try:
            if unreachable:
                raise requests.ConnectionError(unreachable)
            resp = http.get(BASE + path, timeout=TIMEOUT_S, headers={"User-Agent": USER_AGENT})
            if resp.status_code != 200:
                raise ValueError(f"HTTP {resp.status_code}")
            entry.update(value=parse(resp.json()), retrieved_utc=iso(utcnow()), error=None)
        except (requests.ConnectionError, requests.Timeout) as exc:
            unreachable = entry["error"] = type(exc).__name__  # do not wait for six more timeouts
        except Exception as exc:  # a changed or broken feed must not take down the others
            entry["error"] = f"{type(exc).__name__}: {exc}"[:200]
    _write(cache)
    return cache


def _state(entry: dict) -> str:
    """'live' | 'cached' | 'offline' (last request failed) | 'unavailable'."""
    if "value" not in entry:
        return "unavailable"
    if entry.get("error"):
        return "offline"
    return "live" if age_s(entry["retrieved_utc"]) <= LIVE_S and not offline_mode() else "cached"


def surface_conditions(protons: dict | None) -> dict:
    """Radiation flag for a surface crew or rover. Thresholds are NOAA's S1/S2; reading them as
    caution/hold for lunar surface work is this project's own simplification."""
    if not protons or age_s(protons["time_utc"]) > OBS_MAX_AGE_S:
        return {"level": "unknown", "text": "No proton measurement from the last 2 hours, so present conditions are unknown."}
    flux = protons["flux_pfu"]
    if flux >= S2_PFU:
        return {"level": "hold", "text": "Strong solar proton event (NOAA S2 or higher). This rule would suspend surface work."}
    if flux >= S1_PFU:
        return {"level": "caution", "text": "Solar radiation storm in progress (NOAA S1). This rule would limit surface work."}
    return {"level": "quiet", "text": "No solar radiation storm: proton flux is below the NOAA S1 threshold."}


def conditions(session=None) -> dict:
    with _lock:
        cache = refresh(session)
    feeds = {}
    for name, (path, _) in FEEDS.items():
        entry = cache.get(name, {})
        feeds[name] = {"state": _state(entry), "value": entry.get("value"), "url": BASE + path,
                       "retrieved_utc": entry.get("retrieved_utc")}
    states = {f["state"] for f in feeds.values()}
    if states == {"live"}:
        overall = "live"
    elif "live" in states:
        overall = "partial"
    elif "offline" in states:
        overall = "offline"
    else:
        overall = "cached" if "cached" in states else "unavailable"
    stamps = [f["retrieved_utc"] for f in feeds.values() if f["retrieved_utc"]]
    return {"source": SOURCE, "state": overall, "retrieved_utc": min(stamps) if stamps else None, "feeds": feeds,
            "surface": surface_conditions(feeds["protons"]["value"])}
