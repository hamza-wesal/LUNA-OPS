"""Download any missing public inputs. Existing files are left untouched.

With --runtime, the large raw DEMs are skipped when the processed terrain grid already exists.
Terrain and ephemeris files are listed in configs/data_manifest.json and verified by SHA-256.
The orbital catalogue is fetched by the orbit service, which enforces CelesTrak's refresh cadence.
"""
import hashlib
import json
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from common.paths import CONFIGS, DATA_PROCESSED, DATA_RAW, PROJECT_ROOT  # noqa: E402


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main() -> int:
    problems = 0
    skip_dem = "--runtime" in sys.argv and (DATA_PROCESSED / "rover" / "terrain_site01_50m.npz").exists()
    for item in json.loads((CONFIGS / "data_manifest.json").read_text(encoding="utf-8")):
        if skip_dem and "/ephem/" not in item["file"]:
            continue
        path = (PROJECT_ROOT / item["file"]).resolve()
        if PROJECT_ROOT not in path.parents:
            raise SystemExit(f"manifest path escapes the project: {item['file']}")
        if not path.exists():
            print(f"downloading {item['url']} ({item['bytes'] / 1e6:.1f} MB)")
            path.parent.mkdir(parents=True, exist_ok=True)
            part = path.with_suffix(path.suffix + ".part")
            with requests.get(item["url"], stream=True, timeout=120) as r:
                r.raise_for_status()
                with part.open("wb") as fh:
                    for chunk in r.iter_content(1 << 20):
                        fh.write(chunk)
            part.replace(path)
        ok = sha256(path) == item["sha256"]
        problems += not ok
        print(f"{'ok  ' if ok else 'HASH MISMATCH'} {item['file']}")
    if not (DATA_RAW / "orbit" / "active.csv").exists():
        from orbit.service import refresh
        status = refresh()
        print(f"orbital catalogue: {status['count']} objects")
    else:
        print("ok   orbital catalogue cache present (refresh from the dashboard when wanted)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
