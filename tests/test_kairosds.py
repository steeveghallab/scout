import pytest
import requests

from conftest import with_settings
import discovery.sources.passive.kairosds as kd
from discovery.sources.passive.kairosds import KairosDsSource

_PAGE = b"""<html><body><section id="jobs-1">
<div class="kt-widget4__info"><a href="/administrativa-AbC123xy/">Administrativa</a>
<span>Administracion</span><span>Barcelona</span><span>hace 3 dias</span></div>
</section></body></html>"""


class Resp:
    def __init__(self, status=200, content=b""):
        self.status_code, self.content = status, content

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


def make(tmp_path):
    return KairosDsSource(with_settings({"cache_dir": str(tmp_path)}))


def test_a_fetch_that_read_the_page_is_marked_complete(tmp_path, monkeypatch):
    monkeypatch.setattr(kd.requests, "get", lambda *a, **k: Resp(200, _PAGE))
    src = make(tmp_path)
    records = src.fetch({})
    assert [r["title"] for r in records] == ["Administrativa"]
    assert src.fetch_completed is True


def test_a_timed_out_request_is_an_error_and_leaves_the_fetch_not_complete(tmp_path, monkeypatch):
    def timeout(*a, **k):
        raise requests.exceptions.Timeout("read timed out")
    monkeypatch.setattr(kd.requests, "get", timeout)
    src = make(tmp_path)
    with pytest.raises(requests.exceptions.Timeout):
        src.fetch({})
    assert src.fetch_completed is False
