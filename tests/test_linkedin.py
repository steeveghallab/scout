from datetime import date, timedelta

import pytest
import requests

from conftest import with_settings
import discovery.base as base
from discovery import apify
from discovery.sources.passive.linkedin import LinkedInSource

PROFILE = {"_name": "SG_test", "keywords": ["Product Ops", "Agile Coach"], "locations": ["Barcelona, Spain", "Remote"],
           "languages": ["en"], "nearby_km": 30, "use_apify": True}
CITY_ONLY = {**PROFILE, "locations": ["Barcelona, Spain"]}
REMOTE_COUNTRIES = {"remote_countries": {"en": ["Belgium", "Qatar"]}}

# One job as the actor returns it (its fields checked live on a run of "administrativo" in Barcelona, Spain)
JOB = {"id": "4502575028", "url": "https://es.linkedin.com/jobs/view/administrative-assistant-at-circa-4502575028",
       "title": "Administrative Assistant", "location": "Greater Barcelona Metropolitan Area",
       "postedDate": "2026-12-18T00:00:00.000Z", "companyName": "CIRCA",
       "companyUrl": "https://www.linkedin.com/company/circa", "recruiterName": "Ana Test", "recruiterUrl": "",
       "experienceLevel": "Associate", "contractType": "Full-time", "workType": "Retail Luxury Goods and Jewelry",
       "sector": "", "salary": "€30,000.00/yr - €35,000.00/yr", "applyType": "EASY_APPLY",
       "postedTimeAgo": "2 days ago", "applicationsCount": "151 applicants",
       "description": "We are hiring. This is a fully remote role.",
       "descriptionHtml": "<p>We are hiring.</p><p>This is a <strong>fully remote</strong> role.</p>", "applyUrl": ""}


@pytest.fixture(autouse=True)
def no_real_wait(monkeypatch):
    """The pause between two Apify calls and the wait for a run's cost pass at once; the account counter is not read."""
    monkeypatch.setattr(base.time, "sleep", lambda s: None)
    monkeypatch.setattr(apify, "_COST_SETTLE_SECONDS", 0)
    monkeypatch.setattr(LinkedInSource, "_apify_usage", lambda self, key: None)


class Resp:
    def __init__(self, body=None):
        self._body, self.text = {} if body is None else body, ""

    def json(self):
        return self._body

    def raise_for_status(self):
        pass


def make(tmp_path, config=None, since_days=None):
    source = LinkedInSource(with_settings({"cache_dir": str(tmp_path), "apify": {"api_key": "key-1234"},
                                           "linkedin": {"apify_jobs_per_search": 10}, **(config or {})}))
    source.since_date = date.today() - timedelta(days=since_days) if since_days is not None else None
    return source


def fake_apify(monkeypatch, answer=lambda payload: [], status="SUCCEEDED", cost=0.005):
    """Apify's calls: start a run of the LinkedIn actor, wait for it (`status`), read its jobs (`answer(payload)`),
    read its log, read its cost. Returns the payloads sent; any other address fails the test."""
    payloads, jobs = [], {}

    def post(url, params=None, json=None, headers=None, timeout=None):
        assert url == apify._RUNS_URL.format(actor=LinkedInSource.ACTOR_ID)
        assert "key-1234" not in url and headers == {"Authorization": "Bearer key-1234"}
        payloads.append(json)
        run = str(len(payloads))
        jobs[run] = answer(json)
        return Resp({"data": {"id": run, "status": "RUNNING", "defaultDatasetId": run}})

    def get(url, params=None, headers=None, timeout=None):
        if not url.startswith("https://api.apify.com/"):
            pytest.fail(f"no request expected: {url}")
        if url.endswith("/items"):
            return Resp(jobs[url.split("/")[-2]])
        if "/logs/" in url:
            return Resp()
        run = url.rsplit("/", 1)[-1]
        return Resp({"data": {"id": run, "status": status, "statusMessage": "", "defaultDatasetId": run,
                              "usageTotalUsd": cost}})

    monkeypatch.setattr(requests, "post", post)
    monkeypatch.setattr(requests, "get", get)
    return payloads


