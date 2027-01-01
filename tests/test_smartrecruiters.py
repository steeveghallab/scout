from datetime import date, timedelta

from conftest import with_settings
from storage import db
import fetch.base as base
import discovery.sources.passive.smartrecruiters as sr
from discovery.sources.passive.smartrecruiters import SmartRecruitersSource


class Resp:
    status_code = 200
    headers = {"Content-Type": "application/json; charset=utf-8"}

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


def test_a_search_over_its_time_limit_is_not_asked_for(monkeypatch, tmp_path, capsys):
    """P419 (R12, S18): each keyword at one company is one search; past limits.stop_search_after_seconds
    before its request, no request is sent, the search is printed and listed as not fetched, and the
    next searches are tried."""
    monkeypatch.setattr(sr, "DEFAULT_TOKENS", {"a": "A", "b": "B"})
    clock = iter(range(0, 10**6, 1000))
    monkeypatch.setattr(base.time, "monotonic", lambda: float(next(clock)))
    asked = []
    monkeypatch.setattr(sr.requests, "get", lambda *a, **k: asked.append(k.get("params")) or Resp())
    src = SmartRecruitersSource(with_settings({"cache_dir": str(tmp_path),
                                                "limits": {"stop_search_after_seconds": 300}}))
    src.since_date = date(2026, 9, 28)
    records = src.fetch({"keywords": ["Jira"]})
    assert records == []
    assert asked == []
    assert [s["search"] for s in src.searches_not_fetched] == ["'Jira' at a", "'Jira' at b"]
    assert "search 'Jira' at a stopped after 300s" in capsys.readouterr().out
    assert src.fetch_completed is False


PROFILE = {"locations": ["Barcelona, Spain", "Remote"], "languages": ["en"]}


def _raw(name, city, cc=None, country_name=None, remote=False, hybrid=False):
    full = ", ".join(filter(None, [city, "", country_name])) if country_name else city
    return {"id": name, "name": name, "_token": "a", "_company_name": "A",
            "location": {"city": city, "country": cc, "remote": remote, "hybrid": hybrid, "fullLocation": full}}


def test_remote_and_hybrid_come_from_the_ads_own_words(tmp_path, monkeypatch):
    """P223 (R9): a job whose site flags say neither remote nor hybrid, but whose ad text says it is
    fully remote, is remote (before: kept on-site in the office's city/country). A job the site flags
    remote whose ad describes partial home office is hybrid, tagged "(hybrid)" and kept or dropped
    like an on-site job of that city (before: kept as plain remote, open to every country). A job
    the site flags remote and whose own location names a country outside the profile's is dropped
    (before: kept — the site's bare two-letter code, "us", was read as a US state next to an
    unresolved city, never as a country)."""
    descriptions = {
        "Account Manager": "This is a fully remote position, work from anywhere.",
        "Platform Engineer": "This hybrid role requires 2 days per week in our Berlin office.",
        "Support Engineer": "Join our growing team.",
        "Support Lead": "This is a fully remote position, US only.",
    }

    def fake_get(url, params=None, **kwargs):
        name = url.rsplit("/", 1)[-1]
        return type("DetailResp", (Resp,), {
            "json": lambda self, name=name: {
                "jobAd": {"sections": {"jobDescription": {"text": descriptions[name]}}}}
        })()

    monkeypatch.setattr(sr.requests, "get", fake_get)
    source = SmartRecruitersSource(with_settings({"cache_dir": str(tmp_path)}))
    jobs = [
        source.normalize(_raw("Account Manager", "San Francisco")),
        source.normalize(_raw("Platform Engineer", "Berlin", "de", "Germany", remote=True)),
        source.normalize(_raw("Support Engineer", "Berlin", "de", "Germany")),
        source.normalize(_raw("Support Lead", "Austin", "us", "United States", remote=True)),
    ]

    assert [(job["remote"], "hybrid" in job["tags"], job["location"]) for job in jobs] == [
        (True, False, "San Francisco"),
        (False, True, "Berlin, Germany (hybrid)"),
        (False, False, "Berlin, Germany"),
        (True, False, "Austin, United States"),
    ]
    assert [source._matches_profile(job, PROFILE) for job in jobs] == [True, False, False, False]


def test_a_remote_job_listed_only_in_a_town_of_another_country_is_dropped(tmp_path, monkeypatch):
    """P508 (R9, S41): a smartrecruiters remote job's location is where the applicant must live (DeliveryHero
    "Athens, , Greece": "Fluency in Greek"; "Vienna, Vienna, Austria": Foodora Austria GmbH); a town only
    in other countries drops it, one in the profile's country keeps it."""
    monkeypatch.setattr(sr.requests, "get", lambda *a, **k: type("DetailResp", (Resp,), {
        "json": lambda self: {"jobAd": {"sections": {"jobDescription": {"text": "Join our growing team."}}}}})())
    source = SmartRecruitersSource(with_settings({"cache_dir": str(tmp_path)}))
    jobs = [source.normalize(_raw("Software Engineer", "Berlin", remote=True)),               # no country given
            source.normalize(_raw("Software Engineer", "Athens", "gr", "Greece", remote=True)),
            source.normalize(_raw("Backend Engineer", "Madrid", remote=True))]                 # no country given

    assert [source._matches_profile(job, PROFILE) for job in jobs] == [False, False, True]


