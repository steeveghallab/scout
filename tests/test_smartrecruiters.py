from datetime import date, timedelta

from conftest import with_settings
import discovery.sources.passive.smartrecruiters as sr
from discovery.sources.passive.smartrecruiters import SmartRecruitersSource


class Resp:
    status_code = 200

    def json(self):
        return {"content": []}

    def raise_for_status(self):
        pass


def asked_params(tmp_path, monkeypatch, since_date, keywords=("Jira",)):
    asked = []
    monkeypatch.setattr(sr.requests, "get", lambda *a, **k: asked.append(k.get("params")) or Resp())
    src = SmartRecruitersSource(with_settings({"cache_dir": str(tmp_path)}))
    src.since_date = since_date
    src.fetch({"keywords": list(keywords)})
    return asked


def test_each_company_is_asked_for_jobs_released_since_the_last_complete_run(tmp_path, monkeypatch):
    asked = asked_params(tmp_path, monkeypatch, date(2026, 9, 28))
    assert asked == [{"releasedAfter": "2026-09-28T00:00:00.000Z", "q": "Jira", "limit": 100, "offset": 0}
                      ] * len(sr.DEFAULT_TOKENS)


def test_a_first_run_asks_for_jobs_released_30_days_back(tmp_path, monkeypatch):
    asked = asked_params(tmp_path, monkeypatch, None)
    since = (date.today() - timedelta(days=30)).isoformat()
    assert asked[0] == {"releasedAfter": f"{since}T00:00:00.000Z", "q": "Jira", "limit": 100, "offset": 0}


def test_each_profile_keyword_is_searched_once_per_company(tmp_path, monkeypatch):
    asked = asked_params(tmp_path, monkeypatch, date(2026, 9, 28), keywords=("Jira Administrator", "Product Ops"))
    assert [p["q"] for p in asked] == ["Jira Administrator", "Product Ops"] * len(sr.DEFAULT_TOKENS)


def test_a_company_with_more_postings_than_one_page_is_paginated(monkeypatch, tmp_path):
    """P221 (R6): no total cap — a company with more postings than one page's maximum (100) is read
    page by page, with offset advancing by the site's own page size, until the site's totalFound is
    reached."""
    monkeypatch.setattr(sr, "DEFAULT_TOKENS", {"a": "A"})
    pages = {0: [{"id": str(i)} for i in range(100)],
              100: [{"id": str(i)} for i in range(100, 150)]}
    asked = []

    class PageResp(Resp):
        def __init__(self, offset):
            self.offset = offset

        def json(self):
            return {"content": pages[self.offset], "totalFound": 150}

    def fake_get(url, params=None, **kwargs):
        asked.append(params)
        return PageResp(params["offset"])

    monkeypatch.setattr(sr.requests, "get", fake_get)
    src = SmartRecruitersSource(with_settings({"cache_dir": str(tmp_path)}))
    src.since_date = date(2026, 9, 28)
    records = src.fetch({"keywords": ["Jira"]})
    assert [(p["limit"], p["offset"]) for p in asked] == [(100, 0), (100, 100)]
    assert len(records) == 150


def test_the_page_limit_reached_is_reported(monkeypatch, tmp_path, capsys):
    """P220 (R5): a company still with more postings past the page limit stops there and prints a
    line saying so, instead of silently returning only the pages read."""
    monkeypatch.setattr(sr, "DEFAULT_TOKENS", {"a": "A"})

    def fake_get(url, params=None, **kwargs):
        offset = params["offset"]
        return type("PageResp", (Resp,), {
            "json": lambda self, offset=offset: {
                "content": [{"id": f"{offset}-{i}"} for i in range(100)], "totalFound": 1000}
        })()

    monkeypatch.setattr(sr.requests, "get", fake_get)
    src = SmartRecruitersSource(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 2}}))
    src.since_date = date(2026, 9, 28)
    records = src.fetch({"keywords": ["Jira"]})
    assert len(records) == 200   # 2 pages of 100, the ceiling, with more still unread
    assert src.page_limit_reached is True
    assert "stopped at the page limit" in capsys.readouterr().out


def test_a_job_matching_several_keywords_is_kept_once(tmp_path, monkeypatch):
    calls = []

    class JobResp(Resp):
        def __init__(self, job_id):
            self.job_id = job_id

        def json(self):
            return {"content": [{"id": self.job_id, "name": "Jira Administrator"}]}

    def fake_get(*a, **k):
        calls.append(k.get("params"))
        return JobResp("same-id")

    monkeypatch.setattr(sr.requests, "get", fake_get)
    src = SmartRecruitersSource(with_settings({"cache_dir": str(tmp_path)}))
    src.since_date = date(2026, 9, 28)
    records = src.fetch({"keywords": ["Jira Administrator", "Product Ops"]})
    kept_from_first_token = [r for r in records if r["_token"] == next(iter(sr.DEFAULT_TOKENS))]
    assert len(kept_from_first_token) == 1


def test_a_company_that_fails_is_reported(monkeypatch, tmp_path, capsys):
    """P224 (R10): a company search that fails (404, 500, ...) is printed and listed as not fetched;
    the other company is still searched; the partial result is not cached."""
    monkeypatch.setattr(sr, "DEFAULT_TOKENS", {"a": "A", "b": "B"})

    class ErrResp(Resp):
        def raise_for_status(self):
            raise sr.requests.exceptions.HTTPError("404 Client Error")

    def fake_get(url, **kwargs):
        return ErrResp() if "/a/" in url else Resp()

    monkeypatch.setattr(sr.requests, "get", fake_get)
    src = SmartRecruitersSource(with_settings({"cache_dir": str(tmp_path)}))
    src.since_date = date(2026, 9, 28)
    records = src.fetch({"keywords": ["Jira"]})
    assert records == []
    assert [(s["search"], s["reason"]) for s in src.searches_not_fetched] == [
        ("'Jira' at a", "error: 404 Client Error")]
    out = capsys.readouterr().out
    assert "search 'Jira' at a failed" in out
    assert not list(tmp_path.glob("smartrecruiters*.json"))


def test_the_fetch_is_complete_only_when_every_company_was_searched(monkeypatch, tmp_path):
    """P224 (R10): every company searched: the fetch is complete; a company failed: not complete."""
    monkeypatch.setattr(sr, "DEFAULT_TOKENS", {"a": "A", "b": "B"})
    monkeypatch.setattr(sr.requests, "get", lambda *a, **k: Resp())
    src = SmartRecruitersSource(with_settings({"cache_dir": str(tmp_path)}))
    src.since_date = date(2026, 9, 28)
    src.fetch({"keywords": ["Jira"]})
    assert src.fetch_completed is True

    def fail_b(url, **kwargs):
        if "/b/" in url:
            raise sr.requests.exceptions.HTTPError("500 Server Error")
        return Resp()

    monkeypatch.setattr(sr.requests, "get", fail_b)
    src2 = SmartRecruitersSource(with_settings({"cache_dir": str(tmp_path / "failed")}))
    src2.since_date = date(2026, 9, 28)
    src2.fetch({"keywords": ["Jira"]})
    assert src2.fetch_completed is False