def test_each_keyword_is_searched_in_each_city_then_as_remote_in_each_country_it_takes(tmp_path, monkeypatch):
    """P624: before, LinkedIn answered 429 at the first search, so nothing was searched (P435)."""
    payloads = fake_apify(monkeypatch)
    make(tmp_path, REMOTE_COUNTRIES).fetch(PROFILE)
    assert [(p["keywords"], p["location"]) for p in payloads] == [
        ("Product Ops", "Barcelona, Spain"), ("Product Ops remote", "Spain"), ("Product Ops remote", "Belgium"),
        ("Product Ops remote", "Qatar"),
        ("Agile Coach", "Barcelona, Spain"), ("Agile Coach remote", "Spain"), ("Agile Coach remote", "Belgium"),
        ("Agile Coach remote", "Qatar")]
    assert all(p["limit"] == 10 for p in payloads)   # linkedin.apify_jobs_per_search


def test_a_profile_refusing_remote_jobs_gets_city_searches_only(tmp_path, monkeypatch):
    payloads = fake_apify(monkeypatch)
    make(tmp_path, REMOTE_COUNTRIES).fetch(CITY_ONLY)
    assert [(p["keywords"], p["location"]) for p in payloads] == [("Product Ops", "Barcelona, Spain"),
                                                                  ("Agile Coach", "Barcelona, Spain")]


@pytest.mark.parametrize("days_ago, days", [(0, 1), (3, 4), (45, 46), (None, 31)])
def test_jobs_are_asked_since_the_last_complete_run(tmp_path, monkeypatch, days_ago, days):
    """P640: before, the smallest of LinkedIn's windows (1, 7, 30 days) reaching the last run, so a run 3 days after
    the last one asked for 7 days. Now LinkedIn's own filter (f_TPR, seconds) reaches the start of the last run's day,
    no further (a first run: 30 days back)."""
    payloads = fake_apify(monkeypatch)
    make(tmp_path, since_days=days_ago).fetch(CITY_ONLY)
    for p in payloads:
        assert "datePosted" not in p
        [(key, value)] = [(u["key"], u["value"]) for u in p["urlParam"]]
        assert key == "f_TPR" and (days - 1) * 86400 < int(value.removeprefix("r")) <= days * 86400


def test_a_job_older_than_the_date_asked_is_dropped(tmp_path, monkeypatch):
    """P640: before, a job LinkedIn sent posted 3 weeks ago, on a search since a run 7 days back, was saved."""
    since = date.today() - timedelta(days=3)
    fake_apify(monkeypatch, lambda payload: [
        {**JOB, "id": f"old {payload['keywords']}", "postedDate": f"{since - timedelta(days=7)}T00:00:00.000Z"},
        {**JOB, "id": f"new {payload['keywords']}", "postedDate": f"{since + timedelta(days=2)}T00:00:00.000Z"}])
    for _ in ("fetched", "cached"):
        source = make(tmp_path, since_days=3)
        jobs = source.run(CITY_ONLY)
        assert [job["external_id"] for job in jobs] == ["new Product Ops", "new Agile Coach"]
        assert source.dropped == {base.OLDER_THAN_ASKED: 2}


def test_only_the_keywords_of_the_day_are_searched(tmp_path, monkeypatch):
    payloads = fake_apify(monkeypatch)
    source = make(tmp_path)
    source.keywords_today = ["Agile Coach"]
    source.fetch(CITY_ONLY)
    assert [p["keywords"] for p in payloads] == ["Agile Coach"]


@pytest.mark.parametrize("profile, config, reason", [
    ({**CITY_ONLY, "use_apify": False}, {}, "Apify is off for profile SG_test"),
    (CITY_ONLY, {"apify": {"api_key": ""}}, "key missing"),
    ({**CITY_ONLY, "keywords": []}, {}, "keywords missing"),
    ({**CITY_ONLY, "locations": []}, {}, "city missing")])
def test_nothing_to_search_or_no_apify_calls_nothing(tmp_path, monkeypatch, profile, config, reason):
    monkeypatch.setattr(requests, "post", lambda *a, **k: pytest.fail("Apify must not be called"))
    source = make(tmp_path, config)
    assert source.fetch(profile) == []
    assert source.not_run_reason.startswith(reason)


