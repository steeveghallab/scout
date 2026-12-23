"""S13: how many jobs a page of a search asks a site for comes from config/settings.yaml. Fake sites, no network."""
import pytest
import requests

from conftest import with_settings
from discovery.sources.passive.adzuna import AdzunaSource
from discovery.sources.passive.job_room_swiss import JobRoomSwissSource
from discovery.sources.passive.working_nomads import WorkingNomadsSource

PROFILE = {"_name": "SG_test", "keywords": ["Product Ops"], "locations": ["Barcelona, Spain"], "languages": ["en"]}


def _adzuna(ids, total):
    return {"count": total, "results": [{"id": i} for i in ids]}


def _job_room(ids, total):
    return [{"jobAdvertisement": {"id": str(i)}} for i in ids]


def _working_nomads(ids, total):
    return {"hits": {"total": {"value": total}, "hits": [{"_source": {"id": i}} for i in ids]}}


@pytest.mark.parametrize("name, plugin, sent_as, answer", [
    ("adzuna", AdzunaSource, "results_per_page", _adzuna),
    ("job_room_swiss", JobRoomSwissSource, "size", _job_room),
    ("working_nomads", WorkingNomadsSource, "size", _working_nomads),
])
def test_a_search_asks_for_the_page_size_of_the_settings(name, plugin, sent_as, answer, tmp_path, monkeypatch):
    """A site with 5 jobs, page_size 3: each request asks for 3, a full page is followed by the next one, and
    the page of 2 ends the search."""
    asked = []

    def fake_site(url, params=None, json=None, **kwargs):
        size = {**(json or {}), **(params or {})}[sent_as]
        start = len(asked) * size
        asked.append(size)
        resp = requests.Response()
        resp.status_code = 200
        resp.json = lambda: answer(range(1, 6)[start:start + size], 5)
        return resp

    monkeypatch.setattr(requests, "get", fake_site)
    monkeypatch.setattr(requests, "post", fake_site)
    source = plugin(with_settings({
        "cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
        "sources": {"adzuna": {"countries": {"value": ["ES"]}}},
        name: {"page_size": 3, **({"app_id": "id", "app_key": "key"} if name == "adzuna" else {})}}))
    if name == "adzuna":
        source.keywords_today = {"Product Ops": None}
    assert len(source.fetch(PROFILE)) == 5
    assert asked == [3, 3]