def test_the_sites_hybrid_flag_is_hybrid(tmp_path, monkeypatch):
    """V37.7: each job has one location type on the site; a job flagged hybrid whose ad says nothing is
    hybrid, one flagged remote whose ad says nothing is remote."""
    monkeypatch.setattr(sr.requests, "get", lambda *a, **k: type("DetailResp", (Resp,), {
        "json": lambda self: {"jobAd": {"sections": {"jobDescription": {"text": "Join our growing team."}}}}})())
    source = SmartRecruitersSource(with_settings({"cache_dir": str(tmp_path)}))
    hybrid = source.normalize(_raw("Product Ops Manager", "Berlin", "de", "Germany", hybrid=True))
    remote = source.normalize(_raw("Product Ops Lead", "Berlin", "de", "Germany", remote=True))
    assert (hybrid["remote"], hybrid["location"], "hybrid" in hybrid["tags"], db.listing_values(hybrid)[1]) == (
        False, "Berlin, Germany (hybrid)", True, '["hybrid"]')
    assert (remote["remote"], "hybrid" in remote["tags"], db.listing_values(remote)[1]) == (True, False, '["remote"]')

def test_the_decide_pass_asks_for_no_detail_page(tmp_path, monkeypatch):
    """P226: the keep/drop pass decides from the job's own list data only; before: `_fetch_detail` had
    no `_defer_details` guard, so the detail page was loaded here too, wastefully (and again for the
    kept job, a second time)."""
    calls = []
    monkeypatch.setattr(sr.requests, "get", lambda *a, **k: calls.append(1) or Resp())
    source = SmartRecruitersSource(with_settings({"cache_dir": str(tmp_path)}))
    source._passes_from_list(_raw("Jira Administrator", "Barcelona", "es", "Spain"), PROFILE)
    assert calls == []


def test_a_throttled_detail_answer_is_retried_once_through_the_shared_rate_limit(tmp_path, monkeypatch):
    """P226: the detail page is loaded through the shared `_load_job_page`, so a throttled (429)
    answer is retried once; before: `_fetch_detail`'s own `requests.get` had no retry and silently
    dropped the job's detail on any error, including a 429."""
    calls = []

    class ThrottledResp(Resp):
        status_code = 429
        headers = {}

        def raise_for_status(self):
            raise sr.requests.exceptions.HTTPError("429 Too Many Requests")

    def fake_get(url, **kwargs):
        calls.append(url)
        if len(calls) == 1:
            return ThrottledResp()
        return type("DetailResp", (Resp,), {
            "json": lambda self: {"jobAd": {"sections": {"jobDescription": {"text": "On-site role."}}}}
        })()

    monkeypatch.setattr(sr.requests, "get", fake_get)
    monkeypatch.setattr(base.time, "sleep", lambda s: None)
    source = SmartRecruitersSource(with_settings({"cache_dir": str(tmp_path)}))
    job = source.normalize(_raw("Jira Administrator", "Barcelona", "es", "Spain"))

    assert len(calls) == 2   # the throttled answer was retried once
    assert job["description"] == "On-site role."


def test_the_search_and_detail_requests_wait_between_them(tmp_path, monkeypatch):
    """P225 (R11, S8): already wired in by P219 (search pages) and P226 (detail pages) — every
    request to api.smartrecruiters.com, search or detail, shares one host-wide wait. No code
    change; this proves it."""
    monkeypatch.setattr(sr, "DEFAULT_TOKENS", {"a": "A"})
    now = [1000.0]
    slept = []
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])

    def sleep(seconds):
        slept.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(base.time, "sleep", sleep)

    def fake_get(url, params=None, **kwargs):
        if params is not None:
            return type("PageResp", (Resp,), {
                "json": lambda self: {"content": [{"id": "1"}], "totalFound": 1}})()
        return type("DetailResp", (Resp,), {
            "json": lambda self: {"jobAd": {"sections": {}}}})()

    monkeypatch.setattr(sr.requests, "get", fake_get)
    src = SmartRecruitersSource(with_settings({"cache_dir": str(tmp_path)}))
    src.since_date = date(2026, 9, 28)
    records = src.fetch({"keywords": ["Jira"]})
    src.normalize(records[0])
    assert slept == [2]   # waits.pause_between_requests_seconds, before the detail request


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
