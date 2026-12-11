import json
from datetime import date, timedelta

import pytest
import requests

from conftest import with_settings
import db
import discovery.base as base
import discovery.sources.passive.infojobs_api as ij
from discovery.work_mode import LOOSE_REMOTE
from discovery.sources.passive.infojobs_api import InfoJobsApiSource

@pytest.fixture(autouse=True)
def no_real_wait(monkeypatch):
    """The pause between two Apify calls (site_request) passes at once; a test that counts it sets its own sleep."""
    monkeypatch.setattr(base.time, "sleep", lambda s: None)


class Resp:
    def __init__(self, status=200, body=None, headers=None):
        self.status_code, self._body, self.headers, self.text = status, {} if body is None else body, headers or {}, "x"

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}", response=self)


@pytest.fixture(autouse=True)
def no_apify_usage_call(monkeypatch):
    """The Apify route reads the account's usage counter; no test may reach the network for it."""
    monkeypatch.setattr(InfoJobsApiSource, "_apify_usage", lambda self, key: None)


def make(tmp_path, config=None):
    return InfoJobsApiSource(with_settings({"cache_dir": str(tmp_path), **(config or {})}))


def test_no_apify_key_runs_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: pytest.fail("no request expected"))
    monkeypatch.setattr(requests, "post", lambda *a, **k: pytest.fail("Apify must not be called"))
    assert make(tmp_path, {}).fetch({"keywords": ["a b"]}) == []


def test_apify_records_still_normalize(tmp_path):
    n = make(tmp_path, {}).normalize({"offerId": "9", "title": "Admin", "sourceUrl": "https://x/9",
                                      "city": "Barcelona", "province": "Barcelona", "employer": "Acme",
                                      "workMode": "Teletrabajo", "description": "<p>d</p>"})
    assert n["external_id"] == "9" and n["remote"] is True and n["description"] == "d"


def fake_apify(monkeypatch, answer):
    """Apify's calls: start a run (it answers RUNNING), wait for it (SUCCEEDED, with its status message), read its
    jobs. `answer(payload, headers)` gives the run's jobs, or (its jobs, its status message). Returns the payloads
    sent. Any other address fails the test."""
    payloads, runs = [], {}

    def post(url, params=None, json=None, headers=None, timeout=None):
        assert url == ij._RUNS_URL
        payloads.append(json)
        got = answer(json, headers)
        run = str(len(payloads))
        runs[run] = got if isinstance(got, tuple) else (got, f"Done! {len(got)} job offers.")
        return Resp(201, {"data": {"id": run, "status": "RUNNING", "defaultDatasetId": run}})

    def get(url, params=None, headers=None, timeout=None):
        if not url.startswith("https://api.apify.com/"):
            pytest.fail(f"no request expected: {url}")
        if url.endswith("/items"):
            return Resp(200, runs[url.split("/")[-2]][0])
        run = url.rsplit("/", 1)[-1]
        return Resp(200, {"data": {"id": run, "status": "SUCCEEDED", "statusMessage": runs[run][1],
                                   "defaultDatasetId": run}})

    monkeypatch.setattr(requests, "post", post)
    monkeypatch.setattr(requests, "get", get)
    return payloads


def apify_payloads(monkeypatch):
    count = iter(range(1, 1000))
    return fake_apify(monkeypatch, lambda payload, headers: [{"offerId": f"a{next(count)}", "title": "Admin",
                                                              "sourceUrl": "https://x"}])


def test_each_keyword_is_searched_in_each_province_within_reach_and_once_fully_remote(tmp_path, monkeypatch):
    payloads = apify_payloads(monkeypatch)
    s = make(tmp_path, {"apify": {"api_key": "k"}, "infojobs": {"use_apify": True, "apify_max_items": 30}})
    recs = s.fetch({"keywords": ["administrativo", "auxiliar administrativo", "secretaria", "recepcionista"],
                    "locations": ["Barcelona, Spain", "Bilbao, Spain", "Remote"]})
    searched = [(p["keyword"], p.get("province"), p.get("workplace")) for p in payloads]
    assert searched == [(kw, where, mode) for kw in ("administrativo", "auxiliar administrativo", "secretaria")
                        for where, mode in (("51", None), ("9", None), (None, "2"))]   # Bilbao, Barcelona, remote
    assert all(p["maxItems"] == 10 for p in payloads)                   # 30 / 3 keywords, for every search
    assert all(p["sort_by"] == "PUBLICATION_DATE" and p["enrichDetails"] is False for p in payloads)
    assert len(recs) == 9


