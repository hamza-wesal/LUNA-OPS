"""Moon phase computed locally with Skyfield and the DE421 ephemeris; no network."""
from datetime import timedelta
from functools import lru_cache

from skyfield import almanac
from skyfield.api import load

from terrain.sun import EPH

from .celestrak import iso, utcnow

NAMES = ["New Moon", "Waxing crescent", "First quarter", "Waxing gibbous",
         "Full Moon", "Waning gibbous", "Last quarter", "Waning crescent"]


@lru_cache(maxsize=1)
def _ephemeris():
    return load.timescale(), load(str(EPH / "de421.bsp"))


def moon(now=None) -> dict:
    now = now or utcnow()
    ts, eph = _ephemeris()
    t = ts.from_datetime(now)
    angle = almanac.moon_phase(eph, t).degrees
    earth = eph["earth"].at(t)

    days = ts.from_datetimes([now + timedelta(days=d) for d in range(-3, 43)])
    lit = almanac.fraction_illuminated(eph, "moon", days)
    dist = eph["earth"].at(days).observe(eph["moon"]).distance().km
    times, phases = almanac.find_discrete(t, ts.from_datetime(now + timedelta(days=31)), almanac.moon_phases(eph))
    return {
        "time_utc": iso(now), "phase_deg": float(angle), "phase_name": NAMES[int((angle + 22.5) // 45) % 8],
        "illuminated": float(almanac.fraction_illuminated(eph, "moon", t)),
        "distance_km": float(earth.observe(eph["moon"]).distance().km),
        "next": [{"name": almanac.MOON_PHASES[int(p)], "time_utc": iso(x.utc_datetime())}
                 for x, p in zip(times, phases)][:4],
        "series": [[iso(d.utc_datetime()), float(f), float(k)] for d, f, k in zip(days, lit, dist)],
    }
