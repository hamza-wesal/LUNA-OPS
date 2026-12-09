"""API contract, validation and hardening tests (use the cached real data; no network)."""
import warnings

import pytest

warnings.filterwarnings("ignore", category=DeprecationWarning)
from fastapi.testclient import TestClient  # noqa: E402

from api.main import app  # noqa: E402

client = TestClient(app)


def test_config_and_status():
    assert client.get("/api/config").json()["constellation"]["satellites"]
    s = client.get("/api/orbit/status").json()
    assert s["count"] > 1000 and "SGP4" in s["model"]


def test_object_detail_has_provenance_and_string_id():
    d = client.get("/api/orbit/object/25544").json()
    assert d["id"] == "25544" and d["provenance"]["model"]
    assert client.get("/api/orbit/object/424242").status_code == 404


def test_refresh_requires_custom_header():
    assert client.post("/api/orbit/refresh").status_code == 403


@pytest.mark.parametrize("url", [
    "/api/orbit/passes/25544?lat=95&lon=0",
    "/api/orbit/passes/25544?lat=0&lon=0&alt_m=nan",
    "/api/orbit/positions?t=0001-01-01T00:00:00Z",
    "/api/orbit/parking?alt_km=120&inc_deg=50&ecc=0.5",
    "/api/transfer?parking_alt_km=10",
    "/api/traffic/screen?group=../etc",
])
def test_bad_input_is_rejected(url):
    assert client.get(url).status_code in (400, 422)


def test_bad_bodies_are_rejected():
    assert client.post("/api/rocket/simulate", json={"vehicle": {"stages": [1]}}).status_code == 400
    assert client.post("/api/lunar/coverage", json={"site": {"lat": 1e308, "lon": 0}}).status_code == 400
    assert client.post("/api/lunar/propagate", json={"config": {"satellites": []}}).status_code == 400


def test_foreign_host_header_is_refused():
    assert client.get("/api/config", headers={"host": "evil.example"}).status_code == 400


def test_outputs_path_traversal_blocked():
    assert client.get("/outputs/../configs/mission.json").status_code in (400, 404)
    assert client.get("/outputs/%2e%2e/configs/mission.json").status_code in (400, 404)


def test_internal_errors_do_not_leak_details():
    r = client.post("/api/rocket/simulate", json={"vehicle": {"stages": [{"dry_kg": "x"}]}})
    assert r.status_code in (400, 422) and "Traceback" not in r.text


def test_mission_chain_and_rocket_nominal():
    m = client.get("/api/mission").json()
    ids = [p["id"] for p in m["timeline"]["phases"]]
    assert ids[0] == "ascent" and "rover" in ids
    assert m["summary"]["orbit"]["achieved"]
    assert client.post("/api/rocket/simulate", json={}).json()["orbit"]["achieved"]