def test_no_remote_search_when_the_profile_refuses_remote_jobs(tmp_path, monkeypatch):
    payloads = apify_payloads(monkeypatch)
    make(tmp_path, APIFY_CFG).fetch({**PROFILE, "locations": ["Barcelona, Spain"]})
    assert [(p.get("province"), p.get("workplace")) for p in payloads] == [("9", None)]


def test_a_profile_with_no_city_in_spain_gets_only_the_remote_search(tmp_path, monkeypatch, capsys):
    payloads = apify_payloads(monkeypatch)
    make(tmp_path, APIFY_CFG).fetch({**PROFILE, "locations": ["Paris, France", "Remote"]})
    assert [(p.get("province"), p.get("workplace")) for p in payloads] == [(None, "2")]
    assert "no InfoJobs province" in capsys.readouterr().out


def test_a_profile_with_nothing_to_search_on_infojobs_calls_nothing(tmp_path, monkeypatch):
    payloads = apify_payloads(monkeypatch)
    s = make(tmp_path, APIFY_CFG)
    assert s.fetch({**PROFILE, "locations": ["Paris, France"]}) == [] and payloads == []
    assert s.fetch_completed is False


def test_apify_is_off_by_default_even_with_an_apify_key(tmp_path, monkeypatch):
    monkeypatch.setattr(requests, "post", lambda *a, **k: pytest.fail("Apify must not be called"))
    monkeypatch.setattr(requests, "get", lambda *a, **k: pytest.fail("no request expected"))
    assert make(tmp_path, {"apify": {"api_key": "k"}}).fetch({"keywords": ["administrativo"]}) == []


def apify_post_spy(monkeypatch):
    tokens = []

    def answer(payload, headers):
        tokens.append(headers["Authorization"].removeprefix("Bearer "))
        return [{"offerId": f"a{len(tokens)}", "title": "Admin", "sourceUrl": "https://x"}]

    fake_apify(monkeypatch, answer)
    return tokens


def test_a_profile_uses_its_own_apify_key(tmp_path, monkeypatch):
    tokens = apify_post_spy(monkeypatch)
    s = make(tmp_path, {"apify": {"api_key": "GLOBALKEY"}})
    s.fetch({"_name": "ADMIN", "keywords": ["administrativo"], "use_apify": True, "apify_api_key": "ADMINKEY",
             "locations": ["Remote"]})
    assert tokens == ["ADMINKEY"]


def test_without_a_profile_key_the_global_key_is_used(tmp_path, monkeypatch):
    tokens = apify_post_spy(monkeypatch)
    s = make(tmp_path, {"apify": {"api_key": "GLOBALKEY"}, "infojobs": {"use_apify": True}})
    s.fetch({"_name": "SG", "keywords": ["administrativo"], "locations": ["Remote"]})
    assert tokens == ["GLOBALKEY"]


def test_profile_can_switch_apify_off_even_when_globally_on(tmp_path, monkeypatch):
    tokens = apify_post_spy(monkeypatch)
    s = make(tmp_path, {"apify": {"api_key": "GLOBALKEY"}, "infojobs": {"use_apify": True}})
    assert s.fetch({"_name": "ADMIN", "keywords": ["administrativo"], "use_apify": False, "locations": ["Remote"]}) == []
    assert tokens == []


def test_profile_can_set_its_own_item_cap(tmp_path, monkeypatch):
    payloads = fake_apify(monkeypatch, lambda payload, headers: [])
    s = make(tmp_path, {"apify": {"api_key": "k"}})
    s.fetch({"_name": "ADMIN", "keywords": ["a", "b"], "use_apify": True, "apify_max_items": 10, "locations": ["Remote"]})
    assert [p["maxItems"] for p in payloads] == [5, 5]


# ── last-run date filter and spend counter (Apify route) ──────────────────────

