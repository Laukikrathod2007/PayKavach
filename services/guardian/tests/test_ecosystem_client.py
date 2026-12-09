import httpx
import pytest

from guardian.config import settings
from guardian.services import ecosystem


class FakeResponse:
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self._payload = payload or {}

    def json(self):
        return self._payload


@pytest.fixture
def calls(monkeypatch):
    monkeypatch.setattr(settings, "ecosystem_api_url", "http://engine.test")
    ecosystem.clear_cache()
    made = []

    def fake_get(url, timeout):
        made.append(url)
        return FakeResponse(200, {"risk_level": "SAFE"})

    monkeypatch.setattr(ecosystem.httpx, "get", fake_get)
    yield made
    ecosystem.clear_cache()


def test_repeated_lookup_is_served_from_cache(calls):
    assert ecosystem.lookup_recipient("a@oksbi") == {"risk_level": "SAFE"}
    assert ecosystem.lookup_recipient("a@oksbi") == {"risk_level": "SAFE"}
    assert len(calls) == 1


def test_cache_expires(calls, monkeypatch):
    ecosystem.lookup_recipient("a@oksbi")
    monkeypatch.setattr(ecosystem, "CACHE_TTL_SECONDS", 0.0)
    ecosystem.lookup_recipient("a@oksbi")
    assert len(calls) == 2


def test_failures_are_not_cached(monkeypatch):
    monkeypatch.setattr(settings, "ecosystem_api_url", "http://engine.test")
    ecosystem.clear_cache()
    attempts = []

    def failing_get(url, timeout):
        attempts.append(url)
        raise httpx.ConnectError("down")

    monkeypatch.setattr(ecosystem.httpx, "get", failing_get)
    assert ecosystem.lookup_recipient("b@oksbi") is None
    assert ecosystem.lookup_recipient("b@oksbi") is None
    assert len(attempts) == 2


def test_disabled_when_url_empty():
    assert ecosystem.lookup_recipient("a@oksbi") is None
