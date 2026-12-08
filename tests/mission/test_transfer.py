import json
import math

import pytest

from common.constants import MU_EARTH, R_EARTH
from lunar_orbit.service import coverage
from mission import transfer
from mission.timeline import build_timeline
from rocket.service import simulate


@pytest.fixture(scope="module")
def nominal():
    return transfer.translunar()


def test_orbital_velocities(nominal):
    vc = math.sqrt(MU_EARTH / (R_EARTH + 200)) * 1000
    assert nominal["v_circ_ms"] == pytest.approx(vc, abs=0.1)
    assert nominal["v_esc_ms"] == pytest.approx(vc * math.sqrt(2), abs=0.1)


def test_hohmann_reference():
    dv, tof = transfer.hohmann_reference(200)
    assert dv == pytest.approx(3131, abs=5)
    assert tof == pytest.approx(119.5, abs=1)


def test_nominal_transfer(nominal):
    assert nominal["reaches_moon"]
    assert 3100 < nominal["dv_tli_ms"] < 3200
    assert 72 < nominal["tof_h"] < 120
    assert nominal["arrival"]["perilune_alt_km"] == pytest.approx(100, abs=2)
    assert 0.7 < nominal["arrival"]["v_inf_kms"] < 1.3
    assert 750 < nominal["arrival"]["loi_dv_ms"] < 1000
    json.dumps(nominal, allow_nan=False)


def test_sensitivity_and_miss(nominal):
    off = transfer.translunar(dv_offset_ms=1.0)
    assert abs(off["arrival"]["perilune_alt_km"] - 100) > 100
    miss = transfer.translunar(dv_offset_ms=-200)
    assert not miss["reaches_moon"]
    assert miss["arrival"]["loi_dv_ms"] is None


def test_two_body_limit(monkeypatch):
    """With a (practically) massless Moon the integrator must reproduce the Kepler apogee."""
    monkeypatch.setattr(transfer, "MU_MOON", 1e-9)
    r0 = R_EARTH + 200
    res = transfer.integrate(r0, transfer.injection_speed(r0, 100000.0), 3.0, record=True)
    assert max(math.hypot(x, y) for _, x, y in res["path"]) == pytest.approx(100000, rel=2e-3)


def test_timeline(nominal):
    tl = build_timeline(simulate(), nominal, coverage(),
                        {"strategy": "full", "length_m": 100, "time_h": 2, "comm_pct": 90,
                         "energy_wh": 10, "feasible": True, "events": [{"t_s": 60, "kind": "rover", "text": "x"}]})
    ids = [p["id"] for p in tl["phases"]]
    assert ids == ["ascent", "staging", "parking", "cruise", "lunar_orbit", "relay_deploy", "landing",
                   "surface", "rover", "complete"]
    h = [e["t_rel_h"] for e in tl["events"]]
    assert h == sorted(h)
    json.dumps(tl, allow_nan=False)
