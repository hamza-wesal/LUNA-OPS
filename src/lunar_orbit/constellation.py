"""Moon-centred relay constellation. NOT SGP4 (an Earth-orbit mean-element model).

Config keys (all optional, defaults first):
  "model": "kepler" (two-body, optional secular J2) | "perturbed" (Earth third body,
           J2, C22, DE421 orientation; see perturbed.py)
  "reference_plane": "equator" | "earth_orbit" (plane the elements are referred to)

The elliptical "frozen" condition e^2 + (5/3) cos^2 i = 1 is about the Earth's third-body
pull, so i must be measured from the Earth's orbit plane, tilted about 6.7 deg to the
lunar equator. Referred to the equator, the same numbers are NOT frozen.
In "kepler" mode the Moon-fixed frame rotates uniformly (common/lunar_frame.py).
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


MAX_ALT_KM = 50000.0   # the Moon's Hill sphere is about 61,500 km in radius


def _number(value, name, lo, hi):
    try:
        out = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{name} missing or not a number") from None
    if isinstance(value, bool) or not (np.isfinite(out) and lo <= out <= hi):
        raise ValueError(f"{name} must be a finite number between {lo:g} and {hi:g}")
    return out


class Constellation:
    """config follows configs/mission.json["constellation"]; optional key "j2": bool."""

    def __init__(self, config: dict):
        sats = config.get("satellites") if isinstance(config, dict) else None
        if not isinstance(sats, list) or not sats or not all(isinstance(s, dict) for s in sats):
            raise ValueError("constellation config needs a non-empty 'satellites' list of objects")
        self.config = config
        self.j2 = config.get("j2", False)
        if not isinstance(self.j2, bool):
            raise ValueError("j2 must be true or false")
        self.model = str(config.get("model", "kepler"))
        self.reference_plane = str(config.get("reference_plane", "equator"))
        if self.model not in ("kepler", "perturbed"):
            raise ValueError("model must be 'kepler' or 'perturbed'")
        if self.reference_plane not in ("equator", "earth_orbit"):
            raise ValueError("reference_plane must be 'equator' or 'earth_orbit'")
        if self.model == "perturbed":
            self.j2 = False   # J2 is part of the force model; a secular rate would count it twice
        self.mask_deg = _number(config.get("mask_deg", 10.0), "mask_deg", 0.0, 89.0)
        self.ids = [str(s.get("id", f"LR-{k + 1}")) for k, s in enumerate(sats)]
        if not all(0 < len(i) <= 40 and i.isprintable() for i in self.ids):
            raise ValueError("satellite ids must be 1-40 printable characters")
        if len(set(self.ids)) != len(self.ids):
            raise ValueError("satellite ids must be unique")

        def col(key, default=None, lo=-3600.0, hi=3600.0):
            return np.array([_number(s.get(key, default), f"satellite field '{key}'", lo, hi) for s in sats])

        hp = col("alt_peri_km", lo=0.0, hi=MAX_ALT_KM)
        ha = col("alt_apo_km", lo=0.0, hi=MAX_ALT_KM)
        if np.any(hp <= 0) or np.any(ha < hp):
            raise ValueError("need 0 < alt_peri_km <= alt_apo_km")
        rp, ra = R_MOON + hp, R_MOON + ha
        self.a = 0.5 * (rp + ra)
        self.e = (ra - rp) / (ra + rp)
        self.inc = np.radians(col("inc_deg", 90.0, 0.0, 180.0))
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

    def kepler_positions(self, t_s):
        """(n_t, n_sat, 3) km, two-body, in the frame the elements are referred to."""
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

    def _basis(self):
        if self.reference_plane == "equator":
            return np.eye(3)
        from .perturbed import earth_orbit_basis
        return earth_orbit_basis()

    def epoch_states(self):
        """(r0, v0) at t = 0 in the inertial frame, each (n_sat, 3), km and km/s."""
        p = self.kepler_positions([-0.05, 0.0, 0.05])
        Q = self._basis()
        return p[1] @ Q.T, (p[2] - p[0]) @ Q.T / 0.1

    def positions_inertial(self, t_s):
        """(n_t, n_sat, 3) km in the Moon-centred inertial frame (body axes at t = 0)."""
        if self.model == "perturbed":
            from .perturbed import propagate_states
            return propagate_states(*self.epoch_states(), t_s)
        return self.kepler_positions(t_s) @ self._basis().T

    def impacts(self, t_max_s) -> list:
        """[{id, t_s}] for satellites that hit the surface by t_max_s (perturbed model only)."""
        if self.model != "perturbed":
            return []
        from .perturbed import impacts
        return [{"id": self.ids[k], "t_s": round(t, 1)}
                for k, t in impacts(*self.epoch_states(), t_max_s).items()]

    def positions_mcmf(self, t_s: np.ndarray) -> np.ndarray:
        """(n_t, n_sat, 3) km in MCMF."""
        t = np.atleast_1d(np.asarray(t_s, dtype=float))
        if self.model == "perturbed":
            from .perturbed import body_matrices
            return np.einsum("tij,tsj->tsi", body_matrices(t), self.positions_inertial(t))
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
