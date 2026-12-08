"""Offline tests. Every fixture here is SYNTHETIC (small made-up terrain / relays)."""
import json
import math

import networkx as nx
import numpy as np
import pytest

from common.lunar_frame import latlon_to_mcmf, latlon_to_stereo_south
from rover.comm import RelayModel, link_margin_db
from rover.energy import RoverParams, motion_power_w
from rover.mission import Env, endpoints, evaluate, passable_mask, search
from rover.planner import astar
from terrain.analysis import hazard_mask, roughness_m, slope_deg
from terrain.dem import Terrain, parse_pds_label, read_geotiff, read_pds_polar, synthetic_terrain
from terrain.horizon import compute_horizon
from terrain.sun import FixedSun, elevation_gridaz, illumination


class FakeRelay:
    """SYNTHETIC relay fixed in MCMF above the given lat/lon; optional on/off schedule."""
    ids = ["FAKE-1"]

    def __init__(self, lat=-90.0, lon=0.0, alt_km=2000.0, off_after_s=None):
        self.p = latlon_to_mcmf(lat, lon, alt_km)
        self.off = off_after_s

    def positions_mcmf(self, t_s):
        t = np.atleast_1d(t_s)
        out = np.tile(self.p, (t.size, 1, 1)).astype(float)
        if self.off is not None:
            out[t > self.off] = -self.p   # moves to the far side: invisible
        return out


def flat_terrain(n=40):
    z = np.zeros((n, n), np.float32)
    return Terrain(z, z.copy(), z.copy(), -12000.0, -9000.0, 50.0, is_synthetic=True)


def test_geotiff_parsing(tmp_path):
    tifffile = pytest.importorskip("tifffile")
    z = np.arange(12, dtype=np.float32).reshape(3, 4)
    keys = (1, 1, 0, 3, 1025, 0, 1, 1, 3075, 0, 1, 15, 3081, 34736, 1, 0)
    tags = [(33550, "d", 3, (5.0, 5.0, 0.0), True), (33922, "d", 6, (0, 0, 0, -100.0, -40.0, 0), True),
            (34735, "H", len(keys), keys, True), (34736, "d", 1, (-90.0,), True)]
    tifffile.imwrite(tmp_path / "synthetic.tif", z, extratags=tags)
    out, left, top, px = read_geotiff(tmp_path / "synthetic.tif")
    assert (left, top, px) == (-100.0, -40.0, 5.0)
    np.testing.assert_array_equal(out, z)


def test_pds_label_and_img(tmp_path):
    lbl = ('SAMPLE_TYPE = PC_REAL\nSAMPLE_BITS = 32\nLINES = 2\nLINE_SAMPLES = 2\nUNIT = KILOMETER\n'
           'SCALING_FACTOR = 1\nOFFSET = 1737.4\nCENTER_LATITUDE = -90 <deg>\nMAP_SCALE = 240 <m/pix>\n'
           'SAMPLE_PROJECTION_OFFSET = 0.5 <pix>\nLINE_PROJECTION_OFFSET = 0.5 <pix>\n')
    (tmp_path / "s.lbl").write_text(lbl)
    np.array([1, -1, 0.5, 0], "<f4").tofile(tmp_path / "s.img")
    dn, meta = read_pds_polar(tmp_path / "s.img", tmp_path / "s.lbl")
    assert parse_pds_label(lbl)["MAP_SCALE"] == "240"
    assert dn[0, 0] * meta["to_m"] == 1000.0 and meta["pixel_m"] == 240.0


def test_slope_inclined_plane():
    x = np.arange(20) * 10.0
    z = np.tile(x * math.tan(math.radians(12.0)), (20, 1))
    assert np.allclose(slope_deg(z, 10.0), 12.0)
    assert not hazard_mask(slope_deg(z, 10.0), 15).any() and hazard_mask(slope_deg(z, 10.0), 10).all()


def test_roughness_ignores_tilt_and_measures_noise():
    yy, xx = np.mgrid[0:20, 0:20]
    plane = 3.0 * xx - 2.0 * yy
    assert np.allclose(roughness_m(plane, 10), 0, atol=1e-9)
    bumps = plane + np.where((xx + yy) % 2, 0.5, -0.5)
    assert np.allclose(roughness_m(bumps, 10), 0.5, atol=0.02)


def nx_cost(passable, factor, cell, s, g):
    ny, n = passable.shape
    G = nx.Graph()
    for r in range(ny):
        for c in range(n):
            for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
                a, b = r + dr, c + dc
                if not (0 <= a < ny and 0 <= b < n and passable[r, c] and passable[a, b]):
                    continue
                if dr and dc and not (passable[a, c] and passable[r, b]):
                    continue
                G.add_edge(r * n + c, a * n + b, w=cell * math.hypot(dr, dc) * (factor[r, c] + factor[a, b]) / 2)
    return nx.dijkstra_path_length(G, s, g, weight="w")


@pytest.mark.parametrize("seed", range(6))
def test_astar_optimal_vs_networkx(seed):
    rng = np.random.default_rng(seed)
    passable = rng.random((25, 30)) > 0.2
    passable[0, 0] = passable[-1, -1] = True
    factor = 1 + 5 * rng.random(passable.shape)
    s, g = 0, passable.size - 1
    res = astar(passable, factor, 10.0, s, g)
    try:
        ref = nx_cost(passable, factor, 10.0, s, g)
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        assert res is None
        return
    assert res["cost"] == pytest.approx(ref, rel=1e-9)
    assert all(passable.ravel()[res["path"]])


