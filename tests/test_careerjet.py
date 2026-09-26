import sys
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import discovery.sources.passive.careerjet as cj  # noqa: E402
from discovery.sources.passive.careerjet import CareerjetSource  # noqa: E402


class Resp:
    def __init__(self, status=200, body=None, text=""):
        self.status_code, self._body, self.text = status, body or {}, text

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


def make(tmp_path, **extra):
    return CareerjetSource({"cache_dir": str(tmp_path), "network": {"scraper_delay_seconds": 0},
                            "careerjet": {"api_key": "k", **extra}})


def job(n):
    return {"title": f"Admin {n}", "url": f"https://x/{n}", "company": "C", "locations": "Barcelona"}


def test_asks_for_spain_and_the_profile_location_per_keyword(tmp_path, monkeypatch):
    calls = []

    def fake_get(url, params=None, headers=None, timeout=None):
        calls.append(params)
        return Resp(200, {"jobs": [job(len(calls))], "pages": 1})

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(cj.time, "sleep", lambda s: None)
    recs = make(tmp_path).fetch({"keywords": ["administrativa", "secretaria"], "locations": ["Remote", "Barcelona"]})
    assert len(recs) == 2
    assert [c["keywords"] for c in calls] == ["administrativa", "secretaria"]   # one query per keyword
    assert all(c["locale_code"] == "es_ES" and c["location"] == "Barcelona" for c in calls)


def test_locale_can_be_changed_in_the_config(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(requests, "get", lambda *a, **k: seen.append(k["params"]) or Resp(200, {"jobs": [], "pages": 1}))
    make(tmp_path, locale_code="en_GB").fetch({"keywords": ["a"], "locations": ["Remote"]})
    assert seen[0]["locale_code"] == "en_GB" and "location" not in seen[0]


def test_pages_stop_when_no_new_job(tmp_path, monkeypatch):
    pages = []

    def fake_get(url, params=None, **kw):
        pages.append(params["page"])
        return Resp(200, {"jobs": [job(1)], "pages": 10})   # a site repeating page 1

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(cj.time, "sleep", lambda s: None)
    assert len(make(tmp_path).fetch({"keywords": ["a"]})) == 1
    assert pages == [1, 2]


def test_403_explains_the_ip_whitelist(tmp_path, monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: Resp(403, text='{"error":"Unauthorized access from IP 1.2.3.4"}'))
    with pytest.raises(RuntimeError, match="whitelist"):
        make(tmp_path).fetch({"keywords": ["a"]})


def test_no_api_key_runs_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: pytest.fail("no request expected"))
    assert CareerjetSource({"cache_dir": str(tmp_path)}).fetch({"keywords": ["a"]}) == []
