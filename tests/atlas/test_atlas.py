import numpy as np
import pytest
from fastapi.testclient import TestClient

from src.api import atlas
from src.api.main import app


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("LUNA_OFFLINE", "1")


client = TestClient(app, base_url="http://localhost")


def test_records_are_complete_and_consistent():
    d = client.get("/api/atlas/data").json()
    ids = [m["id"] for m in d["missions"]]
    assert len(ids) == len(set(ids)) and len(ids) > 100
    for m in d["missions"]:
        assert m["source"].startswith("https://"), m["name"]
        assert m["outcome"] in {"success", "partial", "failure", "planned"}
        assert (m["date"] > d["verified"]) == (m["outcome"] == "planned"), m["name"]
        if "lat" in m:
            assert -90 <= m["lat"] <= 90 and -180 <= m["lon"] <= 180, m["name"]
    linked = [x["mission"] for x in d["discoveries"] + d["status"]["rovers"] if x["mission"]]
    assert set(linked) <= set(ids)


def test_key_facts():
    by = {m["id"]: m for m in client.get("/api/atlas/data").json()["missions"]}
    a11 = by["apollo-11"]
    assert a11["date"] == "1969-07-20" and abs(a11["lat"] - 0.67) < 0.05 and abs(a11["lon"] - 23.47) < 0.05
    ch3 = by["chandrayaan-3-vikram-and-pragyan"]
    assert ch3["site"] == "Shiv Shakti Point" and "second landing attempt" in ch3["summary"]


def test_offline_orbiters_come_from_snapshot():
    r = client.get("/api/atlas/orbiters").json()
    assert r["origin"] == "snapshot"
    craft = {c["id"]: c for c in r["craft"]}
    alt = np.linalg.norm(craft["lro"]["track"]["xyz"], axis=1) - 1737.4
    assert 10 < alt.min() and alt.max() < 300
    assert craft["queqiao2"]["method"] == "approximate"
    assert craft["capstone"]["method"] == "not drawn" and "track" not in craft["capstone"]


def test_earth_stays_near_the_prime_meridian():
    # Earth as seen from the Moon (JPL Horizons, ICRF km, JD 2461385.500000000). In the Moon frame
    # it must lie within the libration limits of latitude 0, longitude 0.
    t = (2461385.500000000 - 2440587.5) * 86400 - atlas.TDB_MINUS_UTC
    x, y, z = atlas.icrf_to_moon_fixed([[-69778.0,357076.7,181051.2]], [t])[0]
    assert abs(np.degrees(np.arctan2(y, x))) < 9
    assert abs(np.degrees(np.arcsin(z / np.linalg.norm([x, y, z])))) < 8


def test_check_labels_and_corrections():
    d = client.get("/api/atlas/data").json()
    by = {m["id"]: m for m in d["missions"]}
    assert all(m.get("check") in (None, "checked", "partial") for m in d["missions"] + d["discoveries"])
    assert by["luna-5"]["lat"] == 8.0 and by["luna-5"]["disputed"]
    assert "Hiten_(spacecraft)" in by["hiten"]["source"]
    for n in (14, 15, 16, 17):
        assert f"apollo-{n}-s-ivb-stage" in by