def test_hazard_avoidance():
    t = flat_terrain()
    t.slope[5:35, 20] = 40.0          # SYNTHETIC wall
    env = Env(t, FixedSun([1, 0, 0]), RelayModel(None))
    rover = RoverParams()
    s, g = 20 * 40 + 5, 20 * 40 + 35
    path = search(env, rover, "shortest", s, g)["path"]
    assert passable_mask(t, rover).ravel()[path].all()
    assert evaluate(env, rover, path)[0]["length_m"] > 30 * 50.0


def test_energy_model():
    p = RoverParams()
    flat = float(motion_power_w(p, 0.0))
    assert flat == pytest.approx(200 * 1.625 * 0.2 * 0.15 / 0.5)
    assert motion_power_w(p, np.radians(10)) > flat > motion_power_w(p, np.radians(-5))
    assert motion_power_w(p, np.radians(-30)) == 0
    # dark flat traverse drains the battery by hotel + drive power
    t = flat_terrain()
    env = Env(t, FixedSun([0, 0, 1]), RelayModel(None))     # Sun at the north pole: never up
    m = evaluate(env, p, list(range(0, 21)))[0]
    assert m["illumination_pct"] == 0
    assert m["energy_net_wh"] == pytest.approx((flat + p.hotel_w) * m["time_h"], rel=1e-3)


def test_relay_visibility_matches_look_angles_and_terrain():
    from lunar_orbit.constellation import look_angles
    t = flat_terrain()
    relay = FakeRelay(lat=-30.0, lon=40.0)
    idx = np.array([0, 777, 1599])
    d = relay.positions_mcmf(0.0)[0, 0] - t.pos_km[idx]
    el = elevation_gridaz(t, idx, d)[0]
    for i, e in zip(idx, el):
        ref = look_angles(t.lat[i], t.lon[i], relay.p, 0.0015)[0]
        assert e == pytest.approx(float(ref), abs=1e-6)
    zenith = RelayModel(FakeRelay(), mask_deg=10)
    assert zenith.evaluate(t, idx, 0.0)[0].all()
    t.horizon = np.full((8, t.n), 89.9, np.float32)         # SYNTHETIC deep pit
    assert not RelayModel(FakeRelay(lat=-60), 10).evaluate(t, idx, 0.0)[0].any()
    assert link_margin_db(1000) > link_margin_db(10000)


def test_horizon_and_shadow_from_wall():
    t = flat_terrain()
    x_wall = t.x_left + 1500.0

    def height(x, y):
        return np.where(x > x_wall, 100.0, 0.0)

    h = compute_horizon(t.x, t.y, np.full(t.n, 1.5), height, n_az=4, distances=np.arange(25.0, 3000.0, 25.0))
    cell = 20 * 40 + 20
    assert h[1, cell] > 5 and abs(h[3, cell]) < 1       # grid east sees the wall, west does not
    t.horizon = h
    i = np.array([cell])
    sun = FixedSun(t.gx[cell] + math.tan(math.radians(1.0)) * t.up[cell])   # 1 deg, due grid east
    assert illumination(t, sun, i, 0.0)[0] == 0
    sun_w = FixedSun(-t.gx[cell] + math.tan(math.radians(1.0)) * t.up[cell])
    assert illumination(t, sun_w, i, 0.0)[0] == 1


def test_multi_objective_trades_distance_for_slope():
    t = flat_terrain()
    t.slope[10:30, 8:32] = 12.0       # SYNTHETIC passable but steep patch
    env = Env(t, FixedSun([1, 0, 0]), RelayModel(FakeRelay()))
    rover = RoverParams()
    s, g = endpoints(env, rover, 20 * 40 + 2, 20 * 40 + 37)
    a = evaluate(env, rover, search(env, rover, "shortest", s, g)["path"])[0]
    b = evaluate(env, rover, search(env, rover, "terrain", s, g)["path"])[0]
    assert b["length_m"] > a["length_m"] and b["slope_exposure_m"] < a["slope_exposure_m"]
    full = search(env, rover, "full", s, g)
    assert evaluate(env, rover, full["path"])[0]["comm_pct"] == pytest.approx(100)


def test_blackout_and_handover_events():
    t = flat_terrain()
    env = Env(t, FixedSun([1, 0, 0]), RelayModel(FakeRelay(off_after_s=2000.0)))
    m, prof, ev = evaluate(env, RoverParams(), list(range(0, 21)))
    assert 0 < m["comm_pct"] < 100 and m["longest_blackout_min"] > 0
    assert "comm_lost" in [e["kind"] for e in ev]
    assert len(prof["t_s"]) == len(prof["visible_relays"]) == len(prof["battery_wh"]) == 21


def test_synthetic_fixture_is_labelled():
    assert synthetic_terrain(32).is_synthetic


def test_stereo_convention_grid_axes():
    t = flat_terrain()
    i = 0
    la, lo = t.lat[i], t.lon[i]
    x0, y0 = latlon_to_stereo_south(la, lo)
    p = t.pos_km[i] + 0.05 * t.gx[i]
    la2 = math.degrees(math.asin(p[2] / np.linalg.norm(p)))
    x1, y1 = latlon_to_stereo_south(la2, math.degrees(math.atan2(p[1], p[0])))
    assert x1 - x0 == pytest.approx(50, rel=0.01) and abs(y1 - y0) < 0.5


def test_service_contract_json():
    from rover.service import default_rover, plan
    from terrain.dem import CACHE
    if not CACHE.exists():
        pytest.skip("real terrain cache not built")
    out = plan({"start": [0.58, 0.74], "goal": [0.66, 0.62]})
    json.dumps(out, allow_nan=False)
    assert [s["key"] for s in out["strategies"]] == ["shortest", "terrain", "energy_solar", "full"]
    assert all(s["found"] for s in out["strategies"])
    json.dumps(default_rover(), allow_nan=False)
