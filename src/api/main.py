"""LUNA-OPS local API. Thin wrappers over the domain services (docs/interfaces.md).

Binds to localhost only; services are imported lazily so one failing subsystem
does not take down the rest of the dashboard.
"""
from __future__ import annotations

import importlib
import json
import re
import logging
import os
import threading
from contextlib import contextmanager
from functools import lru_cache
from typing import Any

from fastapi import Body, FastAPI, Header, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from common.paths import CONFIGS, OUTPUTS, PROJECT_ROOT

log = logging.getLogger("luna-ops")
app = FastAPI(title="LUNA-OPS", version="1.0.0", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
app.add_middleware(GZipMiddleware, minimum_size=2000, compresslevel=5)

MAX_BODY_BYTES = 256 * 1024
HEAVY_WAIT_S = 90.0
HEAVY_QUEUE = 12


class _Gate:
    """One computation at a time, with a bounded queue and wait, so that slow requests cannot
    tie up every worker thread (which would also stall the cheap endpoints)."""

    def __init__(self):
        self.lock = threading.Lock()
        self.slots = threading.BoundedSemaphore(HEAVY_QUEUE)

    @contextmanager
    def __call__(self):
        if not self.slots.acquire(blocking=False):
            raise HTTPException(503, "server busy: too many computations queued; retry shortly")
        try:
            if not self.lock.acquire(timeout=HEAVY_WAIT_S):
                raise HTTPException(503, "server busy: an earlier computation is still running")
            try:
                yield
            finally:
                self.lock.release()
        finally:
            self.slots.release()


_heavy = _Gate()   # one heavy computation at a time (4 GB laptop)
_screen = _Gate()  # conjunction screens can take half a minute; they queue separately
_refresh_lock = threading.Lock()  # network refresh must not block the dashboard


def _too_deep(body: bytes, limit: int = 32) -> bool:
    depth = 0
    for ch in re.sub(rb'"(?:[^"\\]|\\.)*"', b"", body):  # brackets inside strings do not count
        if ch in b"[{":
            depth += 1
            if depth > limit:
                return True
        elif ch in b"]}":
            depth -= 1
    return False


class _BodyLimit:
    """Refuse oversized request bodies, with or without a Content-Length header."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD"):
            return await self.inner(scope, receive, send)
        chunks, size, more = [], 0, True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return None
            chunks.append(message.get("body", b""))
            size += len(chunks[-1])
            more = message.get("more_body", False)
            if size > MAX_BODY_BYTES:
                return await JSONResponse({"detail": "request body too large"}, 413)(scope, receive, send)
        body, sent = b"".join(chunks), False
        if _too_deep(body):  # parser recursion limits differ between Python versions
            return await JSONResponse({"detail": "request body is nested too deeply"}, 400)(scope, receive, send)

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}

        return await self.inner(scope, replay, send)


app.add_middleware(_BodyLimit)


@app.on_event("startup")
def _start_live_updates():
    # Only the launcher turns this on, so tests and scripts never touch the network by themselves.
    if os.environ.get("LUNA_LIVE") == "1" and os.environ.get("LUNA_OFFLINE") != "1":
        svc("data_sources.autorefresh").start(svc("orbit.service").refresh)


@app.exception_handler(RequestValidationError)
def _invalid_request(_request, exc):
    # The default handler echoes the input, which crashes (500) on NaN or lone surrogates.
    detail = [{"loc": [str(p)[:60].encode("ascii", "replace").decode() for p in e["loc"]], "msg": e["msg"]}
              for e in exc.errors()[:10]]
    return JSONResponse({"detail": detail}, 422)


def _utc_arg(value: str | None) -> str | None:
    """Reject timestamps outside 2000-2050 UTC: SGP4 on current elements is meaningless there,
    and its deep-space integrator takes many seconds to step that far."""
    if value is None:
        return None
    from datetime import datetime, timezone
    try:
        t = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        year = (t if t.tzinfo is None else t.astimezone(timezone.utc)).year
    except (ValueError, OverflowError) as exc:
        raise HTTPException(400, f"invalid UTC timestamp: {value[:40]!r}") from exc
    if not 2000 <= year <= 2050:
        raise HTTPException(400, "timestamp must be between 2000 and 2050")
    return value


def svc(name: str):
    try:
        return importlib.import_module(name)
    except Exception as exc:  # surfaced to the UI instead of crashing the app
        log.exception("import %s failed", name)
        raise HTTPException(503, f"subsystem '{name}' unavailable: {exc}") from exc


def run(fn, *args, **kwargs) -> Any:
    try:
        return fn(*args, **kwargs)
    except HTTPException:
        raise
    except KeyError as exc:
        raise HTTPException(404, f"not found: {exc}") from exc
    except (ValueError, TypeError) as exc:
        raise HTTPException(400, str(exc)[:300].encode("utf-8", "replace").decode()) from exc
    except (ArithmeticError, RecursionError) as exc:
        log.warning("numerical failure in %s: %r", getattr(fn, "__name__", fn), exc)
        raise HTTPException(400, "these inputs cannot be computed (numerical failure)") from exc
    except Exception as exc:
        log.exception("%s failed", getattr(fn, "__name__", fn))
        raise HTTPException(500, "internal error; see logs/server.log") from exc


def scenario() -> dict:
    return json.loads((CONFIGS / "mission.json").read_text())


@app.get("/api/config")
def config():
    return scenario()


# ---------------------------------------------------------------- Earth orbit
@app.get("/api/orbit/status")
def orbit_status():
    return {**run(svc("orbit.service").catalog_status), "auto_refresh": svc("data_sources.autorefresh").state}


# ---------------------------------------------------------------- Live space weather
@app.get("/api/spaceweather")
def spaceweather():
    return run(svc("data_sources.swpc").conditions)


@app.post("/api/orbit/refresh")
def orbit_refresh(x_luna_ops: str | None = Header(None)):
    # A custom header forces a CORS preflight, so other websites cannot trigger downloads.
    if x_luna_ops != "1":
        raise HTTPException(403, "missing X-LUNA-OPS header")
    if not _refresh_lock.acquire(blocking=False):
        raise HTTPException(409, "a refresh is already running")
    try:
        return run(svc("orbit.service").refresh, force=True)
    finally:
        _refresh_lock.release()


@app.get("/api/orbit/objects")
def orbit_objects():
    return run(svc("orbit.service").objects_table)


@app.get("/api/orbit/positions")
def orbit_positions(t: str | None = None):
    return run(svc("orbit.service").positions, _utc_arg(t))


@app.get("/api/orbit/object/{cat_id}")
def orbit_object(cat_id: str, t: str | None = None):
    return run(svc("orbit.service").object_detail, cat_id, _utc_arg(t))


@app.get("/api/orbit/track/{cat_id}")
def orbit_track(cat_id: str, t: str | None = None,
                minutes: float | None = Query(None, gt=0, le=2880),
                step_s: float = Query(30, ge=5, le=600)):
    return run(svc("orbit.service").ground_track, cat_id, _utc_arg(t), minutes, step_s)


def _station(lat: float, lon: float, alt_m: float) -> dict:
    return {"lat": lat, "lon": lon, "alt_m": alt_m}


@app.get("/api/orbit/passes/{cat_id}")
def orbit_passes(cat_id: str, lat: float = Query(..., ge=-90, le=90), lon: float = Query(..., ge=-180, le=180),
                 alt_m: float = Query(0, ge=-500, le=10000), t: str | None = None, hours: float = Query(24, gt=0, le=72),
                 mask: float = Query(10, ge=0, le=80)):
    return run(svc("orbit.service").passes, cat_id, _station(lat, lon, alt_m), _utc_arg(t), hours, mask)


@app.get("/api/orbit/profile/{cat_id}")
def orbit_profile(cat_id: str, start: str, end: str, lat: float = Query(..., ge=-90, le=90),
                  lon: float = Query(..., ge=-180, le=180),
                  alt_m: float = Query(0, ge=-500, le=10000), freq_hz: float | None = Query(None, gt=0, le=3e11)):
    start, end = _utc_arg(start), _utc_arg(end)
    parse = svc("orbit.frames").parse_utc
    if not 0 <= (run(parse, end) - run(parse, start)).total_seconds() <= 7 * 86400:
        raise HTTPException(400, "end must be after start, by at most 7 days")
    return run(svc("orbit.service").pass_profile, cat_id, _station(lat, lon, alt_m), start, end, freq_hz)


@lru_cache(maxsize=1)
def _analytics(stamp: tuple):
    return svc("orbit.service").population_analytics()


@app.get("/api/orbit/analytics")
def orbit_analytics():
    run(svc("orbit.service").catalog_status)
    stamp = tuple(sorted((p.name, p.stat().st_mtime_ns) for p in svc("data_sources.celestrak").raw_dir().glob("*.csv")))
    return run(_analytics, stamp)


@app.get("/api/orbit/parking")
def orbit_parking(alt_km: float = Query(..., ge=120, le=50000), inc_deg: float = Query(..., ge=0, le=180),
                  raan_deg: float = Query(0, ge=0, le=360), ecc: float = Query(0, ge=0, le=0.5)):
    # alt_km is the altitude of the semi-major axis: perigee = (R + alt)(1 - e) - R
    r_earth = svc("common.constants").R_EARTH
    if (r_earth + alt_km) * (1 - ecc) - r_earth < 120 - 1e-6:
        raise HTTPException(400, "perigee would be below 120 km")
    return run(svc("orbit.service").parking_orbit_report, alt_km, inc_deg, raan_deg, ecc)


@app.get("/api/traffic/socrates")
def traffic_socrates():
    return run(svc("space_traffic.service").socrates, upcoming_only=True)


@app.get("/api/traffic/screen")
def traffic_screen(group: str = Query("stations", max_length=60, pattern=r"^[\w\-]+$"),
                   hours: float = Query(24, gt=0, le=48), threshold_km: float = Query(10, gt=0, le=100),
                   max_objects: int = Query(300, ge=2, le=600)):
    with _screen():
        return run(svc("space_traffic.service").screen, group, hours, threshold_km, max_objects)


# ---------------------------------------------------------------- Rocket & transfer
@app.get("/api/rocket/default")
def rocket_default():
    return run(svc("rocket.service").default_vehicle)


def _check_vehicle(vehicle: dict | None) -> None:
    if vehicle is None:
        return
    if not isinstance(vehicle, dict):
        raise HTTPException(400, "vehicle must be an object")
    stages = vehicle.get("stages")
    if not isinstance(stages, list) or not 1 <= len(stages) <= 5 or not all(isinstance(s, dict) for s in stages):
        raise HTTPException(400, "vehicle.stages must be a list of 1-5 stages")


@app.post("/api/rocket/simulate")
def rocket_simulate(body: dict = Body(default={})):
    vehicle = body.get("vehicle")
    _check_vehicle(vehicle)
    target = body.get("target_alt_km", 200)
    if not isinstance(target, (int, float)) or not 160 <= target <= 1000:
        raise HTTPException(400, "target_alt_km must be between 160 and 1000")
    with _heavy():
        return run(svc("rocket.service").simulate, vehicle, target)


@app.get("/api/transfer")
def transfer(parking_alt_km: float = Query(200, ge=160, le=2000), dv_offset_ms: float = Query(0, ge=-200, le=500),
             perilune_alt_km: float = Query(100, ge=10, le=10000),
             remaining_dv_ms: float | None = Query(None, ge=0, le=30000),
             payload_kg: float = Query(4000, ge=0, le=1e6)):
    with _heavy():
        result = run(svc("mission.transfer").translunar, parking_alt_km, dv_offset_ms, perilune_alt_km)
    result = dict(result)
    result["ledger"] = run(svc("mission.budget").build_ledger, remaining_dv_ms, result, payload_kg)
    return result


# ---------------------------------------------------------------- Lunar relays
def _check_constellation(cfg: dict | None) -> None:
    if cfg is None:
        return
    if not isinstance(cfg, dict):
        raise HTTPException(400, "constellation must be an object")
    sats = cfg.get("satellites")
    if not isinstance(sats, list) or not 1 <= len(sats) <= 24:
        raise HTTPException(400, "constellation.satellites must be a list of 1-24 satellites")


def _num(body: dict, key: str, default: float, lo: float, hi: float) -> float:
    value = body.get(key, default)
    if not isinstance(value, (int, float)) or not lo <= value <= hi:
        raise HTTPException(400, f"{key} must be between {lo} and {hi}")
    return value


@app.post("/api/lunar/propagate")
def lunar_propagate(body: dict = Body(default={})):
    cfg = body.get("config")
    _check_constellation(cfg)
    duration, step = _num(body, "duration_h", 24, 1, 168), _num(body, "step_s", 300, 30, 3600)
    with _heavy():
        return run(svc("lunar_orbit.service").propagate, cfg, duration, step)


@app.post("/api/lunar/coverage")
def lunar_coverage(body: dict = Body(default={})):
    cfg, site = body.get("config"), body.get("site")
    _check_constellation(cfg)
    if site is not None:
        if not isinstance(site, dict) or not all(isinstance(site.get(k), (int, float)) for k in ("lat", "lon")) \
                or not -90 <= site["lat"] <= 90 or not -180 <= site["lon"] <= 360:
            raise HTTPException(400, "site must be {lat in [-90,90], lon in [-180,360]}")
    duration, step = _num(body, "duration_h", 72, 1, 240), _num(body, "step_s", 300, 60, 3600)
    with _heavy():
        return run(svc("lunar_orbit.service").coverage, cfg, site, duration, step)


# ---------------------------------------------------------------- Terrain & rover
@app.get("/api/terrain/meta")
def terrain_meta():
    return run(svc("terrain.service").terrain_meta)


@lru_cache(maxsize=4)
def _terrain_grid(size: int, constellation_json: str):
    return svc("terrain.service").terrain_grid(size, json.loads(constellation_json))


@app.get("/api/terrain/grid")
def terrain_grid(size: int = Query(256, ge=64, le=400)):
    with _heavy():
        return run(_terrain_grid, size, json.dumps(scenario()["constellation"]))


@app.get("/api/rover/default")
def rover_default():
    return run(svc("rover.service").default_rover)


@lru_cache(maxsize=8)
def _plan(request_json: str, constellation_json: str):
    return svc("rover.service").plan(json.loads(request_json), json.loads(constellation_json))


@app.post("/api/rover/plan")
def rover_plan(body: dict = Body(default={})):
    constellation = body.get("constellation") or scenario()["constellation"]
    _check_constellation(constellation)
    request = body.get("request")
    if request is not None and not isinstance(request, dict):
        raise HTTPException(400, "request must be an object")
    args = run(lambda: (json.dumps(request, sort_keys=True), json.dumps(constellation, sort_keys=True)))
    with _heavy():
        return run(_plan, *args)


# ---------------------------------------------------------------- Integrated mission
@lru_cache(maxsize=2)
def _mission(scenario_json: str):
    sc = json.loads(scenario_json)
    rocket = svc("rocket.service")
    vehicle = rocket.default_vehicle()
    alt = sc["parking_orbit"]["alt_km"]
    ascent = rocket.simulate(vehicle, alt)
    transfer_result = svc("mission.transfer").translunar(
        alt, vehicle_remaining_dv_ms=ascent.get("dv", {}).get("remaining_ms"))
    coverage = svc("lunar_orbit.service").coverage(sc["constellation"], None, sc["surface_duration_h"], 300)
    rover_summary, rover_error = None, None
    try:
        plan = _plan(json.dumps(None), json.dumps(sc["constellation"], sort_keys=True))
        full = next(s for s in plan["strategies"] if s["key"] == "full")
        if full["found"]:
            m = full["metrics"]
            rover_summary = {"strategy": full["label"], "events": full["events"],
                             **{k: m[k] for k in ("length_m", "time_h", "comm_pct", "feasible")},
                             "energy_wh": m["energy_net_wh"]}
    except Exception as exc:  # mission view still works without the rover
        log.exception("rover phase unavailable")
        rover_error = str(exc)
    timeline = svc("mission.timeline").build_timeline(ascent, transfer_result, coverage, rover_summary)
    return {
        "scenario": sc,
        "timeline": timeline,
        "summary": {
            "orbit": ascent["orbit"], "payload_kg": ascent["payload_kg"],
            "dv_tli_ms": transfer_result["dv_tli_ms"], "tof_h": transfer_result["tof_h"],
            "reaches_moon": transfer_result["reaches_moon"], "arrival": transfer_result["arrival"],
            "ledger": svc("mission.budget").build_ledger(
                ascent.get("dv", {}).get("remaining_ms"), transfer_result, ascent["payload_kg"], sc["lander"]),
            "relay_availability_pct": coverage["availability_pct"],
            "relay_longest_gap_s": coverage["longest_gap_s"], "handovers": len(coverage["handovers"]),
            "rover": rover_summary, "rover_error": rover_error,
        },
    }


@app.get("/api/mission")
def mission():
    with _heavy():
        return run(_mission, json.dumps(scenario(), sort_keys=True))


# ---------------------------------------------------------------- Experiments
@app.get("/api/experiments")
def experiments():
    domains = []
    for name in ("orbit", "mission", "rover"):
        folder = OUTPUTS / name
        files = sorted(p for p in folder.rglob("*") if p.is_file()) if folder.exists() else []
        summary = folder / "SUMMARY.md"
        domains.append({
            "domain": name,
            "summary_md": summary.read_text() if summary.exists() else None,
            "figures": [f"/outputs/{p.relative_to(OUTPUTS)}" for p in files if p.suffix == ".png"],
            "data": [f"/outputs/{p.relative_to(OUTPUTS)}" for p in files if p.suffix in (".csv", ".json")],
        })
    return {"domains": domains, "reproduce": "./scripts/run_experiments.sh"}


from src.api import atlas, feeds  # noqa: E402

app.include_router(atlas.router)
app.include_router(feeds.router)

app.mount("/outputs", StaticFiles(directory=str(OUTPUTS)), name="outputs")

_DIST = PROJECT_ROOT / "frontend" / "dist"
if _DIST.exists():
    app.mount("/", StaticFiles(directory=str(_DIST), html=True), name="ui")
else:
    @app.get("/")
    def no_ui():
        return JSONResponse({"detail": "UI not built: run ./scripts/setup.sh"}, status_code=503)
