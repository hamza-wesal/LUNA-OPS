import numpy as np

from common.constants import MU_MOON, R_MOON
from lunar_orbit.constellation import Constellation
from lunar_orbit.perturbed import earth_orbit_basis, propagate_states
from lunar_orbit.service import default_constellation


def elements(sat_index, plane, days):
    cfg = dict(default_constellation(), reference_plane=plane)
    con = Constellation(cfg)
    t = np.arange(0.0, days * 86400.0, 3 * 3600.0)
    p = con.positions_inertial(np.concatenate([t + 2.0, t + 1.0, t]))[:, sat_index]
    ahead, r = p[:t.size], p[t.size:2 * t.size]
    v = (ahead - p[2 * t.size:]) / 2.0                    # central difference about t + 1 s
    rn = np.linalg.norm(r, axis=1)
    a = 1.0 / (2.0 / rn - (v * v).sum(1) / MU_MOON)
    e = np.linalg.norm(np.cross(v, np.cross(r, v)) / MU_MOON - r / rn[:, None], axis=1)
    return e, a * (1 - e) - R_MOON


def test_unperturbed_integrator_matches_kepler():
    con = Constellation(dict(default_constellation(), model="kepler"))
    t = np.arange(0.0, 3 * 86400.0, 600.0)
    num = propagate_states(*con.epoch_states(), t, earth=False, harmonics=False)
    assert np.max(np.linalg.norm(num - con.positions_inertial(t), axis=-1)) < 0.1


def test_earth_orbit_plane_tilt():
    tilt = np.degrees(np.arccos(earth_orbit_basis()[2, 2]))
    assert 6.0 < tilt < 7.3


def test_default_set_stays_bounded_for_a_year():
    for k in range(3):
        e, hp = elements(k, "earth_orbit", 365)
        assert e.min() > 0.57 and e.max() < 0.67
        assert hp.min() > 300.0
    assert Constellation(default_constellation()).impacts(364 * 86400.0) == []


def test_equator_referred_elements_are_not_frozen():
    """The error this replaces: same numbers referred to the lunar equator reach the surface."""
    assert min(elements(k, "equator", 365)[1].min() for k in range(3)) < 0.0
    assert Constellation(dict(default_constellation(), reference_plane="equator")).impacts(364 * 86400.0)
