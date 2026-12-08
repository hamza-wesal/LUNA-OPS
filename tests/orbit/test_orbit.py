import os
from datetime import timedelta
from pathlib import Path

import numpy as np
import pytest
import sgp4
from sgp4.api import WGS72, Satrec
from skyfield.api import EarthSatellite, load, wgs84

from common.constants import MU_EARTH, R_EARTH
from conftest import FIXTURES
from data_sources.omm import make_satrec, read_csv
from orbit import frames, service
from space_traffic import screening

DELHI = {"lat": 28.6139, "lon": 77.2090, "alt_m": 216.0}
T0 = "2026-12-09T00:00:00Z"
TS = load.timescale()  # built-in tables, no download


def iss_row():
    return [r for r in read_csv(FIXTURES / "cache" / "active.csv") if r["NORAD_CAT_ID"] == "25544"][0]


def test_sgp4_published_verification_values():
    """Satellite 00005 against tcppver.out (Vallado et al. 2006), shipped with python-sgp4."""
    base = Path(os.path.dirname(sgp4.__file__))
    lines = [ln for ln in (base / "SGP4-VER.TLE").read_text().splitlines()
             if ln[2:7] == "00005"]
    sat = Satrec.twoline2rv(lines[0][:69], lines[1][:69], WGS72)
    expected = {0.0: (7022.46529266, -1400.08296755, 0.03995155, 1.893841015, 6.405893759, 4.534807250),
                360.0: (-7154.03120202, -3783.17682504, -3536.19412294,
                        4.741887409, -4.151817765, -2.093935425)}
    for minutes, values in expected.items():
        err, r, v = sat.sgp4_tsince(minutes)
        assert err == 0
        np.testing.assert_allclose(r, values[:3], atol=1e-6)
        np.testing.assert_allclose(v, values[3:], atol=1e-8)


def test_geodetic_round_trip_including_poles():
    lat = np.array([-90.0, -89.9, -45.0, 0.0, 28.6, 60.0, 90.0])
    lon = np.array([0.0, 10.0, -179.9, 0.0, 77.2, 135.0, 0.0])
    alt = np.array([0.0, 0.2, 400.0, 35786.0, 0.216, 20000.0, 800.0])
    la, lo, h = frames.ecef_to_geodetic(frames.geodetic_to_ecef(lat, lon, alt))
    np.testing.assert_allclose(la, lat, atol=1e-8)
    np.testing.assert_allclose(h, alt, atol=1e-6)
    np.testing.assert_allclose(lo[1:-1], lon[1:-1], atol=1e-8)


@pytest.mark.parametrize("hours", [0, 7, 30])
def test_teme_to_geodetic_matches_skyfield(hours):
    row = iss_row()
    ref = EarthSatellite.from_omm(TS, row)
    dt = frames.parse_utc(T0) + timedelta(hours=hours)
    t = TS.from_datetime(dt)
    jd, fr = frames.jd_pair(dt)
    _, r, v = make_satrec(row).sgp4(jd[0], fr[0])
    r_e, _ = frames.teme_to_ecef(r, v, jd[0], fr[0], dut1_s=float(t.dut1))
    lat, lon, alt = frames.ecef_to_geodetic(r_e)
    sub = wgs84.geographic_position_of(ref.at(t))
    assert lat == pytest.approx(sub.latitude.degrees, abs=0.005)
    assert (lon - sub.longitude.degrees + 180) % 360 - 180 == pytest.approx(0, abs=0.005)
    assert alt == pytest.approx(sub.elevation.km, abs=0.05)


def test_ecef_velocity_matches_finite_difference():
    sat = make_satrec(iss_row())
    dt = frames.parse_utc(T0)
    jd, fr = frames.jd_pair(dt, [-0.5, 0.0, 0.5])
    _, r, v = sat.sgp4_array(jd, fr)
    r_e, v_e = frames.teme_to_ecef(r, v, jd, fr)
    np.testing.assert_allclose(v_e[1], r_e[2] - r_e[0], atol=2e-5)
    assert np.linalg.norm(v[1]) - np.linalg.norm(v_e[1]) > 0.1  # rotation term is present


def test_orbital_period_and_altitudes():
    d = service.object_detail("25544", T0)["derived"]
    assert 90 < d["period_min"] < 95
    a = (MU_EARTH * (d["period_min"] * 60 / (2 * np.pi)) ** 2) ** (1 / 3)
    assert (d["apogee_km"] + d["perigee_km"]) / 2 == pytest.approx(a - R_EARTH, abs=0.5)
    assert 380 < d["perigee_km"] <= d["apogee_km"] < 450