APIFY_CFG = {"apify": {"api_key": "k"}}
PROFILE = {"_name": "ADMIN", "keywords": ["administrativo"], "use_apify": True, "locations": ["Remote"]}


def job_on(n, day):
    rec = {"offerId": f"a{n}", "title": "Admin", "sourceUrl": "https://x"}
    if day:
        rec["publicationDate"] = f"{day}T10:41:24Z"
    return rec


def test_every_job_apify_returns_is_kept_whatever_its_date(tmp_path, monkeypatch):
    batch = [job_on(1, "2026-09-01"), job_on(2, "2026-09-23"), job_on(3, "2026-09-25"), job_on(4, None)]
    fake_apify(monkeypatch, lambda payload, headers: batch)
    s = make(tmp_path, APIFY_CFG)
    s.since_date = date(2026, 9, 23)
    recs = s.fetch(PROFILE)
    assert [r["offerId"] for r in recs] == ["a1", "a2", "a3", "a4"]   # a date never throws away a downloaded job
    assert s.fetch_completed is True


def test_without_a_since_date_nothing_is_dropped(tmp_path, monkeypatch):
    fake_apify(monkeypatch, lambda payload, headers: [job_on(1, "2020-01-01")])
    s = make(tmp_path, APIFY_CFG)
    assert len(s.fetch(PROFILE)) == 1


def test_hitting_the_cap_with_a_since_date_warns(tmp_path, monkeypatch, capsys):
    fake_apify(monkeypatch, lambda payload, headers: [job_on(1, "2026-09-25"), job_on(2, "2026-09-25")])
    s = make(tmp_path, {**APIFY_CFG, "infojobs": {"apify_max_items": 2}})
    s.since_date = date(2026, 9, 23)
    s.fetch(PROFILE)
    assert "more may exist" in capsys.readouterr().out


