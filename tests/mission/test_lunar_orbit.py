import json
import time

import numpy as np
import pytest

from common.constants import MU_MOON, R_MOON
from common.lunar_frame import (inertial_to_mcmf, latlon_to_mcmf, latlon_to_stereo_south,
                                mcmf_to_latlon, stereo_south_to_latlon)
from lunar_orbit import service
from lunar_orbit.constellation import Constellation, look_angles, solve_kepler


def cfg(**kw):
    sat = {"id": "A", "alt_peri_km": 500, "alt_apo_km": 8000, "inc_deg": 90, "raan_deg": 0,
           "argp_deg": 90, "mean_anomaly_deg": 0}
    sat.update(kw)
    return {"mask_deg": 10, "satellites": [sat]}


def test_kepler_solver():
    M = np.linspace(0, 2 * np.pi, 500, endpoint=False)
    for e in (0.0, 0.3, 0.9, 0.99):
        E = solve_kepler(M, e)
        assert np.allclose(E - e * np.sin(E), M, atol=1e-10)


def test_period_closure_energy():
    con = Constellation(cfg())
    T = con.periods_s[0]
    a = R_MOON + 4250
    assert T == pytest.approx(2 * np.pi * np.sqrt(a ** 3 / MU_MOON))
    assert np.allclose(con.positions_inertial([0.0]), con.positions_inertial([T]), atol=1e-6)
    t = np.linspace(0, T, 50)
    dt = 0.5
    r = con.positions_inertial(t)[:, 0]
    v = (con.positions_inertial(t + dt)[:, 0] - con.positions_inertial(t - dt)[:, 0]) / (2 * dt)
    en = 0.5 * np.sum(v ** 2, axis=1) - MU_MOON / np.linalg.norm(r, axis=1)
    assert np.allclose(en, -MU_MOON / (2 * a), rtol=1e-5)


def test_apoapsis_over_south_pole_for_argp_90():
    con = Constellation(cfg())
    lat, _, alt = mcmf_to_latlon(con.positions_mcmf(np.array([con.periods_s[0] / 2]))[0, 0])
    assert lat < -89.0 and alt == pytest.approx(8000, abs=1e-3)


def test_j2_rates():
    c = cfg(inc_deg=60)
    c["j2"] = True
    con = Constellation(c)
    assert con.raan_dot[0] < 0
    assert Constellation(cfg(inc_deg=60)).raan_dot[0] == 0


def test_frames():
    xyz = latlon_to_mcmf(-85.0, 40.0, 3.0)
    assert np.allclose(mcmf_to_latlon(xyz), (-85.0, 40.0, 3.0))
    assert np.allclose(inertial_to_mcmf(xyz, 0.0), xyz)
    x, y = latlon_to_stereo_south(-85.0, 40.0)
    assert np.allclose(stereo_south_to_latlon(x, y), (-85.0, 40.0))


def test_visibility_geometry():
    el, az, rng = look_angles(0, 0, np.array([R_MOON + 100, 0, 0]))
    assert el == pytest.approx(90) and rng == pytest.approx(100)
    el, az, _ = look_angles(0, 0, np.array([R_MOON, 0, 50.0]))
    assert el == pytest.approx(0, abs=1e-9) and az == pytest.approx(0)
    _, az, _ = look_angles(0, 0, np.array([R_MOON, 50.0, 0]))
    assert az == pytest.approx(90)
    el, _, _ = look_angles(0, 0, np.array([-R_MOON - 100, 0, 0]))
    assert el < 0


def test_gaps_and_hysteresis():
    t = np.arange(6) * 10.0
    gaps = service.find_gaps(t, [1, 0, 0, 1, 1, 0], 10.0)
    assert gaps == [{"start_s": 10.0, "end_s": 30.0}, {"start_s": 50.0, "end_s": 60.0}]
    el = np.array([[30, 20], [30, 33], [30, 36], [5, 36], [5, 5]])
    assert service.select_active(el, 10, 5).tolist() == [0, 0, 1, 1, -1]


def test_coverage_output_and_speed():
    t0 = time.time()
    c = service.coverage()
    assert time.time() - t0 < 3.0
    json.dumps(c, allow_nan=False)
    frac = np.array(c["grid"]["fraction"])
    assert frac.shape == (len(c["grid"]["lat"]), len(c["grid"]["lon"]))
    assert frac.min() >= 0 and frac.max() <= 1
    assert 0 <= c["availability_pct"] <= 100


def test_grid_matches_look_angles():
    con = Constellation(cfg())
    t = np.arange(0, 86400, 600.0)
    xyz = con.positions_mcmf(t)
    frac, _ = service.grid_coverage(con, xyz, 10, lat=np.array([-75.0]), lon=np.array([30.0]))
    el = look_angles(-75, 30, xyz)[0]
    assert frac[0, 0] == pytest.approx((el >= 10).any(axis=1).mean())


def test_single_sat_has_gaps_and_propagate():
    c = service.coverage(cfg())
    assert c["gaps"] and c["longest_gap_s"] > 0 and c["availability_pct"] < 100
    p = service.propagate(cfg(), duration_h=2, step_s=600)
    assert len(p["t_s"]) == 12 and len(p["satellites"][0]["r_mcmf_km"]) == 12
