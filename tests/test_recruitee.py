"""P193: a company whose list is not read (HTTP error, an answer with no list of offers) is printed and listed
as not fetched; the other companies are kept; nothing is cached.
P302: every company read marks the fetch complete; a failed company or a stop at max_jobs_per_source does not.
P413: a company search past its time limit is stopped and printed.
P504: the saved date is the day the offer was published, else the day it was created. Fake site, no network."""
from conftest import with_settings
from discovery import base
from discovery.sources.passive import recruitee


class Resp:
    def __init__(self, data=None, status_code=200):
        self._data, self.status_code, self.headers = data, status_code, {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise recruitee.requests.exceptions.HTTPError(f"{self.status_code} Client Error")

    def json(self):
        return self._data


def _offers(token):
    return Resp({"offers": [{"id": f"{token}.{i}", "title": f"Job {token}.{i}"} for i in range(2)]})


def site(monkeypatch, answers=None):
    """A fake service: companies a, b and c; `answers` {token: Resp} replaces a company's answer."""
    monkeypatch.setattr(recruitee, "DEFAULT_TOKENS", {"a": "A", "b": "B", "c": "C"})
    asked = []

    def fake_get(url, **kwargs):
        token = url.split("//")[1].split(".")[0]
        asked.append(token)
        return (answers or {}).get(token) or _offers(token)

    monkeypatch.setattr(recruitee.requests, "get", fake_get)
    return asked


def make(tmp_path, config=None):
    return recruitee.RecruiteeSource(with_settings({"cache_dir": str(tmp_path),
                                                     "waits": {"pause_between_requests_seconds": 0},
                                                     **(config or {})}))


def test_a_failed_company_is_reported_and_not_saved(tmp_path, monkeypatch, capsys):
    site(monkeypatch, {"a": Resp(status_code=404), "b": Resp({"error": "no such company"})})
    source = make(tmp_path)
    recs = source.fetch({})
    assert [r["_token"] for r in recs] == ["c", "c"]
    assert [s["search"] for s in source.searches_not_fetched] == ["company a", "company b"]
    assert "404" in source.searches_not_fetched[0]["reason"]
    assert "no list of offers" in source.searches_not_fetched[1]["reason"]
    out = capsys.readouterr().out
    assert "search company a failed" in out and "search company b failed" in out
    assert make(tmp_path)._load_cache() is None


def test_a_fetch_that_read_every_company_is_marked_complete(tmp_path, monkeypatch):
    site(monkeypatch)
    source = make(tmp_path)
    assert len(source.fetch({})) == 6
    assert source.fetch_completed is True
    assert len(make(tmp_path)._load_cache()) == 6

    site(monkeypatch, {"b": Resp(status_code=500)})
    failed = make(tmp_path / "failed")
    failed.fetch({})
    assert failed.fetch_completed is False

    site(monkeypatch)
    capped = make(tmp_path / "capped")
    capped.enough_jobs = lambda records: len(records) >= 2
    assert len(capped.fetch({})) == 2
    assert capped.fetch_completed is False


def test_recruitee_stops_a_search_over_its_time_limit(tmp_path, monkeypatch, capsys):
    clock = iter(range(0, 10**6, 1000))
    monkeypatch.setattr(base.time, "monotonic", lambda: float(next(clock)))
    asked = site(monkeypatch)
    source = make(tmp_path, {"limits": {"stop_search_after_seconds": 300}})
    assert source.fetch({}) == []
    assert asked == []
    assert [s["search"] for s in source.searches_not_fetched] == ["company a", "company b", "company c"]
    assert "search company a stopped after 300s" in capsys.readouterr().out
    assert source.fetch_completed is False
    assert make(tmp_path)._load_cache() is None


def test_the_date_is_the_publication_date_else_the_creation_date(tmp_path):
    source = make(tmp_path)
    republished = {"id": 1, "title": "RevOps Specialist",
                   "created_at": "2026-08-14 09:44:10 UTC", "published_at": "2026-10-06 12:42:12 UTC"}
    assert source.normalize(republished)["date_posted"] == "2026-10-06"
    not_published = {"id": 2, "title": "Job", "created_at": "2026-08-14 09:44:10 UTC", "published_at": None}
    assert source.normalize(not_published)["date_posted"] == "2026-08-14"
    assert source.normalize({"id": 3, "title": "Job"})["date_posted"] is None
