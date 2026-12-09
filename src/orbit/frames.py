"""Time, frame and geodetic conversions.

TEME (SGP4 output) -> ECEF: one rotation about +Z by GMST (IAU 1982),
UT1 taken equal to UTC unless ``dut1_s`` is given, polar motion neglected.
Strictly the result is PEF; PEF and ITRF differ by polar motion (~10 m).
|UT1-UTC| < 0.9 s, i.e. < 0.5 km of Earth rotation at the equator.
ECEF velocity includes the transport term:  v_ecef = R v_teme - w x r_ecef.
"""
from datetime import datetime, timedelta, timezone

import numpy as np

from common.constants import F_EARTH, R_EARTH

E2 = F_EARTH * (2.0 - F_EARTH)
JD_J2000 = 2451545.0
_J2000 = datetime(2000, 1, 1, 12, tzinfo=timezone.utc)


def parse_utc(t=None) -> datetime:
    if t is None:
        return datetime.now(timezone.utc)
    if isinstance(t, datetime):
        dt = t
    else:
        dt = datetime.fromisoformat(str(t).strip().replace("Z", "+00:00"))
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def iso(dt: datetime, ms: bool = False) -> str:
    if ms:
        return f"{dt.year:04d}" + dt.strftime("-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"
    dt = dt + timedelta(microseconds=500000)
    return f"{dt.year:04d}" + dt.strftime("-%m-%dT%H:%M:%SZ")


def jd_pair(dt: datetime, offsets_s=0.0):
    """(jd, fr) arrays for dt + offsets, split to keep sub-millisecond precision."""
    days = (dt - _J2000).total_seconds() / 86400.0 + np.atleast_1d(
        np.asarray(offsets_s, dtype=float)) / 86400.0
    whole = np.floor(days)
    return JD_J2000 + whole, days - whole


def gmst_rad(jd, fr, dut1_s=0.0):
    """GMST (IAU 1982) angle and its rate [rad/s]."""
    t = ((np.asarray(jd) - JD_J2000) + np.asarray(fr) + dut1_s / 86400.0) / 36525.0
    c1 = 876600.0 * 3600.0 + 8640184.812866
    sec = 67310.54841 + c1 * t + 0.093104 * t * t - 6.2e-6 * t ** 3
    rate = (c1 + 2 * 0.093104 * t - 3 * 6.2e-6 * t * t) / (36525.0 * 86400.0)
    to_rad = 2.0 * np.pi / 86400.0
    return np.mod(sec * to_rad, 2.0 * np.pi), rate * to_rad


def teme_to_ecef(r, v, jd, fr, dut1_s=0.0):
    """r, v (..., 3) km, km/s; jd/fr broadcastable to r[..., 0]."""
    th, w = gmst_rad(jd, fr, dut1_s)
    c, s = np.cos(th), np.sin(th)
    r = np.asarray(r, dtype=float)
    x, y, z = r[..., 0], r[..., 1], r[..., 2]
    xe, ye = c * x + s * y, -s * x + c * y
    r_e = np.stack(np.broadcast_arrays(xe, ye, z), axis=-1)
    if v is None:
        return r_e, None
    v = np.asarray(v, dtype=float)
    vx, vy, vz = v[..., 0], v[..., 1], v[..., 2]
    v_e = np.stack(np.broadcast_arrays(c * vx + s * vy + w * ye,
                                       -s * vx + c * vy - w * xe, vz), axis=-1)
    return r_e, v_e


def ecef_to_geodetic(r):
    """WGS-84 latitude [deg], longitude [deg, -180..180], height [km]."""
    r = np.asarray(r, dtype=float)
    x, y, z = r[..., 0], r[..., 1], r[..., 2]
    p = np.hypot(x, y)
    lat = np.arctan2(z, p * (1.0 - E2))
    for _ in range(6):
        sl = np.sin(lat)
        n = R_EARTH / np.sqrt(1.0 - E2 * sl * sl)
        lat = np.arctan2(z + E2 * n * sl, p)
    sl = np.sin(lat)
    h = p * np.cos(lat) + z * sl - R_EARTH * np.sqrt(1.0 - E2 * sl * sl)
    return np.degrees(lat), np.degrees(np.arctan2(y, x)), h


def geodetic_to_ecef(lat_deg, lon_deg, alt_km=0.0):
    lat, lon = np.radians(lat_deg), np.radians(lon_deg)
    n = R_EARTH / np.sqrt(1.0 - E2 * np.sin(lat) ** 2)
    return np.stack(np.broadcast_arrays((n + alt_km) * np.cos(lat) * np.cos(lon),
                                        (n + alt_km) * np.cos(lat) * np.sin(lon),
                                        (n * (1.0 - E2) + alt_km) * np.sin(lat)), axis=-1)


def look_angles(lat_deg, lon_deg, alt_km, r_ecef, v_ecef=None):
    """Topocentric (el_deg, az_deg clockwise from north, range_km, range_rate_kms|None).

    No refraction. Range rate is positive when the satellite is receding.
    """
    lat, lon = np.radians(lat_deg), np.radians(lon_deg)
    d = np.asarray(r_ecef, dtype=float) - geodetic_to_ecef(lat_deg, lon_deg, alt_km)
    east = np.array([-np.sin(lon), np.cos(lon), 0.0])
    north = np.array([-np.sin(lat) * np.cos(lon), -np.sin(lat) * np.sin(lon), np.cos(lat)])
    up = np.array([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)])
    rng = np.linalg.norm(d, axis=-1)
    el = np.degrees(np.arcsin(np.clip(d @ up / rng, -1.0, 1.0)))
    az = np.mod(np.degrees(np.arctan2(d @ east, d @ north)), 360.0)
    rate = None if v_ecef is None else np.sum(d * v_ecef, axis=-1) / rng
    return el, az, rng, rate


def doppler_hz(freq_hz, range_rate_kms):
    """First-order Doppler shift of a received carrier: df = -f * vr / c."""
    from common.constants import C_KM_S
    return -freq_hz * np.asarray(range_rate_kms) / C_KM_S
