import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import discovery.sources.passive.working_nomads as wn  # noqa: E402
from discovery.sources.passive.working_nomads import WorkingNomadsSource  # noqa: E402


class Resp:
    status_code = 200

    def __init__(self, ids, total=None):
        self.ids, self.total = ids, len(ids) if total is None else total

    def raise_for_status(self):
        pass

    def json(self):
        return {"hits": {"total": {"value": self.total, "relation": "eq"},
                         "hits": [{"_source": {"id": i, "title": f"Job {i}"}} for i in self.ids]}}


def test_working_nomads_searches_each_profile_keyword(tmp_path, monkeypatch):
    """One search per profile keyword, the keyword as the site's search box quotes it; a job found by
    two keywords is kept once."""
    queries = []

    def fake_post(url, json=None, headers=None, timeout=None):
        query = json["query"]["bool"]["must"]["query_string"]["query"]
        queries.append(query)
        return Resp([1, query])

    monkeypatch.setattr(wn.requests, "post", fake_post)
    recs = WorkingNomadsSource({"cache_dir": str(tmp_path)}).fetch(
        {"keywords": ["Jira Administrator", "Product Ops", "Atlassian Consultant"]})
    assert queries == ['"Jira Administrator"', '"Product Ops"', '"Atlassian Consultant"']
    assert [r["id"] for r in recs] == [1, '"Jira Administrator"', '"Product Ops"', '"Atlassian Consultant"']
