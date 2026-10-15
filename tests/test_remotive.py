import sys
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import discovery.sources.passive.remotive as rm  # noqa: E402
from discovery.sources.passive.remotive import RemotiveSource  # noqa: E402


class Resp:
    def __init__(self, status=200, body=None):
        self.status_code, self._body = status, body or {}

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


def make(tmp_path):
    return RemotiveSource({"cache_dir": str(tmp_path)})


def test_a_fetch_that_read_every_category_is_marked_complete(tmp_path, monkeypatch):
    monkeypatch.setattr(rm.requests, "get", lambda *a, **k: Resp(200, {"jobs": [{"id": 1}]}))
    src = make(tmp_path)
    src.fetch({})
    assert src.fetch_completed is True


def test_asks_each_category_with_no_limit(tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(rm.requests, "get", lambda *a, **k: asked.append(k["params"]) or Resp(200, {"jobs": []}))
    make(tmp_path).fetch({})
    assert [p.get("category") for p in asked] == rm._CATEGORIES
    assert all("limit" not in p for p in asked)


def test_a_failed_request_leaves_the_fetch_not_complete(tmp_path, monkeypatch):
    monkeypatch.setattr(rm.requests, "get", lambda *a, **k: Resp(500))
    src = make(tmp_path)
    with pytest.raises(requests.HTTPError):
        src.fetch({})
    assert src.fetch_completed is False
