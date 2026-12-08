import json
import math

import pytest

from common.constants import G0, MU_EARTH, R_EARTH
from rocket import dynamics
from rocket.atmosphere import density
from rocket.service import default_vehicle, ideal_dv_per_stage, simulate


@pytest.fixture(scope="module")
def nominal():
    return simulate()


def single(prop=9000.0, dry=1000.0, isp=300.0, thrust=150.0, **kw):
    v = default_vehicle()
    v.update(payload_kg=0.0, fairing_kg=0.0, **kw)
    v["stages"] = [{"name": "S", "dry_kg": dry, "prop_kg": prop, "thrust_kN": thrust, "isp_s": isp}]
    return v


def test_rocket_equation():
    dv = ideal_dv_per_stage(single())[0]
    assert dv == pytest.approx(300 * G0 * math.log(10), rel=1e-12)


def test_integrated_thrust_matches_tsiolkovsky_and_mass_flow():
    # drag-free, unthrottled, vertical: integrated T/m must equal ve ln(m0/mf)
    v = single(cd=0.0, max_accel_g=20.0, earth_rotation=False)
    res = dynamics.ascent(v, 1000e3, 0.0, dt=0.1)
    ve = 300 * G0
    t_burn = 9000 / (150e3 / ve)
    burnout = next(e for e in res["events"] if e["name"] == "S burnout")
    assert burnout["t_s"] == pytest.approx(t_burn, abs=0.02)
    assert res["ideal_used"] == pytest.approx(ve * math.log(10), rel=1e-6)
    assert res["mass"] == pytest.approx(1000.0, abs=1e-3)


def test_gravity_constant():
    assert dynamics.MU / dynamics.RE ** 2 == pytest.approx(9.798, abs=0.01)


def test_atmosphere_and_drag_loss():
    assert density(0) == pytest.approx(1.225, rel=1e-3)
    assert density(11019) == pytest.approx(0.3639, rel=0.01)
    assert density(50000) == pytest.approx(1.027e-3, rel=0.02)
    assert density(300e3) == 0.0
    with_drag = dynamics.ascent(single(), 200e3, 5.0)
    without = dynamics.ascent(single(cd=0.0), 200e3, 5.0)
    assert with_drag["drag"] > 0 and without["drag"] == 0


def test_default_vehicle_reaches_orbit(nominal):
    o = nominal["orbit"]
    assert o["achieved"]
    assert 180 <= o["perigee_km"] <= o["apogee_km"] <= 220
    expected = math.sqrt(MU_EARTH / (R_EARTH + 200)) * 1000
    assert o["velocity_ms"] == pytest.approx(expected, abs=5)
    json.dumps(nominal, allow_nan=False)


def test_dv_bookkeeping_closes(nominal):
    d = nominal["dv"]
    gained = nominal["orbit"]["velocity_ms"] - d["rotation_assist_ms"]
    losses = d["gravity_loss_ms"] + d["drag_loss_ms"] + d["steering_loss_ms"]
    assert gained + losses == pytest.approx(d["ideal_used_ms"], abs=5)
    # used + left in tanks must be close to the Tsiolkovsky ideal (fairing/g-limit effects)
    assert d["ideal_used_ms"] + d["remaining_ms"] == pytest.approx(d["ideal_total_ms"], rel=0.01)


def test_stage_transitions(nominal):
    names = [e["name"] for e in nominal["events"]]
    for a, b in (("Stage 1 burnout", "Stage 1 separation"), ("Stage 1 separation", "Fairing jettison")):
        assert names.index(a) < names.index(b)
    s = nominal["series"]
    assert sorted(set(s["stage"])) == [1, 2]
    assert all(a >= b for a, b in zip(s["mass_kg"], s["mass_kg"][1:]))
    i = s["stage"].index(2)
    assert s["mass_kg"][i - 1] - s["mass_kg"][i] >= 25000  # stage 1 dry mass dropped


@pytest.mark.parametrize("change", [{"payload_kg": 60000.0}, {"thrust": 2000.0}])
def test_failure_is_reported_not_raised(change):
    v = default_vehicle()
    if "thrust" in change:
        v["stages"][0]["thrust_kN"] = change["thrust"]
    else:
        v.update(change)
    r = simulate(v)
    assert not r["orbit"]["achieved"]
    assert r["orbit"]["outcome"].startswith("FAILED")
    json.dumps(r, allow_nan=False)


def test_invalid_input_rejected():
    v = default_vehicle()
    v["stages"][0]["isp_s"] = -1
    with pytest.raises(ValueError):
        simulate(v)
