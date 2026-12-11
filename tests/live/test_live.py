"""Space weather parsing and states, and catalogue auto-refresh. Offline: fixtures are excerpts of
real NOAA SWPC responses retrieved 2026-12-11."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests

from data_sources import autorefresh, celestrak, swpc

FIXTURES = Path(__file__).parent / "fixtures"


def load(name):
    return json.loads((FIXTURES / f"{name}.json").read_text())


class Response:
    def __init__(self, payload, status=200):
        self.payload, self.status_code = payload, status

    def json(self):
        return self.payload


class Server:
    def __init__(self, broken=(), down=False):
        self.broken, self.down, self.calls = broken, down, 0

    def get(self, url, **_):
        self.calls += 1
        if self.down:
            raise requests.ConnectionError("no route")
        name = next(n for n, (path, _) in swpc.FEEDS.items() if url.endswith(path))
        return Response(None, 503) if name in self.broken else Response(load(name))


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    def blocked(*a, **k):
        raise AssertionError("tests must not use the network")

    monkeypatch.setattr(requests, "get", blocked)
    monkeypatch.setattr(requests.Session, "request", blocked)
    monkeypatch.setenv("LUNA_LIVE_DIR", str(tmp_path))
    monkeypatch.delenv("LUNA_OFFLINE", raising=False)


def age_cache(seconds):
    cache = json.loads(swpc.cache_file().read_text())
    then = celestrak.iso(datetime.now(timezone.utc) - timedelta(seconds=seconds))
    for entry in cache.values():
        entry.update(retrieved_utc=then, last_attempt_utc=then)
    swpc.cache_file().write_text(json.dumps(cache))


def test_parsers_read_real_responses():
    assert swpc.parse_kp(load("kp"))["kp"] == pytest.approx(0.67)
    assert swpc.parse_scales(load("scales")) == {"R": 0, "S": 0, "G": 0}
    assert swpc.parse_wind(load("wind"))["speed_kms"] == 391
    assert swpc.parse_mag(load("mag"))["bz_nt"] == 5
    protons = swpc.parse_protons(load("protons"))
    assert 0 < protons["flux_pfu"] < 10 and protons["time_utc"].endswith("Z")
    assert swpc.parse_xray(load("xray"))["current_class"] == "B5.1"
    alerts = swpc.parse_alerts(load("alerts"), now=datetime(2026, 12, 11, 12, tzinfo=timezone.utc))
    assert alerts and "ALERT" in alerts[0]["headline"]


def test_old_alerts_are_dropped():
    assert swpc.parse_alerts(load("alerts"), now=datetime(2027, 6, 1, tzinfo=timezone.utc)) == []


@pytest.mark.parametrize("flux,level", [(0.2, "quiet"), (10, "caution"), (99, "caution"), (100, "hold")])
def test_radiation_levels(flux, level):
    now = celestrak.iso(datetime.now(timezone.utc))
    assert swpc.surface_conditions({"flux_pfu": flux, "time_utc": now})["level"] == level


def test_old_or_missing_measurement_is_unknown_not_quiet():
    assert swpc.surface_conditions(None)["level"] == "unknown"
    assert swpc.surface_conditions({"flux_pfu": 0.1, "time_utc": "2020-01-01T00:00:00Z"})["level"] == "unknown"


def test_live_then_rate_limited_then_cached():
    server = Server()
    assert swpc.conditions(server)["state"] == "live"
    first = server.calls
    swpc.conditions(server)
    assert server.calls == first  # inside the minimum interval
    age_cache(3600)
    assert swpc.conditions(Server(down=True))["state"] == "offline"


def test_offline_keeps_old_values_and_stops_after_one_timeout():
    swpc.conditions(Server())
    age_cache(3600)
    down = Server(down=True)
    result = swpc.conditions(down)
    assert down.calls == 1
    assert result["feeds"]["wind"]["state"] == "offline"
    assert result["feeds"]["wind"]["value"]["speed_kms"] == 391


def test_never_fetched_is_unavailable():
    result = swpc.conditions(Server(down=True))
    assert result["state"] == "unavailable" and result["surface"]["level"] == "unknown"
    assert all(f["value"] is None for f in result["feeds"].values())


def test_one_broken_feed_does_not_hide_the_others():
    result = swpc.conditions(Server(broken=("kp",)))
    assert result["state"] == "partial"
    assert result["feeds"]["kp"]["state"] == "unavailable"
    assert result["feeds"]["wind"]["state"] == "live"


def test_offline_mode_never_calls_out_and_never_says_live(monkeypatch):
    swpc.conditions(Server())
    monkeypatch.setenv("LUNA_OFFLINE", "1")
    server = Server()
    assert swpc.conditions(server)["state"] == "cached" and server.calls == 0


def test_seed_copies_missing_and_newer_snapshots_only(tmp_path):
    source, live = tmp_path / "src", tmp_path / "live"
    source.mkdir()

    def put(folder, text, stamp):
        (folder / "a.csv").write_text(text)
        (folder / "a.csv.meta.json").write_text(json.dumps({"retrieved_utc": stamp}))

    put(source, "old", "2026-01-01T00:00:00Z")
    autorefresh.seed(source, live)
    assert (live / "a.csv").read_text() == "old"
    put(live, "downloaded", "2026-03-01T00:00:00Z")
    autorefresh.seed(source, live)
    assert (live / "a.csv").read_text() == "downloaded"
    put(source, "pulled", "2026-06-01T00:00:00Z")
    autorefresh.seed(source, live)
    assert (live / "a.csv").read_text() == "pulled"


def test_auto_refresh_pauses_after_an_http_error(monkeypatch, tmp_path):
    monkeypatch.setenv("LUNA_ORBIT_RAW", str(tmp_path))
    calls = []

    def refresh(force):
        calls.append(force)
        return {"stale": False}

    autorefresh.check_once(refresh)
    assert calls == [False]
    (tmp_path / "_cooldown.json").write_text("{}")
    assert "paused" in autorefresh.check_once(refresh) and calls == [False]


def test_auto_refresh_survives_failures(monkeypatch, tmp_path):
    monkeypatch.setenv("LUNA_ORBIT_RAW", str(tmp_path))

    def refresh(force):
        raise OSError("disk full")

    assert "stored copy" in autorefresh.check_once(refresh)


def test_endpoint(monkeypatch):
    from fastapi.testclient import TestClient

    from api.main import app

    monkeypatch.setenv("LUNA_OFFLINE", "1")
    body = TestClient(app).get("/api/spaceweather").json()
    assert body["state"] == "unavailable" and body["source"]["url"].startswith("https://")
