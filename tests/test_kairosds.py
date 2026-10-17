import pytest
import requests

from conftest import with_settings
from discovery import base
import discovery.sources.passive.kairosds as kd
from discovery.sources.passive.kairosds import KairosDsSource

def _card(href, title, category, location, when):
    """One job card as the site shows it: each field after its icon; a field may be missing."""
    fields = "".join(f'<p class="kt-widget4__text"><i class="la {icon}"></i> {text}</p>'
                     for icon, text in (("la-tag", category), ("la-map-marker", location), ("la-clock-o", when))
                     if text)
    return (f'<div class="kt-widget4__info"><a class="kt-widget4__username vb-job-title" href="{href}">'
            f'{title}</a><div style="display: flex">{fields}</div></div>')


_PAGE = ('<html><body><section id="jobs-1">'
         + _card("/administrativa-AbC123xy/", "Administrativa", "Administracion", "Barcelona", "hace 3 dias")
         + "</section></body></html>").encode()
PROFILE = {"locations": ["Barcelona, Spain", "Remote"], "nearby_km": 30}


class Resp:
    headers = {"Content-Type": "text/html; charset=utf-8"}

    def __init__(self, status=200, content=b""):
        self.status_code, self.content, self.text = status, content, content.decode()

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
    with pytest.raises(RuntimeError, match="error: read timed out"):
        src.fetch({})
    assert src.fetch_completed is False


def test_a_list_over_its_time_limit_is_not_asked_for_and_ends_kairosds_in_error(monkeypatch, tmp_path, capsys):
    """P404 (R12, S18): the list page is kairosds' one search; past limits.stop_search_after_seconds before
    its request, no request is sent, the search is printed and listed as not fetched; kairosds, with no
    other search, ends in error and caches nothing."""
    clock = iter(range(0, 10**6, 1000))
    monkeypatch.setattr(base.time, "monotonic", lambda: float(next(clock)))
    asked = []

    def get(url, **kwargs):
        asked.append(url)
        return Resp(200, _PAGE)

    monkeypatch.setattr(kd.requests, "get", get)
    src = make(tmp_path)
    with pytest.raises(RuntimeError, match=r"stopped: time limit 300s"):
        src.fetch({})
    assert asked == []
    assert [s["search"] for s in src.searches_not_fetched] == ["job list"]
    assert "search job list stopped after 300s" in capsys.readouterr().out
    assert not list(tmp_path.glob("*.json"))
    assert src.fetch_completed is False


def test_fields_read_by_their_icon_and_work_mode_from_the_job(tmp_path, monkeypatch):
    """A card with no category keeps its place and date; "Madrid (Híbrido)" is hybrid and dropped for
    Barcelona; "Remoto" is remote and kept."""
    page = ('<html><body><section id="jobs-1">'
            + _card("/cloud-engineer-ai-AbC123xy/", "Cloud Engineer AI", "", "Remoto", "hace 8 horas")
            + _card("/scrum-master-DeF456zw/", "Scrum Master", "Agile", "Madrid (Híbrido)", "hace 8 días")
            + "</section></body></html>").encode()
    monkeypatch.setattr(kd.requests, "get", lambda *a, **k: Resp(200, page))
    src = make(tmp_path)
    src._fetch_description = lambda url, selector=None: "Proyecto para cliente del sector banca."
    remote, hybrid = [src.normalize(r) for r in src.fetch({})]

    assert (remote["location"], remote["remote"], remote["tags"]) == ("Remoto", True, ["remote"])
    assert remote["raw_data"]["date_raw"] == "hace 8 horas"
    assert src._matches_profile(remote, PROFILE)

    assert (hybrid["location"], hybrid["remote"], hybrid["tags"]) == ("Madrid (hybrid)", False, ["hybrid", "Agile"])
    assert not src._matches_profile(hybrid, PROFILE)


def test_the_list_and_job_pages_are_spaced_as_the_wait_list_says(monkeypatch, tmp_path):
    """P145 (R11, S8): the list, then each job page, on the same host: each request waits the source's
    wait_seconds."""
    now = [1000.0]
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(base.time, "sleep", lambda seconds: now.__setitem__(0, now[0] + seconds))
    page = ('<html><body><section id="jobs-1">'
            + _card("/administrativa-AbC123xy/", "Administrativa", "Administracion", "Barcelona", "hace 3 dias")
            + _card("/scrum-master-DeF456zw/", "Scrum Master", "Agile", "Remoto", "hace 8 dias")
            + "</section></body></html>").encode()
    asked = []

    def get(url, **kwargs):
        asked.append(now[0])
        return Resp(200, page)

    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(KairosDsSource, "_matches_profile", lambda self, job, profile: True)
    src = KairosDsSource(with_settings({"cache_dir": str(tmp_path), "sources": {"kairosds": {"wait_seconds": 3}}}))
    src.run({"_name": "SG_test", "languages": ["es"]})
    assert asked == [1000, 1003, 1006]
