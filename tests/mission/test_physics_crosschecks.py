"""Independent cross-checks: each compares the code with a method that does not share it."""
import math

import numpy as np
import pytest
from scipy.integrate import solve_ivp

from common.constants import EARTH_MOON_DIST, MU_EARTH, MU_MOON, R_EARTH, R_MOON
from lunar_orbit import perturbed
from lunar_orbit.constellation import Constellation
from lunar_orbit.service import default_constellation
from mission import transfer
from mission.budget import build_ledger
from rocket.atmosphere import density
from terrain.sun import parse_utc

IDENTITY = [1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0]


def test_harmonics_equal_the_gradient_of_the_potential():
    def potential(p):
        x, y, z = p
        r = np.linalg.norm(p)
        k = MU_MOON * perturbed.REF_RADIUS ** 2 / r ** 3
        return (MU_MOON / r - k * perturbed.J2_MOON * (3 * z * z / r ** 2 - 1) / 2
                + k * perturbed.C22_MOON * 3 * (x * x - y * y) / r ** 2)

    p = np.array([900.0, -1400.0, 1100.0])
    h = 0.05
    grad = [(potential(p + h * e) - potential(p - h * e)) / (2 * h) for e in np.eye(3)]
    got = perturbed._accel(p.tolist(), 0, 0, 0, IDENTITY, False, True)
    two_body = -MU_MOON * p / np.linalg.norm(p) ** 3
    assert np.allclose(np.array(got) - two_body, np.array(grad) - two_body, rtol=1e-3, atol=1e-12)


def test_perturbed_propagator_matches_a_direct_integration():
    """No splines, no chunks, ephemeris evaluated at every step; spans a chunk boundary."""
    con = Constellation(dict(default_constellation(), satellites=default_constellation()["satellites"][:1]))
    r0, v0 = con.epoch_states()
    t_end = 5 * 86400.0

    def f(t, y):
        r = y[:3]
        earth = perturbed.earth_inertial(t)[0]
        m = perturbed.body_matrices(t)[0].ravel()
        return np.concatenate([y[3:], perturbed._accel(r.tolist(), *earth, m.tolist(), True, True)])

    ref = solve_ivp(f, (0, t_end), np.concatenate([r0[0], v0[0]]), method="RK45", rtol=1e-9, atol=1e-8,
                    t_eval=[t_end])
    got = con.positions_inertial([t_end])[0, 0]
    assert np.linalg.norm(got - ref.y[:3, -1]) < 0.5


def test_perturbed_result_does_not_depend_on_the_requested_span():
    con = Constellation(default_constellation())
    perturbed._tracks.clear()
    short = con.positions_inertial([3 * 86400.0])
    perturbed._tracks.clear()
    con.positions_inertial([20 * 86400.0])
    assert np.array_equal(short, con.positions_inertial([3 * 86400.0]))


def test_secular_j2_flag_is_not_double_counted_in_the_perturbed_model():
    a = Constellation(default_constellation()).positions_inertial([86400.0])
    b = Constellation(dict(default_constellation(), j2=True)).positions_inertial([86400.0])
    assert np.array_equal(a, b)


def test_translunar_perilune_against_an_independent_integrator():
    res = transfer.translunar(200, 0.0, 100)
    d, w = EARTH_MOON_DIST, math.sqrt((MU_EARTH + MU_MOON) / EARTH_MOON_DIST ** 3)
    r0 = R_EARTH + 200
    v0 = math.sqrt(MU_EARTH / r0) + res["dv_tli_ms"] / 1000
    th0 = math.radians(res["moon_phase_at_tli_deg"])

    def moon(t):
        return d * np.array([math.cos(th0 + w * t), math.sin(th0 + w * t)])

    def f(t, y):
        r, m = y[:2], moon(t)
        a = (-MU_EARTH * r / np.linalg.norm(r) ** 3 - MU_MOON * (r - m) / np.linalg.norm(r - m) ** 3
             - MU_MOON * m / d ** 3)
        return np.concatenate([y[2:], a])

    sol = solve_ivp(f, (0, res["tof_h"] * 3600 + 3600), [r0, 0, 0, v0], method="DOP853", rtol=1e-11,
                    atol=1e-9, dense_output=True)
    t = np.linspace(res["tof_h"] * 3600 - 1800, res["tof_h"] * 3600 + 1800, 3601)
    sep = [np.linalg.norm(sol.sol(x)[:2] - moon(x)) for x in t]
    assert min(sep) - R_MOON == pytest.approx(res["arrival"]["perilune_alt_km"], abs=15)


@pytest.mark.parametrize("alt_m,rho", [(0, 1.2250), (11000, 0.3648), (20000, 0.0889), (50000, 1.027e-3)])
def test_atmosphere_against_published_ussa76_table(alt_m, rho):
    # NOAA/NASA/USAF U.S. Standard Atmosphere 1976, geometric altitude
    assert density(alt_m) == pytest.approx(rho, rel=0.01)


def test_ledger_does_not_invent_a_lander_that_is_all_propellant():
    transfer_result = {"dv_tli_ms": 3150.0, "arrival": {"loi_dv_ms": 889.0}}
    led = build_ledger(3856.0, transfer_result, 2601.0)
    assert led["lander"]["propellant_kg"] <= 0.65 * 2601 + 1e-9
    # same propellant fraction, hence the same delta-v as the 4 t reference lander, not 24 km/s
    reference = build_ledger(3856.0, transfer_result, 4000.0)["lander"]["capacity_ms"]
    assert led["lander"]["capacity_ms"] == pytest.approx(reference, abs=0.1)
    assert build_ledger(3856.0, transfer_result, 4000.0)["lander"]["propellant_kg"] == 2600


def test_naive_timestamps_are_utc():
    assert parse_utc("2027-01-12T00:00:00") == parse_utc("2027-01-12T00:00:00Z")


def test_timeline_ends_where_a_depleted_rover_stops():
    from mission.timeline import build_timeline

    rocket = {"orbit": {"achieved": True, "perigee_km": 200, "apogee_km": 200}, "events": [],
              "series": {"t_s": [500.0]}, "dv": {"remaining_ms": 3856.0}, "payload_kg": 4000.0}
    tr = {"dv_tli_ms": 3150.0, "tof_h": 74.0, "reaches_moon": True,
          "arrival": {"loi_dv_ms": 889.0, "perilune_alt_km": 100.0, "impact": False}}
    coverage = {"availability_pct": 100.0, "longest_gap_s": 0.0, "handovers": [], "gaps": []}
    rover = {"strategy": "x", "length_m": 9000.0, "time_h": 20.0, "comm_pct": 100.0, "feasible": False,
             "events": [{"t_s": 7200.0, "kind": "battery_empty", "text": "stops"}]}
    phases = {p["id"]: p for p in build_timeline(rocket, tr, coverage, rover)["phases"]}
    assert phases["complete"]["t_rel_h"] == pytest.approx(phases["rover"]["t_rel_h"] + 2.0)
