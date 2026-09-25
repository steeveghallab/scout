import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from discovery.base import BaseSource  # noqa: E402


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
    return Dummy({"known_jobs_files": [str(master), *extra_files]})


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
    s = Dummy({"known_jobs_files": [str(tmp_path / "nope.json"), str(bad)]})
    assert s._fetch_description("https://a/1") == "fetched https://a/1"


def test_no_config_key_reuses_nothing():
    s = Dummy({})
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
    s = Listing({})
    jobs = s.run({"locations": ["Barcelona"]})
    assert [j["url"] for j in jobs] == ["https://a/kept", "https://a/remote"]
    assert s.requests == ["https://a/kept", "https://a/remote"]  # nothing for the Tokyo job
    assert all(j["description"].startswith("fetched") for j in jobs)
