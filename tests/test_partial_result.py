"""R10: a source killed, crashed or ended in error keeps the jobs of its ended searches and lists
the searches not fetched (S19). Fake source, no network."""
import importlib.util
import json
from pathlib import Path

import pytest

from conftest import with_settings
from discovery.base import BaseSource

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts/run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)


class _Searches(BaseSource):
    """One search per (what, titles); titles None = the source's process is killed during that search."""
    SEARCHES = (("'Product Ops' in Barcelona", ["Ops 1", "Ops 2 drop"]),
                ("'Jira' in Barcelona", ["Jira 1"]),
                ("'Agile' in Spain", None))

    def fetch(self, profile):
        jobs = []
        for what, titles in self.SEARCHES:
            found = self.run_search(what, lambda t=titles: self._search(t), jobs_of=lambda found: found)
            jobs += found or []
        self._save_cache(jobs)
        self.mark_fetch_complete()
        return jobs

    def _search(self, titles):
        if titles is None:
            raise SystemExit("killed")   # a killed process stops here: nothing after it runs
        if isinstance(titles, Exception):
            raise titles
        return [{"title": t} for t in titles]

    def normalize(self, raw):
        return {"title": raw["title"], "external_id": raw["title"], "company_name": "Acme",
                "url": f"https://site.com/{raw['title']}", "description": "The ad."}

    def _matches_profile(self, normalized, profile):
        return "drop" not in normalized["title"]


class _OneSearchFails(_Searches):
    SEARCHES = (("'Product Ops' in Barcelona", ValueError("site answered 500")),
                ("'Jira' in Barcelona", ["Jira 1"]))


def run_worker(tmp_path, monkeypatch, cls):
    monkeypatch.setattr(rj, "_load_plugin", lambda name: (None, cls))
    config = with_settings({"cache_dir": str(tmp_path / "cache"),
                            "waits": {"pause_between_requests_seconds": 0}, "limits": {"stop_search_after_seconds": 300}})
    result_path = tmp_path / "fake.json"
    rj.run_worker("fake", config, {"_name": "SG_test"}, None, False, result_path)
    return result_path


def test_jobs_of_ended_searches_are_kept_when_the_source_is_killed(tmp_path, monkeypatch):
    with pytest.raises(SystemExit):
        run_worker(tmp_path, monkeypatch, _Searches)
    result_path = tmp_path / "fake.json"
    assert not result_path.exists()

    outcome = rj.source_outcome(result_path, returncode=1)

    assert outcome["status"] == "PARTIAL"
    assert [j["title"] for j in outcome["jobs"]] == ["Ops 1", "Jira 1"]   # keep filter applied
    assert all(j["dedup_hash"] for j in outcome["jobs"])
    assert len(outcome["searches_not_fetched"]) == 1
    assert outcome["searches_not_fetched"][0]["search"] == "'Agile' in Spain"
    assert "stopped without a result" in outcome["searches_not_fetched"][0]["reason"]
    assert outcome["fetch_completed"] is False
    assert not list((tmp_path / "cache").glob("*.json")), "a killed fetch is cached"

    # added to today's file: the source's earlier jobs of the day stay
    today = tmp_path / "jobs_today.json"
    today.write_text(json.dumps([{"source": "fake", "profile": "SG_test", "title": "Earlier",
                                  "dedup_hash": "earlier"}]), encoding="utf-8")
    jobs = [{**j, "source": "fake", "profile": "SG_test"} for j in outcome["jobs"]]
    rj.write_today(today, jobs, {"save_retry_seconds": 0}, replace=outcome["status"] != "PARTIAL")
    saved = json.loads(today.read_text(encoding="utf-8"))
    assert sorted(j["title"] for j in saved) == ["Earlier", "Jira 1", "Ops 1"]


def test_search_error_is_reported_and_the_next_search_runs(tmp_path, monkeypatch, capsys):
    result_path = run_worker(tmp_path, monkeypatch, _OneSearchFails)

    outcome = rj.source_outcome(result_path, returncode=0)

    assert outcome["status"] == "PARTIAL"
    assert [j["title"] for j in outcome["jobs"]] == ["Jira 1"]
    assert outcome["searches_not_fetched"] == [{"search": "'Product Ops' in Barcelona",
                                    "reason": "error: site answered 500"}]
    assert outcome["fetch_completed"] is False
    assert not list((tmp_path / "cache").glob("*.json")), "a fetch with a failed search is cached"
    assert "site answered 500" in capsys.readouterr().out

    status_path = tmp_path / "run_status.json"
    rj._record_status(status_path, "fake", outcome["status"], 1, 1.0, outcome["note"], outcome["searches_not_fetched"])
    assert json.loads(status_path.read_text(encoding="utf-8"))["fake"]["searches_not_fetched"] == outcome["searches_not_fetched"]
    rj.print_searches_not_fetched([("fake", s) for s in outcome["searches_not_fetched"]])
    out = capsys.readouterr().out
    assert "Searches not fetched" in out and "'Product Ops' in Barcelona" in out and "site answered 500" in out


class _EverySearchFails(_Searches):
    SEARCHES = (("'Product Ops' in Barcelona", ValueError("site answered 400")),
                ("'Jira' in Barcelona", ValueError("site answered 400")))


def test_a_source_whose_searches_failed_with_no_job_ends_err(tmp_path, monkeypatch):
    """S30 (R10): a source that kept no job and had a search not fetched ends ERR, not PARTIAL."""
    result_path = run_worker(tmp_path, monkeypatch, _EverySearchFails)

    outcome = rj.source_outcome(result_path, returncode=0)

    assert outcome["status"] == "ERR"
    assert outcome["jobs"] == []
    assert outcome["error"] and "0 jobs" in outcome["error"]
    assert [s["search"] for s in outcome["searches_not_fetched"]] == ["'Product Ops' in Barcelona",
                                                                      "'Jira' in Barcelona"]
    assert outcome["fetch_completed"] is False
    assert not list((tmp_path / "cache").glob("*.json")), "a fetch with failed searches is cached"


class _FiveJobs(_Searches):
    """One search finding 5 jobs, each with its job page to open for its description."""
    SEARCHES = (("'Product Ops' in Barcelona", [f"Ops {i}" for i in range(5)]),)
    opened: list

    def normalize(self, raw):
        return {**super().normalize(raw), "description": self._fetch_description(f"https://site.com/{raw['title']}")}

    def _fetch_description_uncached(self, url, selector=None):
        self.opened.append(url)
        return "The ad."


def test_the_partial_file_stops_at_max_jobs_per_source(tmp_path):
    """S26 (R6): with max_jobs_per_source, the jobs of an ended search are prepared for the partial file only up
    to that many kept jobs: no job page opened past them."""
    source = _FiveJobs(with_settings({"cache_dir": str(tmp_path), "limits": {"stop_search_after_seconds": 300}}))
    source.opened = []
    source.partial_path = tmp_path / "fake.partial.json"
    jobs = source.run({"_name": "SG_test", "max_jobs_per_source": 2})
    assert [j["title"] for j in jobs] == ["Ops 0", "Ops 1"]
    assert source.opened == ["https://site.com/Ops 0", "https://site.com/Ops 1"]
    partial = json.loads(source.partial_path.read_text(encoding="utf-8"))
    assert [j["title"] for j in partial["jobs"]] == ["Ops 0", "Ops 1"]
