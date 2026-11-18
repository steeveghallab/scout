"""P122: jobgether searches each profile keyword with the site's own search (/search-offers/<page>?keyword=<word>).
Fake site, no network."""
import requests

from conftest import with_settings
from discovery.sources.passive import jobgether


class _Response:
    def __init__(self, text, redirected=False):
        self.text = text
        self.content = text.encode("utf-8")
        self.headers = {"Content-Type": "text/html; charset=utf-8"}
        self.history = [object()] if redirected else []

    def raise_for_status(self):
        pass


def _card(i, title="Jira Administrator"):
    return (f'<div class="group"><a href="/offer/{i:x}-slug">{title}</a>'
            f'<p class="text-muted-foreground">Co {i}</p></div>')


def _page(ids, title="Jira Administrator"):
    return _Response("".join(_card(i, title) for i in ids))


# Each keyword: 2 pages, then the 3rd redirects back to page 1 (no more pages). Job 0x99 is found by both keywords.
SITE = {
    ("Jira Administrator", 1): _page([0x11, 0x99]), ("Jira Administrator", 2): _page([0x12]),
    ("Jira Administrator", 3): _Response("", redirected=True),
    ("Product Ops", 1): _page([0x21, 0x99]), ("Product Ops", 2): _page([0x22]),
    ("Product Ops", 3): _Response("", redirected=True),
}


def test_jobgether_searches_each_profile_keyword(monkeypatch, tmp_path):
    searches = []

    def fake_get(url, params=None, headers=None, timeout=None):
        page = int(url.rsplit("/", 1)[-1])
        searches.append((params["keyword"], page))
        return SITE[(params["keyword"], page)]

    monkeypatch.setattr(requests, "get", fake_get)
    source = jobgether.JobgetherSource(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 5},
                                                       "waits": {"pause_between_requests_seconds": 0}}))
    records = source.fetch({"_name": "SG_test", "keywords": ["Jira Administrator", "Product Ops"]})

    assert searches == [("Jira Administrator", 1), ("Jira Administrator", 2), ("Jira Administrator", 3),
                        ("Product Ops", 1), ("Product Ops", 2), ("Product Ops", 3)]
    assert sorted(r["external_id"] for r in records) == sorted(f"{i:x}" for i in (0x11, 0x12, 0x21, 0x22, 0x99))


def test_jobgether_stops_a_search_at_the_page_limit(monkeypatch, tmp_path, capsys):
    """P122 (R5): a keyword with more pages than limits.max_pages_per_source stops there, reported once;
    the fetch is not complete."""
    def fake_get(url, params=None, headers=None, timeout=None):
        page = int(url.rsplit("/", 1)[-1])
        return _page([0x10 + page])

    monkeypatch.setattr(requests, "get", fake_get)
    source = jobgether.JobgetherSource(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 2},
                                                       "waits": {"pause_between_requests_seconds": 0}}))
    records = source.fetch({"_name": "SG_test", "keywords": ["Jira Administrator"]})

    assert sorted(r["external_id"] for r in records) == ["11", "12"]
    assert source.page_limit_reached
    assert capsys.readouterr().out.count("stopped at the page limit") == 1
    assert not source.fetch_completed


def test_jobgether_stops_a_search_on_an_empty_page(monkeypatch, tmp_path):
    """P122 (R5): a page with no card ends the search even before a redirect would; no page limit reached."""
    site = {1: _page([0x30]), 2: _Response(""), 3: _page([0x31])}

    def fake_get(url, params=None, headers=None, timeout=None):
        return site[int(url.rsplit("/", 1)[-1])]

    monkeypatch.setattr(requests, "get", fake_get)
    source = jobgether.JobgetherSource(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 5},
                                                       "waits": {"pause_between_requests_seconds": 0}}))
    records = source.fetch({"_name": "SG_test", "keywords": ["Jira Administrator"]})

    assert [r["external_id"] for r in records] == ["30"]
    assert not source.page_limit_reached
    assert source.fetch_completed
