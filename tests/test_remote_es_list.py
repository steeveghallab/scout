"""P201: remote_es_list searches each profile keyword with the site's own search (/api/jobs?q=<keyword>).
Fake site, no network."""
import requests

from conftest import with_settings
from discovery.sources.passive import remote_es_list


class _Response:
    status_code = 200

    def __init__(self, data):
        self._data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self._data


def _page(job_ids, has_more):
    cards = "".join(f'<article class="job-row" data-href="/job-{i}"><h3>Job {i}</h3></article>' for i in job_ids)
    return _Response({"html": cards, "hasMore": has_more})


# Each keyword: 2 pages, then hasMore false. Job 99 is found by both keywords. No title holds a keyword.
SITE = {
    ("administrativa", 1): _page([11, 99], True), ("administrativa", 2): _page([12], False),
    ("recursos humanos", 1): _page([21, 99], True), ("recursos humanos", 2): _page([22], False),
}


def test_remote_es_list_searches_each_profile_keyword(monkeypatch, tmp_path):
    searches = []

    def fake_get(url, params=None, **kwargs):
        assert url == remote_es_list._API_URL
        key = (params["q"], params["page"])
        searches.append(key)
        return SITE[key]

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(remote_es_list, "_spellings", lambda keyword: [keyword])   # spellings: the test below
    source = remote_es_list.RemoteEsListSource(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 5},
                                                              "waits": {"pause_between_requests_seconds": 0}}))
    records = source.fetch({"_name": "SG_test", "keywords": ["administrativa", "recursos humanos"]})

    assert searches == [("administrativa", 1), ("administrativa", 2), ("recursos humanos", 1), ("recursos humanos", 2)]
    assert sorted(r["external_id"] for r in records) == ["11", "12", "21", "22", "99"]


# P443: the site's search matches the exact capital letters. Job 99 is found by every spelling.
CASE_SITE = {
    ("project manager", 1): _page([31, 99], False), ("Project Manager", 1): _page([32, 99], False),
    ("SAFe", 1): _page([41], False), ("safe", 1): _page([42], False), ("Safe", 1): _page([43, 99], False),
}


def test_remote_es_list_also_searches_lower_case_and_capitalised(monkeypatch, tmp_path):
    searches = []

    def fake_get(url, params=None, **kwargs):
        key = (params["q"], params["page"])
        searches.append(key)
        return CASE_SITE[key]

    monkeypatch.setattr(requests, "get", fake_get)
    source = remote_es_list.RemoteEsListSource(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 5},
                                                              "waits": {"pause_between_requests_seconds": 0}}))
    records = source.fetch({"_name": "SG_test", "keywords": ["project manager", "SAFe"]})

    assert [q for q, _ in searches] == ["project manager", "Project Manager", "SAFe", "safe", "Safe"]
    assert sorted(r["external_id"] for r in records) == ["31", "32", "41", "42", "43", "99"]
