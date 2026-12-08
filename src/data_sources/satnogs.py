"""Optional SatNOGS DB transmitter metadata (community dataset, https://db.satnogs.org).

Cached forever once fetched; frequencies are only ever reported as listed there.
"""
import json

import requests

from .celestrak import USER_AGENT, iso, raw_dir, utcnow

URL = "https://db.satnogs.org/api/transmitters/?format=json&satellite__norad_cat_id={}"


def transmitters(cat_id: str, allow_download: bool = False) -> dict:
    cat_id = str(int(cat_id))
    path = raw_dir() / f"satnogs_{cat_id}.json"
    if path.exists():
        return json.loads(path.read_text())
    empty = {"url": URL.format(cat_id), "retrieved_utc": None, "transmitters": []}
    if not allow_download:
        return empty
    try:
        resp = requests.get(URL.format(cat_id), timeout=30, headers={"User-Agent": USER_AGENT})
        resp.raise_for_status()
        rows = resp.json()
    except (requests.RequestException, ValueError):
        return empty
    out = dict(empty, retrieved_utc=iso(utcnow()), transmitters=[
        {k: r.get(k) for k in ("description", "downlink_low", "mode", "status", "alive", "updated")}
        for r in rows])
    path.write_text(json.dumps(out, indent=1))
    return out
