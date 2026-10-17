"""P241: tecnoempleo searches each profile keyword with the site's own search (?te=<keyword>).
Fake site, no network."""
import requests

from conftest import with_settings
from discovery.sources.passive import tecnoempleo


class _Response:
    status_code = 200

    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        pass


def _page(job_ids):
    cards = "".join(f'<div><h3><a href="https://www.tecnoempleo.com/job/rf-{i}">job {i}</a></h3></div>'
                    for i in job_ids)
    return _Response(f"<html><body>{cards}</body></html>")


# Each keyword: 2 pages of jobs, then an empty page. Job "ab" is found by both keywords.
SITE = {
    ("administrativa", 1): ["a1", "ab"], ("administrativa", 2): ["a2"],
    ("recursos humanos", 1): ["c1", "ab"], ("recursos humanos", 2): ["c2"],
}


def test_tecnoempleo_searches_each_profile_keyword(monkeypatch, tmp_path):
    searches = []

    def fake_get(url, params=None, **kwargs):
        assert url == tecnoempleo._SEARCH_URL
        params = params or {}
        key = (params.get("te"), params.get("pagina", 1))
        searches.append(key)
        return _page(SITE.get(key, []))

    monkeypatch.setattr(requests, "get", fake_get)
    source = tecnoempleo.TecnoempleoSource(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 5},
                                                          "waits": {"pause_between_requests_seconds": 0}}))
    records = source.fetch({"_name": "SG_test", "keywords": ["administrativa", "recursos humanos"]})

    assert searches == [("administrativa", 1), ("administrativa", 2), ("administrativa", 3),
                        ("recursos humanos", 1), ("recursos humanos", 2), ("recursos humanos", 3)]
    assert sorted(r["external_id"] for r in records) == ["a1", "a2", "ab", "c1", "c2"]
