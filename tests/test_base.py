"""R10: run_search (base.py). Fake source, no network."""
import importlib.util
from pathlib import Path

from conftest import with_settings
from discovery.base import BaseSource

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts" / "run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)


class _PagedSearches(BaseSource):
    """One search per (what, pages); a page is its titles, or the error the site answers instead."""
    SEARCHES = (("'Product Ops' in Barcelona", (["Ops 1", "Ops 2"], ValueError("site answered 404"))),
                ("'Jira' in Barcelona", (["Jira 1"],)))

    def fetch(self, profile):
        jobs = []
        for what, pages in self.SEARCHES:
            read = []
            found = self.run_search(what, lambda p=pages, r=read: self._search(p, r), jobs_of=lambda f: f, read=read)
            jobs += found or []
        self._save_cache(jobs)
        self.mark_fetch_complete()
        return jobs

    def _search(self, pages, read):
        for page in pages:
            if isinstance(page, Exception):
                raise page
            read += [{"title": t} for t in page]
        return read

    def normalize(self, raw):
        return {"title": raw["title"], "external_id": raw["title"], "company_name": "Acme",
                "url": f"https://site.com/{raw['title']}", "description": "The ad."}

    def _matches_profile(self, normalized, profile):
        return True


def test_a_search_that_fails_after_some_pages_keeps_their_jobs(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(rj, "_load_plugin", lambda name: (None, _PagedSearches))
    config = with_settings({"cache_dir": str(tmp_path / "cache"),
                            "waits": {"pause_between_requests_seconds": 0}, "limits": {"stop_search_after_seconds": 300}})
    result_path = tmp_path / "fake.json"
    rj.run_worker("fake", config, {"_name": "SG_test"}, None, False, result_path)

    outcome = rj.source_outcome(result_path, returncode=0)

    assert outcome["status"] == "PARTIAL"
    assert [j["title"] for j in outcome["jobs"]] == ["Ops 1", "Ops 2", "Jira 1"]
    assert outcome["searches_not_fetched"] == [{"search": "'Product Ops' in Barcelona",
                                                "reason": "error: site answered 404"}]
    assert outcome["fetch_completed"] is False
    assert not list((tmp_path / "cache").glob("*.json")), "a fetch with a failed search is cached"
    assert "the 2 jobs of the pages read kept" in capsys.readouterr().out


class _PageSaysHybrid(BaseSource):
    """Remote jobs on the list; the job page of those named "hybrid" says the job is hybrid."""

    def fetch(self, profile):
        return [{"title": t, "city": c} for t, c in (("Remote Madrid", "Madrid"), ("hybrid Madrid", "Madrid"),
                                                      ("hybrid Barcelona", "Barcelona"))]

    def normalize(self, raw):
        hybrid = not self._defer_details and "hybrid" in raw["title"]   # known once the job page is loaded
        return {"title": raw["title"], "external_id": raw["title"], "company_name": "Acme", "url": "https://site.com/1",
                "location": raw["city"] + (" (hybrid)" if hybrid else ""), "remote": not hybrid}


def test_a_job_whose_page_says_hybrid_far_away_is_dropped(tmp_path):
    """S33 (§3): the keep filter runs again once the job page is loaded: a job remote on the list whose page
    says hybrid, farther than nearby_km, is dropped; a hybrid job within reach is kept."""
    source = _PageSaysHybrid(with_settings({"cache_dir": str(tmp_path)}))
    jobs = source.run({"locations": ["Barcelona, Spain", "Remote"], "nearby_km": 30, "languages": ["en"]})
    assert [j["title"] for j in jobs] == ["Remote Madrid", "hybrid Barcelona"]
