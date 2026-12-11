"""Keep the CelesTrak cache current in the background while the dashboard runs.

The committed snapshot in data/raw/orbit is copied to data/live/orbit (not tracked by git) and
updated there. All request limits live in celestrak.fetch. After CelesTrak answers with an HTTP
error, automatic refreshing pauses until a person presses "Refresh catalogue" successfully,
as CelesTrak's usage policy asks.
"""
import json
import logging
import os
import shutil
import threading
from pathlib import Path

from common.paths import DATA_RAW, PROJECT_ROOT

from . import celestrak

log = logging.getLogger("luna-ops")
CHECK_S = 900
_stop = threading.Event()
state = {"enabled": False, "last_check_utc": None, "note": "automatic refresh is off"}


def _stamp(meta: Path) -> str:
    try:
        return json.loads(meta.read_text()).get("retrieved_utc") or ""
    except (OSError, ValueError):
        return ""


def seed(source: Path, live: Path) -> None:
    """Copy snapshot files that the live folder lacks, or that are newer in the snapshot."""
    live.mkdir(parents=True, exist_ok=True)
    for path in source.glob("*"):
        if path.name.startswith("_") or path.name.endswith(".meta.json") or not path.is_file():
            continue
        meta = source / f"{path.name}.meta.json"
        target, target_meta = live / path.name, live / meta.name
        if not target.exists() or _stamp(meta) > _stamp(target_meta):
            shutil.copy2(path, target)
            if meta.exists():
                shutil.copy2(meta, target_meta)


def check_once(refresh) -> str:
    state["last_check_utc"] = celestrak.iso(celestrak.utcnow())
    if (celestrak.raw_dir() / "_cooldown.json").exists():
        state["note"] = "paused after a CelesTrak HTTP error; use Refresh catalogue on the Earth page"
    else:
        try:
            result = refresh(force=False)
            state["note"] = ("could not update; showing the stored copy" if result["stale"]
                             else "catalogue is less than 24 h old")
        except Exception as exc:  # never let the thread die
            log.warning("automatic catalogue refresh failed: %r", exc)
            state["note"] = "could not update; showing the stored copy"
    return state["note"]


def start(refresh) -> None:
    if not os.environ.get("LUNA_ORBIT_RAW"):
        live = PROJECT_ROOT / "data" / "live" / "orbit"
        seed(DATA_RAW / "orbit", live)
        os.environ["LUNA_ORBIT_RAW"] = str(live)
    state.update(enabled=True, note="waiting for the first check")
    _stop.clear()

    def loop():
        if _stop.wait(5):  # let the dashboard load first
            return
        while True:
            check_once(refresh)
            if _stop.wait(CHECK_S):
                return

    threading.Thread(target=loop, name="catalogue-refresh", daemon=True).start()
