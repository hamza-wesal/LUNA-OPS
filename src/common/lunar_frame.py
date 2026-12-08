"""The single lunar frame convention used by lunar_orbit, terrain and rover.

MCMF = Moon-centred Moon-fixed, spherical Moon of radius R_MOON:
  +Z north pole, +X toward (lat 0, lon 0), lon east-positive.
Libration and the 1.54 deg equator/ecliptic tilt are ignored for relay geometry.
South polar stereographic (LOLA polar products, true scale at pole), metres:
  rho = 2R tan(pi/4 + lat/2);  x = rho sin(lon);  y = rho cos(lon)
Mission time t_s = seconds since configs/mission.json "surface_epoch_utc".
At t_s = 0 the inertial frame used for orbit propagation coincides with MCMF.
"""
import numpy as np

from .constants import OMEGA_MOON, R_MOON


def latlon_to_mcmf(lat_deg, lon_deg, alt_km=0.0):
    lat, lon = np.radians(lat_deg), np.radians(lon_deg)
    r = R_MOON + np.asarray(alt_km, dtype=float)
    return np.stack(np.broadcast_arrays(r * np.cos(lat) * np.cos(lon),
                                        r * np.cos(lat) * np.sin(lon),
                                        r * np.sin(lat)), axis=-1)


def mcmf_to_latlon(xyz_km):
    x, y, z = np.moveaxis(np.asarray(xyz_km, dtype=float), -1, 0)
    r = np.sqrt(x * x + y * y + z * z)
    return np.degrees(np.arcsin(z / r)), np.degrees(np.arctan2(y, x)), r - R_MOON


def inertial_to_mcmf(xyz_km, t_s):
    """xyz (..., 3) inertial; t_s broadcastable to xyz[..., 0]."""
    th = OMEGA_MOON * np.asarray(t_s, dtype=float)
    x, y, z = np.moveaxis(np.asarray(xyz_km, dtype=float), -1, 0)
    c, s = np.cos(th), np.sin(th)
    return np.stack(np.broadcast_arrays(c * x + s * y, -s * x + c * y, z), axis=-1)


def latlon_to_stereo_south(lat_deg, lon_deg):
    lat, lon = np.radians(lat_deg), np.radians(lon_deg)
    rho = 2.0 * R_MOON * 1000.0 * np.tan(np.pi / 4 + lat / 2)
    return rho * np.sin(lon), rho * np.cos(lon)


def stereo_south_to_latlon(x_m, y_m):
    rho = np.hypot(x_m, y_m)
    lat = 2.0 * np.arctan(rho / (2.0 * R_MOON * 1000.0)) - np.pi / 2
    return np.degrees(lat), np.degrees(np.arctan2(x_m, y_m))


def enu_basis(lat_deg, lon_deg):
    """Rows are east, north, up unit vectors in MCMF."""
    lat, lon = np.radians(lat_deg), np.radians(lon_deg)
    return np.array([[-np.sin(lon), np.cos(lon), 0.0],
                     [-np.sin(lat) * np.cos(lon), -np.sin(lat) * np.sin(lon), np.cos(lat)],
                     [np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)]])
