"""Live feed caching, fallback and sanitising. No network."""
import pytest
import requests
from fastapi.testclient import TestClient

from api.main import app
from data_sources import livefeeds as lf


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("LUNA_LIVE_DIR", str(tmp_path))
    monkeypatch.delenv("LUNA_OFFLINE", raising=False)


class Fake:
    def __init__(self, payload=None):
        self.payload, self.calls = payload, 0

    def get(self, url, **kw):
        self.calls += 1
        if self.payload is None:
            raise requests.ConnectionError("down")
        payload = self.payload

        class R:
            status_code, content = 200, b"{}"

            def json(self):
                return payload
        return R()


NEWS = {"results": [{"title": "t", "url": "javascript:alert(1)", "news_site": "s",
                     "published_at": "2026-01-01T00:00:00Z", "summary": ""}]}


@pytest.mark.parametrize("url", ["javascript:alert(1)", "data:text/html,x", "//host/x", "ftp://a/b", "http://", None,
                                 "https://a.b/ c"])
def test_unsafe_urls_dropped(url):
    assert lf.safe_url(url) is None


def test_safe_url_kept():
    assert lf.safe_url("https://example.org/a?b=1") == "https://example.org/a?b=1"


def test_live_then_cached_without_refetch():
    web = Fake(NEWS)
    first = lf.get("news", web)
    assert first["state"] == "live" and first["data"]["articles"][0]["url"] is None
    assert lf.get("news", web)["state"] == "live" and web.calls == 1


def test_failure_is_reported_and_not_hammered():
    web = Fake()
    out = lf.get("news", web)
    assert out["state"] == "unavailable" and "ConnectionError" in out["error"]
    lf.get("news", web)
    assert web.calls == 1


def test_failure_keeps_previous_value(monkeypatch):
    lf.get("news", Fake(NEWS))
    monkeypatch.setattr(lf, "age_s", lambda s: None if s is None else 10_000)
    out = lf.get("news", Fake())
    assert out["state"] == "stored" and out["data"]["articles"]


def test_offline_uses_snapshot_and_no_network(monkeypatch):
    monkeypatch.setenv("LUNA_OFFLINE", "1")
    web = Fake(NEWS)
    for name in lf.FEEDS:
        out = lf.get(name, web)
        assert out["state"] == ("stored" if name in lf.SNAPSHOT_FEEDS else "unavailable"), name
    assert web.calls == 0


def test_dsn_parser():
    xml = ('<dsn><station friendlyName="Madrid"/><dish name="DSS1" elevationAngle="5">'
           '<downSignal active="true" spacecraft="MRO" band="X" dataRate="10"/>'
           '<target name="MRO" downlegRange="-1" rtlt="4"/></dish></dsn>')
    link = lf.parse_dsn(xml)["links"][0]
    assert link["station"] == "Madrid" and link["down"] and link["range_km"] is None
    with pytest.raises(ValueError):
        lf.parse_dsn("<!DOCTYPE x><dsn/>")


def test_api(monkeypatch):
    monkeypatch.setenv("LUNA_OFFLINE", "1")
    client = TestClient(app)
    assert client.get("/api/feeds/neo").json()["state"] == "stored"
    assert client.get("/api/feeds/nope").status_code == 404
    moon = client.get("/api/feeds/moon").json()["data"]
    assert 0 <= moon["illuminated"] <= 1 and len(moon["next"]) == 4


def test_news_drops_teaching_pages_and_caps_each_site():
    def art(site, url):
        return {"title": "t", "url": url, "news_site": site, "published_at": "2026-12-01T00:00:00Z", "summary": ""}

    rows = [art("NASA", "https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/kite/"),
            art("NASA", "https://www.nasa.gov/aeronautics-stem/soccer/")]
    rows += [art("SpaceNews", f"https://spacenews.com/{i}") for i in range(10)]
    out = lf.parse_news({"results": rows})["articles"]
    assert len(out) == lf.NEWS_PER_SITE and all(a["site"] == "SpaceNews" for a in out)
