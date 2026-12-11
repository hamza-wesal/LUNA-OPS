from datetime import datetime
import json

import numpy as np
import pytest

from conftest import FIXTURES
from data_sources import celestrak
from data_sources.omm import make_satrec, read_csv
from orbit import service
from space_traffic import service as traffic

EPOCH = "2026-12-09T00:00:00Z"


def test_omm_csv_parsing_and_classification():
    t = service.objects_table()
    i = t["ids"].index("25544")
    assert t["name"][i].startswith("ISS") and t["type"][i] == "PAYLOAD" and t["regime"][i] == "LEO"
    assert t["inc_deg"][i] == pytest.approx(51.63, abs=0.05)
    assert "stations" in t["groups"][i] and "active" in t["groups"][i]
    assert {"ROCKET BODY", "DEBRIS"} <= set(t["type"])
    assert {"Starlink", "OneWeb", "GPS", "GLONASS"} <= set(t["constellation"])
    assert all(len(v) == len(t["ids"]) for v in t.values())


def test_six_digit_ids_preserved_end_to_end():
    ids = service.objects_table()["ids"]
    for cid in ("100000", "101581"):
        assert cid in ids
        assert cid in service.positions(EPOCH)["ids"]
        d = service.object_detail(cid, EPOCH)
        assert d["id"] == cid and d["elements"]["NORAD_CAT_ID"] == cid
    rows = traffic.socrates(min_rel_speed_kms=0)["rows"]
    assert any(len(r["primary_id"]) == 6 or len(r["secondary_id"]) == 6 for r in rows)


def test_synthetic_ids_beyond_alpha5_ceiling_propagate():
    rows = read_csv(FIXTURES / "synthetic_large_ids.csv")
    assert [r["NORAD_CAT_ID"] for r in rows] == ["123456", "799500123", "999999999"]
    sats = [make_satrec(r) for r in rows]
    assert sats[0].satnum == 123456
    assert sats[1].satnum == 0  # documented placeholder
    a, b = (s.sgp4_tsince(90.0) for s in sats[:2])
    assert a[0] == 0 and a[1] == b[1]


def test_unknown_id_raises_keyerror():
    for bad in ("424242", "nonsense"):
        with pytest.raises(KeyError):
            service.object_detail(bad)


def test_all_outputs_are_strict_json():
    station = {"lat": 28.6, "lon": 77.2, "alt_m": 216}
    for obj in (service.catalog_status(), service.objects_table(), service.positions(EPOCH),
                service.object_detail("25544", EPOCH), service.ground_track("25544", EPOCH),
                service.passes("25544", station, EPOCH), service.population_analytics(),
                service.parking_orbit_report(420, 51.6), traffic.socrates(),
                traffic.screen("stations", hours=2, t_utc=EPOCH)):
        json.dumps(obj, allow_nan=False)


class FakeSession:
    def __init__(self, status, body):
        self.status, self.body, self.calls = status, body, 0

    def get(self, url, **kw):
        self.calls += 1
        outer = self

        class Response:
            status_code = outer.status
            content = outer.body
            text = outer.body.decode()
            headers = {}
        return Response()


def test_cache_never_refetches_inside_two_hours(tmp_path, monkeypatch):
    monkeypatch.setenv("LUNA_ORBIT_RAW", str(tmp_path))
    monkeypatch.setattr(celestrak, "DELAY_S", 0.0)
    http = FakeSession(200, b"OBJECT_NAME,NORAD_CAT_ID\nX,1\n")
    assert celestrak.fetch("stations", http).startswith("downloaded")
    assert celestrak.fetch("stations", http).startswith("cached")
    assert http.calls == 1 and celestrak.status_of("stations") == "fresh"
    assert celestrak.read_meta("stations")["bytes"] == len(http.body)


def test_http_error_stops_further_requests(tmp_path, monkeypatch):
    monkeypatch.setenv("LUNA_ORBIT_RAW", str(tmp_path))
    monkeypatch.setattr(celestrak, "DELAY_S", 0.0)
    http = FakeSession(403, b"blocked")
    assert "403" in celestrak.fetch("stations", http)
    assert celestrak.fetch("gnss", http).startswith("skipped")
    assert celestrak.fetch("stations", http).startswith("cached")
    assert http.calls == 1


def test_socrates_rows_are_parsed():
    out = traffic.socrates(min_rel_speed_kms=0)
    assert out["available"] and out["total_rows"] == 8
    ranges = [r["min_range_km"] for r in out["rows"]]
    assert ranges == sorted(ranges) and np.all(np.array(ranges) >= 0)
    assert out["rows"][0]["tca"].endswith("Z") and "T" in out["rows"][0]["tca"]


def test_socrates_hides_colocated_pairs():
    everything = traffic.socrates(min_rel_speed_kms=0)
    filtered = traffic.socrates()
    assert all(r["rel_speed_kms"] >= 0.1 for r in filtered["rows"])
    assert filtered["colocated_hidden"] == sum(r["rel_speed_kms"] < 0.1 for r in everything["rows"])


def test_socrates_upcoming_only_hides_past_encounters(monkeypatch):
    rows = traffic.socrates(min_rel_speed_kms=0)["rows"]
    cut = sorted(r["tca"] for r in rows)[len(rows) // 2]
    now = datetime.fromisoformat(cut.replace("Z", "+00:00"))
    monkeypatch.setattr(traffic.celestrak, "utcnow", lambda: now)
    out = traffic.socrates(min_rel_speed_kms=0, upcoming_only=True)
    assert out["past_hidden"] > 0
    assert all(r["tca"] >= cut[:19] for r in out["rows"])
    assert out["total_rows"] == len(out["rows"]) + out["past_hidden"]
