"""Live Space Feed endpoints: one per feed, so a slow or broken source only affects its own panel."""
import logging

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api/feeds")
log = logging.getLogger("luna-ops")


@router.get("/moon")
def moon():
    try:
        from data_sources.moonphase import moon as compute
        return {"name": "moon", "state": "live", "retrieved_utc": None, "error": None, "data": compute(),
                "source": {"name": "Computed locally: Skyfield + JPL DE421", "url": "https://rhodesmill.org/skyfield/"}}
    except Exception as exc:
        log.exception("moon phase failed")
        raise HTTPException(503, "moon phase unavailable: is the DE421 ephemeris installed?") from exc


@router.get("/{name}")
def feed(name: str):
    from data_sources import livefeeds
    if name not in livefeeds.FEEDS:
        raise HTTPException(404, "unknown feed")
    return livefeeds.get(name)
