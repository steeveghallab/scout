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
