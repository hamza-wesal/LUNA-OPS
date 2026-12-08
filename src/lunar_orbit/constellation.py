"""Moon-centred Keplerian relay constellation (two-body, optional secular J2).

NOT SGP4: SGP4 is an Earth-orbit mean-element model and has no meaning at the Moon.
Elements are referred to the lunar equator at t_s = 0 (configs "surface_epoch_utc"),
where the inertial frame coincides with MCMF (see common/lunar_frame.py).

Not modelled: Earth third-body (tide) perturbation, solar gravity and radiation
pressure, and the non-J2 lunar gravity field (C22, mascons). For high elliptical
lunar orbits these (mostly the Earth tide) drive eccentricity/argument-of-periapsis
drift, so results are only indicative over a few days.
"""
import numpy as np

from common.constants import MU_MOON, R_MOON
from common.lunar_frame import enu_basis, inertial_to_mcmf, latlon_to_mcmf

J2_MOON = 2.033e-4     # unnormalised, GRAIL-class value
J2_REF_RADIUS = 1738.0  # km


def solve_kepler(M, e, tol=1e-12, max_iter=60):
    """Eccentric anomaly E from M = E - e sin E (vectorised Newton), 0 <= e < 1."""
    M = np.mod(np.asarray(M, dtype=float), 2 * np.pi)
    e = np.asarray(e, dtype=float)
    E = np.where(e < 0.8, M + e * np.sin(M), np.full(np.broadcast(M, e).shape, np.pi))
    for _ in range(max_iter):
        d = (E - e * np.sin(E) - M) / (1.0 - e * np.cos(E))
        E = E - d
        if np.max(np.abs(d), initial=0.0) < tol:
            break
    return E


class Constellation:
    """config follows configs/mission.json["constellation"]; optional key "j2": bool."""

    def __init__(self, config: dict):
        sats = config.get("satellites") if isinstance(config, dict) else None
        if not sats:
            raise ValueError("constellation config needs a non-empty 'satellites' list")
        self.config = config
        self.j2 = bool(config.get("j2", False))
        self.mask_deg = float(config.get("mask_deg", 10.0))
        self.ids = [str(s.get("id", f"LR-{k + 1}")) for k, s in enumerate(sats)]
        if len(set(self.ids)) != len(self.ids):
            raise ValueError("satellite ids must be unique")

        def col(key, default=None):
            out = []
            for s in sats:
                v = s.get(key, default)
                if v is None or not np.isfinite(float(v)):
                    raise ValueError(f"satellite field '{key}' missing or not finite")
                out.append(float(v))
            return np.array(out)

        hp, ha = col("alt_peri_km"), col("alt_apo_km")
        if np.any(hp <= 0) or np.any(ha < hp):
            raise ValueError("need 0 < alt_peri_km <= alt_apo_km")
        rp, ra = R_MOON + hp, R_MOON + ha
        self.a = 0.5 * (rp + ra)
        self.e = (ra - rp) / (ra + rp)
        self.inc = np.radians(col("inc_deg", 90.0))
        self.raan0 = np.radians(col("raan_deg", 0.0))
        self.argp0 = np.radians(col("argp_deg", 0.0))
        self.M0 = np.radians(col("mean_anomaly_deg", 0.0))
        self.n = np.sqrt(MU_MOON / self.a ** 3)
        self.periods_s = [float(v) for v in 2 * np.pi / self.n]

        # first-order secular J2 rates (rad/s); zero when disabled
        k = 1.5 * J2_MOON * (J2_REF_RADIUS / (self.a * (1 - self.e ** 2))) ** 2 * self.n
        k = k if self.j2 else 0.0 * k
        self.raan_dot = -k * np.cos(self.inc)
        self.argp_dot = k * (2.0 - 2.5 * np.sin(self.inc) ** 2)
        self.M_dot = self.n + k * np.sqrt(1 - self.e ** 2) * (1.0 - 1.5 * np.sin(self.inc) ** 2)

    def positions_inertial(self, t_s):
        """(n_t, n_sat, 3) km in the Moon-centred inertial frame."""
        t = np.atleast_1d(np.asarray(t_s, dtype=float))[:, None]
        E = solve_kepler(self.M0 + self.M_dot * t, self.e)
        xp = self.a * (np.cos(E) - self.e)
        yp = self.a * np.sqrt(1 - self.e ** 2) * np.sin(E)
        O = self.raan0 + self.raan_dot * t
        w = self.argp0 + self.argp_dot * t
        cO, sO, cw, sw = np.cos(O), np.sin(O), np.cos(w), np.sin(w)
        ci, si = np.cos(self.inc), np.sin(self.inc)
        x = (cO * cw - sO * sw * ci) * xp + (-cO * sw - sO * cw * ci) * yp
        y = (sO * cw + cO * sw * ci) * xp + (-sO * sw + cO * cw * ci) * yp
        z = (sw * si) * xp + (cw * si) * yp
        return np.stack([x, y, z], axis=-1)

    def positions_mcmf(self, t_s: np.ndarray) -> np.ndarray:
        """(n_t, n_sat, 3) km in MCMF."""
        t = np.atleast_1d(np.asarray(t_s, dtype=float))
        return inertial_to_mcmf(self.positions_inertial(t), t[:, None])


def look_angles(site_lat, site_lon, sat_xyz_mcmf, site_alt_km=0.0):
    """(el_deg, az_deg, range_km) from a surface site; az clockwise from north.

    Spherical Moon: no terrain masking (terrain horizon is not considered here).
    """
    site = latlon_to_mcmf(site_lat, site_lon, site_alt_km)
    enu = (np.asarray(sat_xyz_mcmf, dtype=float) - site) @ enu_basis(site_lat, site_lon).T
    e, n, u = enu[..., 0], enu[..., 1], enu[..., 2]
    horiz = np.hypot(e, n)
    return (np.degrees(np.arctan2(u, horiz)),
            np.mod(np.degrees(np.arctan2(e, n)), 360.0),
            np.hypot(horiz, u))
