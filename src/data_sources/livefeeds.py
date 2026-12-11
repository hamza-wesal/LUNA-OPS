"""Keyless public space feeds for the Live Space Feed page.

Same rules as swpc.py: each feed is cached on disk (data/live/feeds/) with its own retrieval
time, a failure keeps the previous value, LUNA_OFFLINE=1 never touches the network, and nothing
is invented. US government feeds also have a committed snapshot in data/processed/feeds/.
States: "live" (fetched recently, no error since), "stored" (older copy), "unavailable".
"""
import json
import os
import threading
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

import requests

from common.paths import DATA_PROCESSED, PROJECT_ROOT

from .celestrak import USER_AGENT, age_s, iso, utcnow

TIMEOUT_S = 12
MAX_BYTES = 8 * 1024 * 1024
SWPC = "https://services.swpc.noaa.gov/"
LL2 = "https://ll.thespacedevs.com/2.3.0/launches/"
AU_KM, LD_KM = 149_597_870.7, 384_400.0


def safe_url(url) -> str | None:
    """Only plain http(s) links from external data ever reach the page."""
    if not isinstance(url, str) or len(url) > 600 or any(c <= " " for c in url):
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    return url if parts.scheme in ("http", "https") and parts.netloc else None


def _text(v, n=200) -> str:
    return str(v or "")[:n]


def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f and abs(f) != float("inf") else None


def _utc(stamp) -> str:
    t = datetime.fromisoformat(str(stamp).strip().replace("Z", "+00:00"))
    return iso(t if t.tzinfo else t.replace(tzinfo=timezone.utc))


def _need(rows):
    if not rows:
        raise ValueError("feed returned no usable rows")
    return rows


# ------------------------------------------------------------------ parsers
def _launch(r):
    pad = r.get("pad") or {}
    mission = r.get("mission") or {}
    vids = r.get("vid_urls") or mission.get("vid_urls") or []
    return {
        "name": _text(r.get("name")), "net_utc": _utc(r["net"]),
        "precision": _text((r.get("net_precision") or {}).get("name"), 30),
        "status": _text((r.get("status") or {}).get("abbrev"), 30),
        "provider": _text((r.get("launch_service_provider") or {}).get("name"), 80),
        "pad": _text(pad.get("name"), 80), "location": _text((pad.get("location") or {}).get("name"), 100),
        "orbit": _text((mission.get("orbit") or {}).get("abbrev"), 20),
        "description": _text(mission.get("description"), 400),
        "video": next((u for v in vids if (u := safe_url((v or {}).get("url")))), None),
    }


def parse_launches(upcoming, previous):
    return {"upcoming": _need([_launch(r) for r in upcoming["results"]]),
            "recent": [_launch(r) for r in previous["results"]]}


# Teaching material that the API files as news (NASA's aeronautics STEM pages: kites, baseballs).
NOT_NEWS = ("/aeronautics-stem/", "/stem-content/", "/learning-resources/", "beginners-guide")
NEWS_PER_SITE, NEWS_SHOWN = 6, 24


def parse_news(data):
    rows, per_site = [], {}
    for a in data["results"]:
        url = safe_url(a.get("url"))
        site = _text(a.get("news_site"), 60)
        if (url and any(k in url.lower() for k in NOT_NEWS)) or per_site.get(site, 0) >= NEWS_PER_SITE:
            continue
        per_site[site] = per_site.get(site, 0) + 1
        rows.append({"title": _text(a.get("title"), 240), "url": url, "site": site,
                     "published_utc": _utc(a["published_at"]), "summary": _text(a.get("summary"), 300)})
    return {"articles": _need(rows[:NEWS_SHOWN])}


def parse_people(data):
    return {"people": _need([
        {"name": _text(p.get("name"), 80), "country": _text(p.get("country"), 40), "agency": _text(p.get("agency"), 40),
         "role": _text(p.get("position"), 60), "craft": _text(p.get("spacecraft"), 60),
         "station": "ISS" if p.get("iss") else "Other",
         "launched_utc": iso(datetime.fromtimestamp(p["launched"], timezone.utc)) if p.get("launched") else None,
         "url": safe_url(p.get("url"))}
        for p in data["people"]])}


def parse_iss(d):
    lat, lon = float(d["latitude"]), float(d["longitude"])
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("implausible position")
    return {"lat": lat, "lon": lon, "alt_km": float(d["altitude"]), "speed_kmh": float(d["velocity"]),
            "visibility": _text(d.get("visibility"), 20),
            "time_utc": iso(datetime.fromtimestamp(d["timestamp"], timezone.utc))}