def test_a_failed_keyword_means_the_run_is_not_complete(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError("down")
    monkeypatch.setattr(requests, "post", boom)
    s = make(tmp_path, APIFY_CFG)
    s.fetch(PROFILE)
    assert s.fetch_completed is False
    assert not (tmp_path / f"infojobs_api_{date.today().isoformat()}.json").exists()


def test_a_skipped_run_is_not_complete_and_spends_nothing(tmp_path):
    s = make(tmp_path, APIFY_CFG)
    assert s.fetch({"_name": "ADMIN", "keywords": ["administrativo"]}) == []   # use_apify off
    assert s.fetch_completed is False and s.spend_events == []


def test_spend_is_the_difference_of_the_account_counter(tmp_path, monkeypatch):
    readings = iter([{"used": 1.00, "limit": 5.0, "cycle_end": "2026-10-16T23:59:59.999Z"},
                     {"used": 1.12, "limit": 5.0, "cycle_end": "2026-10-16T23:59:59.999Z"}])
    monkeypatch.setattr(InfoJobsApiSource, "_apify_usage", lambda self, key: next(readings))
    fake_apify(monkeypatch, lambda payload, headers: [job_on(1, "2026-09-25")])
    s = make(tmp_path, APIFY_CFG)
    s.fetch(PROFILE)
    (ev,) = s.spend_events
    assert ev["cost_kind"] == "measured" and ev["cost_usd"] == pytest.approx(0.12)
    assert ev["account_month_usd"] == 1.12 and ev["cycle_end"].startswith("2026-10-16")


def test_spend_falls_back_to_the_price_list_when_the_counter_is_unreadable(tmp_path, monkeypatch):
    fake_apify(monkeypatch, lambda payload, headers: [job_on(1, None), job_on(2, None)])
    s = make(tmp_path, APIFY_CFG)
    s.fetch({**PROFILE, "keywords": ["a", "b"], "apify_max_items": 10})
    (ev,) = s.spend_events
    assert ev["cost_kind"] == "estimate"
    assert ev["cost_usd"] == pytest.approx(4 * 0.00108)   # 2 runs, 2 jobs each (billed 4), no per-run fee


def test_a_high_spend_prints_a_warning(tmp_path, monkeypatch, capsys):
    readings = iter([{"used": 3.9, "limit": 5.0, "cycle_end": "x"}, {"used": 4.1, "limit": 5.0, "cycle_end": "x"}])
    monkeypatch.setattr(InfoJobsApiSource, "_apify_usage", lambda self, key: next(readings))
    fake_apify(monkeypatch, lambda payload, headers: [job_on(1, None)])
    make(tmp_path, APIFY_CFG).fetch(PROFILE)
    assert "82% of the Apify monthly credit" in capsys.readouterr().out


def test_no_cap_warning_when_the_oldest_job_returned_is_before_the_since_date(tmp_path, monkeypatch, capsys):
    fake_apify(monkeypatch, lambda payload, headers: [job_on(1, "2026-09-25"), job_on(2, "2026-09-10")])
    s = make(tmp_path, {**APIFY_CFG, "infojobs": {"apify_max_items": 2}})
    s.since_date = date(2026, 9, 23)
    s.fetch(PROFILE)
    assert "more may exist" not in capsys.readouterr().out


def test_a_counter_that_has_not_caught_up_falls_back_to_the_estimate(tmp_path, monkeypatch):
    same = {"used": 0.4755, "limit": 5.0, "cycle_end": "2026-10-16T23:59:59.999Z"}
    monkeypatch.setattr(InfoJobsApiSource, "_apify_usage", lambda self, key: same)   # before == after
    fake_apify(monkeypatch, lambda payload, headers: [job_on(1, None)] * 1)
    s = make(tmp_path, APIFY_CFG)
    s.fetch(PROFILE)
    (ev,) = s.spend_events
    assert ev["cost_kind"] == "estimate" and ev["cost_usd"] == pytest.approx(0.00108)


@pytest.mark.parametrize("days_ago, expected, origin", [
    (None, "ANY", "first run: 30 days back"),
    (0, "_24_HOURS", "last complete run"),    # same day
    (1, "_7_DAYS", "last complete run"),      # yesterday: 24 h would miss yesterday morning
    (6, "_7_DAYS", "last complete run"),
    (7, "_15_DAYS", "last complete run"),
    (14, "_15_DAYS", "last complete run"),
    (15, "ANY", "last complete run"),
])
def test_the_date_and_window_come_from_the_shared_helper(tmp_path, monkeypatch, capsys, days_ago, expected, origin):
    payloads = fake_apify(monkeypatch, lambda payload, headers: [])
    s = make(tmp_path, APIFY_CFG)
    s.since_date = None if days_ago is None else date.today() - timedelta(days=days_ago)
    s.fetch(PROFILE)
    assert [p["since_date"] for p in payloads] == [expected]
    assert f"({origin})" in capsys.readouterr().out


def test_current_actor_record_is_normalized_and_keeps_the_searched_province(tmp_path, monkeypatch):
    rec = {"id": "//www.infojobs.net/terrassa/x/of-i1", "offerCode": "2170f274", "url": "https://www.infojobs.net/terrassa/x/of-i1",
           "title": "ADMINISTRATIU/VA POLIVALENT", "companyName": "SELEX", "workplaceType": "Presencial",
           "publishedAt": "2026-09-25T16:36:11+00:00", "city": "Terrassa", "salaryMin": 20000, "salaryMax": 22000,
           "salaryCurrency": "EUR", "description": "Tareas administrativas"}
    fake_apify(monkeypatch, lambda payload, headers: [rec])
    s = make(tmp_path, APIFY_CFG)
    (raw,) = s.fetch({**PROFILE, "locations": ["Barcelona, Spain", "Remote"]})
    job = s.normalize(raw)
    assert job["external_id"] == "2170f274" and job["company_name"] == "SELEX"
    assert job["location"] == "Terrassa, Barcelona"         # so the Barcelona keep filter accepts it
    assert job["date_posted"] == "2026-09-25" and job["remote"] is False and job["salary_min"] == 20000
    remote = s.normalize({**rec, "workplaceType": "Solo teletrabajo"})
    assert remote["remote"] is True


APIFY_RECORD = {"offerCode": "a1", "url": "https://www.infojobs.net/a1", "title": "Administrativo/a", "companyName": "Acme",
                "city": "Barcelona", "description": "Tareas administrativas"}


@pytest.mark.parametrize("value,loose,shown", [("Solo teletrabajo", False, '["remote"]'),
                                               ("Teletrabajo posible", True, '["unknown"]')])
def test_a_loose_remote_flag_is_tagged(tmp_path, value, loose, shown):
    """V37.16: "Solo teletrabajo" is a clear remote sign (one setting per job, checked on the site); any other remote
    value keeps the job remote with the tag loose_remote, so the jobs page does not show it as Remote."""
    job = make(tmp_path, APIFY_CFG).normalize({**APIFY_RECORD, "workplaceType": value})
    assert (job["remote"], LOOSE_REMOTE in job["tags"], db.listing_values(job)[1]) == (True, loose, shown)


@pytest.mark.parametrize("value", ["Híbrido", "Teletrabajo parcial"])
def test_the_sites_hybrid_setting_is_hybrid(tmp_path, value):
    """V37.17: the site's hybrid setting tags the job hybrid and its location "(hybrid)", so the jobs page shows
    Hybrid."""
    job = make(tmp_path, APIFY_CFG).normalize({**APIFY_RECORD, "province": "Barcelona", "workplaceType": value})
    assert (job["remote"], job["location"], "hybrid" in job["tags"], db.listing_values(job)[1]) == (
        False, "Barcelona, Barcelona (hybrid)", True, '["hybrid"]')


# ── time limit per search (R12) ───────────────────────────────────────────────

class Clock:
    """time.monotonic that a fake request moves forward."""

    def __init__(self, monkeypatch):
        self.now = 1000.0
        monkeypatch.setattr(base.time, "monotonic", lambda: self.now)


LIMIT_60 = {"limits": {"stop_search_after_seconds": 60}, "waits": {"pause_between_requests_seconds": 0}}


def test_an_apify_keyword_waits_no_longer_than_its_time_limit(tmp_path, monkeypatch, capsys):
    clock = Clock(monkeypatch)
    timeouts = []

    fake_apify(monkeypatch, lambda payload, headers: [{"offerId": payload["keyword"], "title": "Admin",
                                                       "sourceUrl": "https://x"}])
    start_run = requests.post

    def fake_post(url, params=None, json=None, headers=None, timeout=None):
        timeouts.append(timeout)
        if json["keyword"] == "b":                     # Apify answers "b" after 200 s
            clock.now += timeout
            raise requests.ReadTimeout("read timed out")
        clock.now += 1
        return start_run(url, params=params, json=json, headers=headers, timeout=timeout)

    monkeypatch.setattr(requests, "post", fake_post)
    s = make(tmp_path, {**APIFY_CFG, **LIMIT_60})
    recs = s.fetch({**PROFILE, "keywords": ["a", "b", "c"]})
    assert [r["offerId"] for r in recs] == ["a", "c"]
    assert timeouts[1] == 60                          # cut from the request's own 70 s to the search's 60 s
    assert "search 'b' fully remote stopped after 60s" in capsys.readouterr().out
    assert [n["search"] for n in s.searches_not_fetched] == ["'b' fully remote"]
    assert s.fetch_completed is False


def test_an_apify_answer_without_a_job_list_is_a_failed_keyword(tmp_path, monkeypatch, capsys):
    def answer(payload, headers):
        if payload["keyword"] == "b":                  # a success code with an error body, no job list
            return {"error": {"type": "run-failed", "message": "Actor run failed"}}
        return [{"offerId": payload["keyword"], "title": "Admin", "sourceUrl": "https://x"}]

    fake_apify(monkeypatch, answer)
    s = make(tmp_path, APIFY_CFG)
    recs = s.fetch({**PROFILE, "keywords": ["a", "b"]})
    assert [r["offerId"] for r in recs] == ["a"]
    assert "search 'b' fully remote failed" in capsys.readouterr().out
    assert [n["search"] for n in s.searches_not_fetched] == ["'b' fully remote"]
    assert s.fetch_completed is False and not s._cache_path().exists()


def test_the_apify_key_is_never_in_the_address(tmp_path, monkeypatch, capsys):
    sent = []

    def fake_post(url, params=None, json=None, headers=None, timeout=None):
        # The request as requests builds it: on an HTTP error, its message holds the full address.
        req = requests.Request("POST", url, params=params, headers=headers, json=json).prepare()
        sent.append(req)
        raise requests.HTTPError(f"404 Client Error: Not Found for url: {req.url}")

    monkeypatch.setattr(requests, "post", fake_post)
    s = make(tmp_path, {"apify": {"api_key": "SECRETKEY"}})
    assert s.fetch(PROFILE) == []
    assert sent[0].headers["Authorization"] == "Bearer SECRETKEY"
    assert "SECRETKEY" not in sent[0].url
    out = capsys.readouterr().out
    assert "search 'administrativo' fully remote failed" in out and "SECRETKEY" not in out
    assert s.searches_not_fetched and "SECRETKEY" not in str(s.searches_not_fetched)


# ── a search the actor could not complete (P540) ──────────────────────────────

FAILED = "Completed with partial results: 0 job offers. 1 search(es) could not be completed — try running them again."


def test_an_apify_search_that_failed_is_run_once_more(tmp_path, monkeypatch, capsys):
    """The actor ends a failed search SUCCEEDED with no job; only its status message says it failed."""
    answers = iter([([], FAILED), [job_on(1, None)]])
    payloads = fake_apify(monkeypatch, lambda payload, headers: next(answers))
    s = make(tmp_path, APIFY_CFG)
    recs = s.fetch(PROFILE)
    assert [r["offerId"] for r in recs] == ["a1"] and len(payloads) == 2
    assert "Apify's search failed" in capsys.readouterr().out
    assert s.searches_not_fetched == [] and s.fetch_completed is True


def test_an_apify_search_that_fails_twice_is_not_fetched_and_keeps_its_jobs(tmp_path, monkeypatch, capsys):
    answers = iter([([job_on(1, None)], FAILED), ([job_on(1, None), job_on(2, None)], FAILED)])
    fake_apify(monkeypatch, lambda payload, headers: next(answers))
    s = make(tmp_path, APIFY_CFG)
    recs = s.fetch(PROFILE)
    assert [r["offerId"] for r in recs] == ["a1", "a2"]
    assert "search 'administrativo' fully remote failed" in capsys.readouterr().out
    assert [n["search"] for n in s.searches_not_fetched] == ["'administrativo' fully remote"]
    assert s.fetch_completed is False and not s._cache_path().exists()


# ── rate limit (R11) ──────────────────────────────────────────────────────────

_APIFY_USAGE = InfoJobsApiSource._apify_usage   # the real one: the autouse stub replaces it


def test_every_apify_call_waits_the_pause_after_the_previous_one(tmp_path, monkeypatch):
    now = [1000.0]
    calls = []                                         # (address, start, end) of each call, 5 s each
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(base.time, "sleep", lambda s: now.__setitem__(0, now[0] + s))
    fake_apify(monkeypatch, lambda payload, headers: [job_on(payload["keyword"], None)])
    start_run, read_run = requests.post, requests.get
    usage = {"data": {"current": {"monthlyUsageUsd": 1.0}, "limits": {"maxMonthlyUsageUsd": 5.0},
                      "monthlyUsageCycle": {"endAt": "2026-12-31"}}}

    def timed(send):
        def call(url, *a, **k):
            start = now[0]
            now[0] += 5
            calls.append((url.split("/v2/")[1], start, now[0]))
            return Resp(200, usage) if url == ij._APIFY_LIMITS_URL else send(url, *a, **k)
        return call

    monkeypatch.setattr(requests, "post", timed(start_run))
    monkeypatch.setattr(requests, "get", timed(read_run))
    monkeypatch.setattr(InfoJobsApiSource, "_apify_usage", _APIFY_USAGE)
    s = make(tmp_path, {**APIFY_CFG, "waits": {"pause_between_requests_seconds": 2}})
    s.fetch({**PROFILE, "keywords": ["a", "b"]})
    assert [c[0].split("/")[0] for c in calls] == ["users", "acts", "actor-runs", "datasets",
                                                   "acts", "actor-runs", "datasets", "users"]   # usage, 2 searches, usage
    assert [start - prev[2] for prev, (_, start, _) in zip(calls, calls[1:])] == [2] * 7
