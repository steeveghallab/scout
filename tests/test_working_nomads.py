import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import discovery.base as base  # noqa: E402
import discovery.sources.passive.working_nomads as wn  # noqa: E402
from discovery.sources.passive.working_nomads import WorkingNomadsSource  # noqa: E402


def make(tmp_path, max_pages=20):
    return WorkingNomadsSource({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                                "limits": {"max_pages_per_source": max_pages, "stop_search_after_seconds": 300}})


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
    recs = make(tmp_path).fetch(
        {"keywords": ["Jira Administrator", "Product Ops", "Atlassian Consultant"]})
    assert queries == ['"Jira Administrator"', '"Product Ops"', '"Atlassian Consultant"']
    assert [r["id"] for r in recs] == [1, '"Jira Administrator"', '"Product Ops"', '"Atlassian Consultant"']


def paged_site(monkeypatch, pages):
    """A fake site serving `pages` (lists of ids, 50 per full page) in turn; returns the offsets asked."""
    asked = []

    def fake_post(url, json=None, headers=None, timeout=None):
        asked.append(json["from"])
        n = json["from"] // 50
        return Resp(pages[n] if n < len(pages) else [], total=sum(len(p) for p in pages) + 1)

    monkeypatch.setattr(wn.requests, "post", fake_post)
    return asked


def test_working_nomads_reads_every_page_until_an_empty_page(tmp_path, monkeypatch, capsys):
    """Each next page is asked at the next offset of 50 until a page comes back empty; the jobs of every
    page are kept, and the page limit is not reported."""
    pages = [list(range(1, 51)), list(range(51, 101))]
    asked = paged_site(monkeypatch, pages)
    src = make(tmp_path)
    recs = src.fetch({"keywords": ["Product Manager"]})
    assert asked == [0, 50, 100]
    assert [r["id"] for r in recs] == list(range(1, 101))
    assert not src.page_limit_reached
    assert "page limit" not in capsys.readouterr().out


def test_working_nomads_says_so_when_the_page_limit_stops_it(tmp_path, monkeypatch, capsys):
    """With the page limit at 1, the search stops after page 1, and the run is told and prints it."""
    asked = paged_site(monkeypatch, [list(range(1, 51)), list(range(51, 101))])
    src = make(tmp_path, max_pages=1)
    recs = src.fetch({"keywords": ["Product Manager"]})
    assert asked == [0]
    assert len(recs) == 50
    assert src.page_limit_reached
    assert "stopped at the page limit" in capsys.readouterr().out


def test_working_nomads_search_over_its_time_limit_is_stopped_and_the_next_one_runs(tmp_path, monkeypatch, capsys):
    """Each keyword is one search under limits.stop_search_after_seconds: a search still running after it
    stops at its next page, is printed and listed as not fetched, its jobs dropped; the next search runs."""
    now = [1000.0]
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(base.time, "sleep", lambda s: None)
    asked = []

    def fake_post(url, json=None, headers=None, timeout=None):
        query = json["query"]["bool"]["must"]["query_string"]["query"]
        asked.append((query, json["from"]))
        now[0] += 200 if query == '"Product Manager"' else 1
        n = json["from"] // 50
        return Resp([f"{query} {i}" for i in range(n * 50, n * 50 + 50)], total=1000)

    monkeypatch.setattr(wn.requests, "post", fake_post)
    src = make(tmp_path, max_pages=3)
    recs = src.fetch({"keywords": ["Product Manager", "Product Ops"]})
    assert asked == [('"Product Manager"', 0), ('"Product Manager"', 50),
                     ('"Product Ops"', 0), ('"Product Ops"', 50), ('"Product Ops"', 100)]
    assert len(recs) == 150 and all(r["id"].startswith('"Product Ops"') for r in recs)
    assert src.searches_not_fetched[0]["search"] == "'Product Manager'"
    assert "search 'Product Manager' stopped after 300s" in capsys.readouterr().out
