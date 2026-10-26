import json

from conftest import with_settings
from discovery.base import BaseSource


class Dummy(BaseSource):
    def fetch(self, profile):
        return []

    def normalize(self, raw):
        return {}

    def _fetch_description_uncached(self, url, selector=None):
        self.requests = getattr(self, "requests", []) + [url]
        return f"fetched {url}"


def make(tmp_path, jobs, extra_files=()):
    master = tmp_path / "jobs_master.json"
    master.write_text(json.dumps(jobs), encoding="utf-8")
    return Dummy(with_settings({"cache_dir": "unused", "known_jobs_files": [str(master), *extra_files]}))


def test_known_job_is_not_requested_again(tmp_path):
    s = make(tmp_path, [{"url": "https://a/1", "description": "already have it"}])
    assert s._fetch_description("https://a/1") == "already have it"
    assert getattr(s, "requests", []) == []
    assert s._detail_reused == 1 and s._detail_loaded == 0


def test_new_job_is_requested(tmp_path):
    s = make(tmp_path, [{"url": "https://a/1", "description": "x"}])
    assert s._fetch_description("https://a/2") == "fetched https://a/2"
    assert s.requests == ["https://a/2"]


def test_job_with_empty_description_is_requested_again(tmp_path):
    s = make(tmp_path, [{"url": "https://a/1", "description": "  "},
                        {"url": "https://a/3", "description": None}])
    s._fetch_description("https://a/1")
    s._fetch_description("https://a/3")
    assert s.requests == ["https://a/1", "https://a/3"]


def test_todays_file_is_used_too(tmp_path):
    today = tmp_path / "jobs_today.json"
    today.write_text(json.dumps([{"url": "https://a/9", "description": "from today"}]), encoding="utf-8")
    s = make(tmp_path, [], extra_files=[str(today)])
    assert s._fetch_description("https://a/9") == "from today"


def test_missing_or_unreadable_file_reuses_nothing(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    s = Dummy(with_settings({"cache_dir": "unused", "known_jobs_files": [str(tmp_path / "nope.json"), str(bad)]}))
    assert s._fetch_description("https://a/1") == "fetched https://a/1"


def test_no_config_key_reuses_nothing():
    s = Dummy(with_settings({"cache_dir": "unused"}))
    assert s._fetch_description("https://a/1") == "fetched https://a/1"


def test_same_url_twice_in_one_run_is_one_request(tmp_path):
    s = make(tmp_path, [])
    s._fetch_description("https://a/5")
    s._fetch_description("https://a/5")
    assert s.requests == ["https://a/5"]


class Listing(Dummy):
    """A source whose normalize() loads a detail page, like most scrapers."""

    def fetch(self, profile):
        return [{"url": "https://a/kept", "loc": "Barcelona"},
                {"url": "https://a/dropped", "loc": "Tokyo"},
                {"url": "https://a/remote", "loc": "Tokyo", "remote": True}]

    def normalize(self, raw):
        return {"source": "listing", "external_id": raw["url"], "title": "Job", "company_name": "C",
                "url": raw["url"], "location": raw["loc"], "remote": raw.get("remote", False),
                "tags": [], "description": self._fetch_description(raw["url"])}


def test_dropped_jobs_never_load_a_detail_page():
    s = Listing(with_settings({"cache_dir": "unused"}))
    jobs = s.run({"locations": ["Barcelona, Spain", "Remote"]})
    assert [j["url"] for j in jobs] == ["https://a/kept", "https://a/remote"]
    assert s.requests == ["https://a/kept", "https://a/remote"]  # nothing for the Tokyo job
    assert all(j["description"].startswith("fetched") for j in jobs)


class FakeResponse:
    def __init__(self, status, text="<html><main>" + "job text " * 20 + "</main></html>", headers=None):
        self.status_code, self.text, self.headers = status, text, headers or {}
        self.content, self.encoding = text.encode("utf-8"), None   # like requests.Response

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def throttled_source(monkeypatch, statuses):
    """A BaseSource whose detail requests answer `statuses` in turn (last one repeats)."""
    import requests
    import discovery.base as base
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        return FakeResponse(statuses[min(len(calls), len(statuses)) - 1])

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(base.time, "sleep", lambda s: None)

    class Plain(BaseSource):
        def fetch(self, profile):
            return []

        def normalize(self, raw):
            return {}

    s = Plain(with_settings({"cache_dir": "unused", "waits": {"pause_between_requests_seconds": 0, "after_429_seconds": 0},
                             "limits": {"detail_429s_in_a_row": 3}}))
    s.calls = calls
    return s


def test_a_429_is_retried_once_and_then_succeeds(monkeypatch):
    s = throttled_source(monkeypatch, [429, 200])
    assert s._fetch_description("https://a/1")
    assert len(s.calls) == 2 and not s._details_paused


def test_three_throttled_jobs_in_a_row_stop_the_detail_pages(monkeypatch):
    s = throttled_source(monkeypatch, [429])
    for n in range(3):
        assert s._fetch_description(f"https://a/{n}") is None
    assert s._details_paused
    before = len(s.calls)
    assert s._fetch_description("https://a/99") is None
    assert len(s.calls) == before  # no request once paused


def test_a_success_resets_the_throttle_counter(monkeypatch):
    s = throttled_source(monkeypatch, [429, 429, 200])
    assert s._fetch_description("https://a/1") is None   # 429 then 429
    assert s._throttled_in_a_row == 1
    assert s._fetch_description("https://a/2")            # 200
    assert s._throttled_in_a_row == 0


def test_a_saved_job_without_its_job_page_data_loads_its_page_once(tmp_path):
    """D81: a source that keeps its job page's data (KEEPS_JOB_PAGE) loads the page of a job saved without it; a job
    saved with it is reused, its data kept in raw_data["job_page"]."""
    s = make(tmp_path, [
        {"url": "https://a/1", "description": "saved", "raw_data": {"id": 1}},
        {"url": "https://a/2", "description": "saved", "raw_data": {"id": 2, "job_page": {"title": "T"}}},
    ])
    s.KEEPS_JOB_PAGE = True
    s._fetch_description("https://a/1")
    assert s._fetch_description("https://a/2") == "saved"
    assert s.requests == ["https://a/1"]
    assert s._with_job_page({"id": 2}, "https://a/2") == {"id": 2, "job_page": {"title": "T"}}
    assert s._with_job_page({"id": 1}, "https://a/1") == {"id": 1}
