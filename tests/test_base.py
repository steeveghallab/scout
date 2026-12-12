"""R10: run_search (base.py). Fake source, no network."""
import importlib.util
from pathlib import Path

import pytest
import requests
import urllib3

from conftest import with_settings
import discovery.base as base
from discovery.base import BaseSource

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts/run_jobs.py")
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


# ── a lost connection (P555) ──────────────────────────────────────────────────


def _lost(sent: bool) -> requests.ConnectionError:
    if sent:
        return requests.ConnectionError(urllib3.exceptions.ProtocolError("Connection aborted.", ConnectionResetError()))
    return requests.ConnectionError(urllib3.exceptions.MaxRetryError(
        None, "https://site.com/", urllib3.exceptions.NewConnectionError(None, "Failed to establish a new connection")))


def _sender(*answers):
    """send(): raises or returns each answer in turn; `calls` counts the sends."""
    calls, left = [], list(answers)

    def send():
        calls.append(1)
        answer = left.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer
    return send, calls


@pytest.mark.parametrize("error", [_lost(sent=True), _lost(sent=False), requests.ConnectTimeout("connect timed out")])
def test_a_lost_connection_is_retried_once_after_the_sites_wait(tmp_path, monkeypatch, capsys, error):
    waits = []
    monkeypatch.setattr(base.time, "sleep", waits.append)
    s = _PagedSearches(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 3}}))
    send, calls = _sender(error, "answer")
    assert s.send_retrying("https://site.com/jobs", send) == "answer" and len(calls) == 2
    assert waits and waits[-1] == pytest.approx(3, abs=0.1)
    assert "lost the connection to site.com" in capsys.readouterr().out


def test_a_connection_lost_twice_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(base.time, "sleep", lambda s: None)
    s = _PagedSearches(with_settings({"cache_dir": str(tmp_path)}))
    send, calls = _sender(_lost(sent=True), _lost(sent=True))
    with pytest.raises(requests.ConnectionError):
        s.send_retrying("https://site.com/jobs", send)
    assert len(calls) == 2


@pytest.mark.parametrize("error, sends", [(_lost(sent=True), 1), (_lost(sent=False), 2),
                                          (requests.ConnectTimeout("connect timed out"), 2)])
def test_a_request_not_to_send_twice_is_retried_only_when_it_never_left(tmp_path, monkeypatch, error, sends):
    monkeypatch.setattr(base.time, "sleep", lambda s: None)
    s = _PagedSearches(with_settings({"cache_dir": str(tmp_path)}))
    send, calls = _sender(error, "answer")
    if sends == 1:
        with pytest.raises(requests.ConnectionError):
            s.send_retrying("https://site.com/jobs", send, resend=False)
    else:
        assert s.send_retrying("https://site.com/jobs", send, resend=False) == "answer"
    assert len(calls) == sends


def test_any_other_error_is_not_retried(tmp_path):
    s = _PagedSearches(with_settings({"cache_dir": str(tmp_path)}))
    send, calls = _sender(requests.ReadTimeout("read timed out"), "answer")
    with pytest.raises(requests.ReadTimeout):
        s.send_retrying("https://site.com/jobs", send)
    assert len(calls) == 1
