from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def offline_cache(monkeypatch):
    """Point the services at the committed excerpts and forbid network access."""
    import requests

    def blocked(*a, **k):
        raise AssertionError("tests must not use the network")

    monkeypatch.setenv("LUNA_ORBIT_RAW", str(FIXTURES / "cache"))
    monkeypatch.setattr(requests, "get", blocked)
    monkeypatch.setattr(requests.Session, "request", blocked)