def test_ground_track():
    g = service.ground_track("25544", T0)
    n = len(g["t"])
    assert n == len(g["lat"]) == len(g["lon"]) == len(g["r_ecef_km"])
    assert max(np.abs(g["lat"])) <= 52.0 and max(g["lat"]) > 50
    assert all(-180 <= x <= 180 for x in g["lon"])
    # one nodal period later the track has shifted west by roughly 23 degrees
    shift = (g["lon"][-1] - g["lon"][0] + 180) % 360 - 180
    assert -26 < shift < -20


def test_az_el_cardinal_directions():
    for dlat, dlon, az in ((1, 0, 0), (0, 1, 90), (-1, 0, 180), (0, -1, 270)):
        target = frames.geodetic_to_ecef(dlat, dlon, 400.0)
        el, a, rng, _ = frames.look_angles(0.0, 0.0, 0.0, target)
        assert ((a - az + 180) % 360) - 180 == pytest.approx(0, abs=0.5)
        assert 0 < el < 90 and rng > 400
    el = frames.look_angles(10.0, 20.0, 0.0, frames.geodetic_to_ecef(10.0, 20.0, 500.0))[0]
    assert el == pytest.approx(90.0, abs=1e-5)


def test_passes_agree_with_skyfield():
    out = service.passes("25544", DELHI, T0, hours=48, mask_deg=10)["passes"]
    ref = EarthSatellite.from_omm(TS, iss_row())
    topos = wgs84.latlon(DELHI["lat"], DELHI["lon"], elevation_m=DELHI["alt_m"])
    start = frames.parse_utc(T0)
    t, ev = ref.find_events(topos, TS.from_datetime(start),
                            TS.from_datetime(start + timedelta(hours=48)), altitude_degrees=10.0)
    rises = [x.utc_datetime() for x, e in zip(t, ev) if e == 0]
    assert len(out) == len(rises) > 0
    for p, rise in zip(out, rises):
        assert abs((frames.parse_utc(p["rise"]) - rise).total_seconds()) < 3
        assert p["rise"] < p["culminate"] < p["set"] and p["max_el_deg"] >= 10
    mid = frames.parse_utc(out[0]["culminate"])
    alt, az, dist = (ref - topos).at(TS.from_datetime(mid)).altaz()
    prof = service.pass_profile("25544", DELHI, out[0]["culminate"], out[0]["culminate"])
    assert prof["el_deg"][0] == pytest.approx(alt.degrees, abs=0.1)
    assert prof["az_deg"][0] == pytest.approx(az.degrees, abs=0.3)
    assert prof["range_km"][0] == pytest.approx(dist.km, abs=1.0)


def test_doppler_sign_and_magnitude():
    assert frames.doppler_hz(1e9, 7.0) < 0 < frames.doppler_hz(1e9, -7.0)
    p = service.passes("25544", DELHI, T0, hours=48)["passes"][0]
    prof = service.pass_profile("25544", DELHI, p["rise"], p["set"], freq_hz=437e6)
    df = prof["doppler_hz"]
    assert df[0] > 0 > df[-1]            # approaching then receding
    assert max(np.abs(df)) < 437e6 * 8 / 299792.458
    assert prof["freq_source"] == "user-illustrative"
    rate = np.gradient(prof["range_km"], [frames.parse_utc(t).timestamp() for t in prof["t"]])
    mid = len(rate) // 4
    assert prof["range_rate_kms"][mid] == pytest.approx(rate[mid], abs=0.3)
    assert service.pass_profile("25544", DELHI, p["rise"], p["set"], None)["doppler_hz"] is None


def test_screen_finds_constructed_close_approach():
    """SYNTHETIC: two circular orbits of equal radius in different planes meet at the node."""
    rows = read_csv(FIXTURES / "synthetic_large_ids.csv")
    sats = [make_satrec(rows[1]), make_satrec(rows[2])]
    t0 = frames.parse_utc("2026-12-08T00:00:00Z")
    events, refined, colocated = screening.run(sats, t0 + timedelta(minutes=10), 3.0, 50.0)
    assert refined == 1 and colocated == 0 and events
    dense = np.arange(0, 3 * 3600, 0.5)
    jd, fr = frames.jd_pair(t0 + timedelta(minutes=10), dense)
    sep = np.linalg.norm(sats[0].sgp4_array(jd, fr)[1] - sats[1].sgp4_array(jd, fr)[1], axis=1)
    assert events[0][3] <= sep.min() + 1e-6
    assert abs(events[0][3] - sep.min()) < 4.0
