"""Hostile and edge-case requests: every one must be answered quickly with 4xx or a sound 200."""
import json
import warnings

import pytest

warnings.filterwarnings("ignore", category=DeprecationWarning)
from fastapi.testclient import TestClient  # noqa: E402

import api.main as main  # noqa: E402
from lunar_orbit.service import default_constellation  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)
CON = default_constellation()
SAT = CON["satellites"][0]


def post(url, body):
    # json.dumps (not httpx's encoder) so that NaN and huge integers reach the server
    raw = body if isinstance(body, str) else json.dumps(body)
    return client.post(url, content=raw, headers={"content-type": "application/json"})


def con(**change):
    return {**CON, **change}


@pytest.mark.parametrize("url,body", [
    ("/api/rocket/simulate", {"vehicle": 5}),
    ("/api/rocket/simulate", {"vehicle": {"stages": [{"dry_kg": 10 ** 400}]}}),
    ("/api/rocket/simulate", {"target_alt_km": float("nan")}),
    ("/api/lunar/coverage", {"config": 5}),
    ("/api/lunar/coverage", {"config": {"satellites": [1]}}),
    ("/api/lunar/coverage", {"config": con(mask_deg=float("nan"))}),
    ("/api/lunar/coverage", {"config": con(handover_hysteresis_deg=-5)}),
    ("/api/lunar/coverage", {"config": con(j2="false")}),
    ("/api/lunar/coverage", {"config": con(satellites=[dict(SAT, alt_apo_km=1e308)])}),
    ("/api/lunar/propagate", {"config": con(satellites=[dict(SAT, id="\ud800")])}),
    ("/api/lunar/propagate", {"config": con(satellites=[SAT] * 25)}),
    ("/api/rover/plan", {"constellation": 5}),
    ("/api/rover/plan", {"request": [1]}),
    ("/api/rover/plan", {"request": {"weights": [1]}}),
    ("/api/rover/plan", {"request": {"start": [0.5]}}),
    ("/api/rover/plan", {"request": {"start": {"u": 1}}}),
    ("/api/rover/plan", {"request": {"start_utc": 5}}),
    ("/api/rover/plan", {"request": {"hotel_w": -1000}}),
    ("/api/rover/plan", {"request": {"solar_w": float("nan")}}),
    ("/api/rover/plan", {"request": {"speed_mps": 0.011}}),
    ("/api/rover/plan", {"request": {"strategies": "full"}}),
    ("/api/rover/plan", {"request": {"strategies": [{}]}}),
])
def test_bad_body_is_a_client_error(url, body):
    r = post(url, body)
    assert r.status_code == 400, r.text[:200]


@pytest.mark.parametrize("raw", ["[NaN]", "[1]", "{", '"x"', '{"request":' * 3000 + "1" + "}" * 3000])
def test_malformed_json_is_a_client_error(raw):
    for url in ("/api/rocket/simulate", "/api/rover/plan", "/api/lunar/coverage"):
        assert 400 <= post(url, raw).status_code < 500


def test_oversized_body_is_refused():
    assert post("/api/rocket/simulate", {"pad": "x" * 400_000}).status_code == 413


@pytest.mark.parametrize("url", [
    # semi-major-axis altitude 500 km with e = 0.4 has its perigee far below the surface
    "/api/orbit/parking?alt_km=500&inc_deg=50&ecc=0.4",
    "/api/orbit/profile/25544?lat=0&lon=0&start=2026-12-09T01:00:00Z&end=2026-12-09T00:00:00Z",
    "/api/orbit/positions?t=2100-12-31T23:00:00-20:00",
    "/api/orbit/profile/25544?lat=0&lon=0&start=1961-01-01T00:00:00Z&end=2099-01-01T00:00:00Z",
])
def test_silently_wrong_queries_are_refused(url):
    assert client.get(url).status_code == 400


def test_repeated_strategies_run_once():
    r = post("/api/rover/plan", {"request": {"strategies": ["shortest"] * 500}})
    assert r.status_code == 200 and len(r.json()["strategies"]) == 1


def test_start_equals_goal():
    r = post("/api/rover/plan", {"request": {"start": [0.58, 0.74], "goal": [0.58, 0.74]}})
    assert r.status_code == 200
    assert all(s["metrics"]["length_m"] == 0 for s in r.json()["strategies"])


def test_zero_payload_transfer_has_a_failing_ledger():
    r = client.get("/api/transfer?payload_kg=0&remaining_dv_ms=4000")
    assert r.status_code == 200 and not r.json()["ledger"]["closes"]


def test_busy_server_answers_503_and_keeps_serving(monkeypatch):
    monkeypatch.setattr(main, "HEAVY_WAIT_S", 0.05)
    with main._heavy():
        assert post("/api/rocket/simulate", {}).status_code == 503
        assert client.get("/api/config").status_code == 200
    assert post("/api/lunar/propagate", {"duration_h": 1}).status_code == 200


def test_impacting_relay_is_reported_and_never_visible_afterwards():
    sat = {"id": "LOW", "alt_peri_km": 1, "alt_apo_km": 50000, "inc_deg": 52.85, "argp_deg": 90}
    r = post("/api/lunar/coverage", {"config": con(satellites=[sat]), "duration_h": 240, "step_s": 600})
    assert r.status_code == 200
    body = r.json()
    assert [i["id"] for i in body["impacts"]] == ["LOW"]
    hit = body["impacts"][0]["t_s"]
    t = body["timeline"]
    assert all(n == 0 for s, n in zip(t["t_s"], t["visible_count"]) if s >= hit)