def parse_neo(d):
    rows = []
    for raw in d.get("data") or []:
        r = dict(zip(d["fields"], raw))
        h = _num(r.get("h"))
        # Diameter from absolute magnitude H for an assumed albedo of 0.14 (an estimate only).
        size = 1329 / 0.14 ** 0.5 * 10 ** (-h / 5) * 1000 if h is not None else None
        au = float(r["dist"])
        rows.append({"name": _text(r.get("fullname") or r.get("des"), 60).strip(),
                     "time_utc": iso(datetime.strptime(r["cd"], "%Y-%b-%d %H:%M").replace(tzinfo=timezone.utc)),
                     "dist_ld": au * AU_KM / LD_KM, "dist_km": au * AU_KM, "v_kms": _num(r.get("v_rel")),
                     "h": h, "size_m": size})
    return {"approaches": _need(rows)}


def _thin(rows, step_min):
    """First sample in each time bucket, oldest first."""
    out = {}
    for r in sorted(rows, key=lambda r: r[0]):
        t = datetime.fromisoformat(r[0].replace("Z", "+00:00"))
        out.setdefault(int(t.timestamp() // (step_min * 60)), r)
    return list(out.values())


def parse_solar(kp, wind, mag, xray):
    def active(rows, *keys):
        return _thin([[_utc(r["time_tag"]), *(_num(r.get(k)) for k in keys)]
                      for r in rows if r.get("active")], 5)

    return {
        "kp": _need([[_utc(r["time_tag"]), float(r["Kp"])] for r in kp if r.get("Kp") is not None]),
        "wind": _need(active(wind, "proton_speed", "proton_density")),
        "mag": _need(active(mag, "bt", "bz_gsm")),
        "xray": _need(_thin([[_utc(r["time_tag"]), f] for r in xray
                             if r.get("energy") == "0.1-0.8nm" and (f := _num(r.get("flux"))) and f > 0], 10)),
    }


def parse_dsn(text):
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise ValueError("unexpected XML declaration")
    station, links, dishes = "", [], 0
    for el in ET.fromstring(text):
        if el.tag == "station":
            station = _text(el.get("friendlyName"), 40)
        if el.tag != "dish":
            continue
        dishes += 1
        for target in el.findall("target"):
            craft = _text(target.get("name"), 20)
            if craft in ("", "DSN", "DSS", "TEST"):
                continue
            sig = {}
            for way in ("up", "down"):
                active = [s for s in el.findall(f"{way}Signal")
                          if s.get("active") == "true" and s.get("spacecraft") == craft]
                sig[way] = bool(active)
                sig[f"{way}_bps"] = max((_num(s.get("dataRate")) or 0 for s in active), default=0)
                sig[f"{way}_band"] = _text(active[0].get("band"), 4) if active else ""
            km, rtlt = _num(target.get("downlegRange")), _num(target.get("rtlt"))
            links.append({"station": station, "dish": _text(el.get("name"), 12), "spacecraft": craft,
                          "range_km": km if km and km > 0 else None, "rtlt_s": rtlt if rtlt and rtlt > 0 else None,
                          "elevation_deg": _num(el.get("elevationAngle")), "activity": _text(el.get("activity"), 80),
                          **sig})
    if not dishes:
        raise ValueError("no dishes in DSN data")
    return {"links": links, "dishes": dishes}


# ------------------------------------------------------------------ registry
# name: (source name, source page, cache TTL s, retry-after-failure s, [(url, "json"|"text")], parser)
FEEDS = {
    # Launch Library 2 allows about 15 anonymous requests an hour: 2 per refresh, at most hourly.
    "launches": ("Launch Library 2 (The Space Devs)", "https://thespacedevs.com/llapi", 3600, 900,
                 [(LL2 + "upcoming/?limit=20&hide_recent_previous=true", "json"),
                  (LL2 + "previous/?limit=20", "json")], parse_launches),
    "news": ("Spaceflight News API", "https://spaceflightnewsapi.net/", 900, 300,
             [("https://api.spaceflightnewsapi.net/v4/articles/?limit=100", "json")], parse_news),
    "people": ("People-in-space JSON (corquaid)", "https://github.com/corquaid/international-space-station-APIs",
               21600, 900, [("https://corquaid.github.io/international-space-station-APIs/JSON/people-in-space.json",
                             "json")], parse_people),
    "iss": ("Where the ISS at?", "https://wheretheiss.at/", 10, 30,
            [("https://api.wheretheiss.at/v1/satellites/25544", "json")], parse_iss),
    "neo": ("NASA/JPL Close Approach Data API", "https://ssd-api.jpl.nasa.gov/doc/cad.html", 21600, 600,
            [("https://ssd-api.jpl.nasa.gov/cad.api?dist-max=20LD&date-min=now&date-max=%2B60&fullname=true", "json")],
            parse_neo),
    "solar": ("NOAA Space Weather Prediction Center", "https://www.swpc.noaa.gov/", 600, 300,
              [(SWPC + "products/noaa-planetary-k-index.json", "json"), (SWPC + "json/rtsw/rtsw_wind_1m.json", "json"),
               (SWPC + "json/rtsw/rtsw_mag_1m.json", "json"), (SWPC + "json/goes/primary/xrays-3-day.json", "json")],
              parse_solar),
    "dsn": ("NASA Deep Space Network Now", "https://eyes.nasa.gov/dsn/dsn.html", 30, 60,
            [("https://eyes.nasa.gov/dsn/data/dsn.xml", "text")], parse_dsn),
}
# US government data, plus the MIT-licensed people list. Launch Library 2 and Spaceflight News API
# publish no licence that allows redistribution, so no copy of them is shipped.
SNAPSHOT_FEEDS = ("neo", "solar", "dsn", "people")
SNAPSHOT_DIR = DATA_PROCESSED / "feeds"
_locks = {name: threading.Lock() for name in FEEDS}


def cache_file(name: str) -> Path:
    return Path(os.environ.get("LUNA_LIVE_DIR") or PROJECT_ROOT / "data" / "live") / "feeds" / f"{name}.json"


def _load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(path: Path, entry: dict) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(entry))
        tmp.replace(path)
    except OSError:
        pass  # a read-only disk costs caching, not the response


def _fetch(http, url: str, kind: str):
    resp = http.get(url, timeout=TIMEOUT_S, headers={"User-Agent": USER_AGENT})
    if resp.status_code != 200:
        raise ValueError(f"HTTP {resp.status_code}")
    if len(resp.content) > MAX_BYTES:
        raise ValueError("response too large")
    return resp.json() if kind == "json" else resp.text


def get(name: str, session=None) -> dict:
    """One feed, refreshed if due. KeyError for an unknown name."""
    source, page, ttl, retry, urls, parse = FEEDS[name]
    offline = os.environ.get("LUNA_OFFLINE") == "1"
    with _locks[name]:
        entry = _load(cache_file(name))
        since_try = age_s(entry.get("last_attempt_utc"))
        due = since_try is None or since_try >= (retry if entry.get("error") else ttl)
        if due and not offline:
            entry["last_attempt_utc"] = iso(utcnow())
            try:
                data = parse(*(_fetch(session or requests, u, k) for u, k in urls))
                entry.update(data=data, retrieved_utc=iso(utcnow()), error=None)
            except Exception as exc:  # one broken feed must not affect the others
                entry["error"] = f"{type(exc).__name__}: {exc}"[:200]
            _save(cache_file(name), entry)
    error = entry.get("error")
    if "data" not in entry and name in SNAPSHOT_FEEDS:
        entry = _load(SNAPSHOT_DIR / f"{name}.json")
    if "data" not in entry:
        state = "unavailable"
    elif not offline and not error and age_s(entry["retrieved_utc"]) <= ttl + 60:
        state = "live"
    else:
        state = "stored"
    return {"name": name, "state": state, "source": {"name": source, "url": page}, "ttl_s": ttl,
            "retrieved_utc": entry.get("retrieved_utc"), "error": "offline mode" if offline else error,
            "data": entry.get("data")}


def write_snapshots() -> None:
    """Refresh the committed fallback copies:  PYTHONPATH=src python -m data_sources.livefeeds"""
    for name in SNAPSHOT_FEEDS:
        out = get(name)
        if out["state"] == "live":
            data = out["data"]
            if name == "solar":  # keep the committed file small
                data = {**data, **{k: data[k][::3] for k in ("wind", "mag", "xray")}}
            _save(SNAPSHOT_DIR / f"{name}.json", {"data": data, "retrieved_utc": out["retrieved_utc"]})
        print(name, out["state"], out["error"] or "")


if __name__ == "__main__":
    write_snapshots()
