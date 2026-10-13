import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from discovery.sources.passive.jobicy import JobicySource  # noqa: E402


class Resp:
    def __init__(self, jobs):
        self.status_code, self.jobs = 200, jobs

    def raise_for_status(self):
        pass

    def json(self):
        return {"jobs": self.jobs}


def test_jobicy_searches_each_profile_keyword(tmp_path, monkeypatch):
    """One API call per profile keyword, its tag the keyword; a job found by two keywords is kept once."""
    tags = []

    def fake_get(url, params=None, headers=None, timeout=None):
        tags.append(params["tag"])
        return Resp([{"id": 1, "jobTitle": "Shared"}, {"id": params["tag"], "jobTitle": params["tag"]}])

    monkeypatch.setattr(requests, "get", fake_get)
    recs = JobicySource({"cache_dir": str(tmp_path)}).fetch(
        {"keywords": ["Jira Administrator", "Product Ops", "Atlassian Consultant"]})
    assert tags == ["Jira Administrator", "Product Ops", "Atlassian Consultant"]
    assert [r["jobTitle"] for r in recs] == ["Shared", "Jira Administrator", "Product Ops", "Atlassian Consultant"]


def test_jobicy_reads_every_page_at_the_site_maximum(tmp_path, monkeypatch):
    """Each request asks for the API's maximum count (200); the next page is asked with the answer's
    nextCursor until an answer has none, and the jobs of every page are kept."""
    calls = []
    pages = {None: ([{"id": 1}, {"id": 2}], "abc"), "abc": ([{"id": 3}], None)}

    def fake_get(url, params=None, headers=None, timeout=None):
        calls.append(dict(params))
        jobs, cursor = pages[params.get("cursor")]
        resp = Resp(jobs)
        resp.json = lambda: {"jobs": jobs, "nextCursor": cursor}
        return resp

    monkeypatch.setattr(requests, "get", fake_get)
    recs = JobicySource({"cache_dir": str(tmp_path)}).fetch({"keywords": ["Product Ops"]})
    assert calls == [{"count": 200, "tag": "Product Ops"}, {"count": 200, "tag": "Product Ops", "cursor": "abc"}]
    assert [r["id"] for r in recs] == [1, 2, 3]