def test_every_job_keeps_its_search_and_a_job_found_twice_is_kept_once(tmp_path, monkeypatch):
    fake_apify(monkeypatch, lambda payload: [{**JOB, "id": "1"}, {**JOB, "id": payload["keywords"]}])
    records = make(tmp_path).fetch(CITY_ONLY)
    assert [r["id"] for r in records] == ["1", "Product Ops", "Agile Coach"]
    assert records[2]["search"] == {"keyword": "Agile Coach", "term": "Agile Coach", "place": "Barcelona, Spain"}


def test_the_fetch_is_complete_and_its_spend_is_what_apify_charged(tmp_path, monkeypatch):
    fake_apify(monkeypatch, lambda payload: [JOB], cost=0.0014)
    source = make(tmp_path)
    source.fetch(CITY_ONLY)
    assert source.fetch_completed
    assert source.spend_events == [{"service": "apify", "jobs": 2, "cost_usd": 0.0028, "cost_kind": "measured"}]


def test_a_run_that_did_not_succeed_is_a_search_not_fetched(tmp_path, monkeypatch, capsys):
    payloads = fake_apify(monkeypatch, lambda payload: [], status="FAILED")
    source = make(tmp_path)
    source.fetch(CITY_ONLY)
    assert len(payloads) == 2   # the next search still runs
    assert [s["search"] for s in source.searches_not_fetched] == ["'Product Ops' in Barcelona, Spain",
                                                                  "'Agile Coach' in Barcelona, Spain"]
    assert source.searches_not_fetched[0]["reason"].startswith("error: run FAILED")
    assert not source.fetch_completed


def test_an_empty_answer_says_so(tmp_path, monkeypatch):
    fake_apify(monkeypatch)
    source = make(tmp_path)
    source.fetch(CITY_ONLY)
    assert [a["kind"] for a in source.empty_answers] == [base.EMPTY_DATA_LIST, base.EMPTY_DATA_LIST]


@pytest.mark.parametrize("jobs, reached", [(10, True), (9, False)])
def test_a_search_returning_its_cap_marks_the_limit_reached(tmp_path, monkeypatch, jobs, reached):
    """LinkedIn lists a search in its own order, not by date (checked live): the cap may cut off jobs of the period."""
    fake_apify(monkeypatch, lambda payload: [{**JOB, "id": f"{payload['keywords']}{n}", "postedDate": "2020-01-01"}
                                             for n in range(jobs)])
    source = make(tmp_path, since_days=3)
    source.fetch(CITY_ONLY)
    assert source.page_limit_reached is reached


def test_a_keyword_costs_its_searches_at_the_actors_prices():
    config = with_settings({"linkedin": {"apify_jobs_per_search": 10}, **REMOTE_COUNTRIES})
    # Barcelona, then remote in Spain, Belgium and Qatar: 4 searches x ($0.001 + 10 x $0.0004)
    assert LinkedInSource.keyword_cost(PROFILE, config) == pytest.approx(0.02)
    assert LinkedInSource.keyword_cost(CITY_ONLY, config) == pytest.approx(0.005)


def test_the_actors_job_is_normalized(tmp_path):
    job = make(tmp_path).normalize(JOB)
    assert job["external_id"] == "4502575028"
    assert job["url"] == "https://www.linkedin.com/jobs/view/4502575028/"
    assert job["title"] == "Administrative Assistant" and job["company_name"] == "CIRCA"
    assert job["location"] == "Greater Barcelona Metropolitan Area"
    assert job["date_posted"] == "2026-12-18"
    assert job["description"].startswith("We are hiring.") and "<" not in job["description"]
    assert job["remote"] is True and job["tags"] == ["remote"]
    assert (job["salary_min"], job["salary_max"], job["salary_currency"]) == (30000, 35000, "EUR")
    assert job["contact_name"] == "Ana Test"
    assert job["apply_url"] is None
    assert job["raw_data"] == JOB


def test_an_hourly_salary_is_a_tag(tmp_path):
    job = make(tmp_path).normalize({**JOB, "salary": "$20.00/hr - $25.00/hr", "descriptionHtml": "<p>On site.</p>"})
    assert job["salary_min"] is None and "USD 20–25 per hour" in job["tags"]
