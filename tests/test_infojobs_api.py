import json
from datetime import date, timedelta

import pytest
import requests
import urllib3

from conftest import with_settings
from storage import db
import fetch.base as base
from fetch import apify
import discovery.sources.passive.infojobs_api as ij
from offer.work_mode import LOOSE_REMOTE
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
    """The Apify route reads the account's usage counter, waits for each run's cost to settle, then reads it; no
    test may reach the network for them or wait."""
    monkeypatch.setattr(InfoJobsApiSource, "_apify_usage", lambda self, key: None)
    monkeypatch.setattr(apify, "_COST_SETTLE_SECONDS", 0)


def make(tmp_path, config=None):
    return InfoJobsApiSource(with_settings({"cache_dir": str(tmp_path), **(config or {})}))


def test_no_apify_key_runs_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: pytest.fail("no request expected"))
    monkeypatch.setattr(requests, "post", lambda *a, **k: pytest.fail("Apify must not be called"))
    assert make(tmp_path, {}).fetch({"keywords": ["a b"]}) == []


def done_log(jobs: int, failed: int = 0) -> str:
    """The actor's log of a run that read `jobs` job pages, `failed` of them failed (its real closing line)."""
    return (f"INFO  [INTERNAL] api search page 1/46 -> 20 vacancy links (totalResults=901, queued=0/{jobs})\n"
            f"INFO  [INTERNAL] DONE | listings=1 details={jobs - failed}/{jobs} (failed={failed}, "
            f"skippedAlreadySeen=0) orgs=0 (failed=0)\nINFO  [Status message]: Run finished.")


def fake_apify(monkeypatch, answer):
    """Apify's calls: start a run (it answers RUNNING), wait for it (SUCCEEDED, "Run finished."), read its jobs,
    read its log. `answer(payload, headers)` gives the run's jobs, or (its jobs, its log). Returns the payloads
    sent. Any other address fails the test."""
    payloads, runs = [], {}

    def post(url, params=None, json=None, headers=None, timeout=None):
        assert url == apify._RUNS_URL.format(actor=InfoJobsApiSource.ACTOR_ID)
        payloads.append(json)
        got = answer(json, headers)
        run = str(len(payloads))
        runs[run] = got if isinstance(got, tuple) else (got, done_log(len(got) if isinstance(got, list) else 0))
        return Resp(201, {"data": {"id": run, "status": "RUNNING", "defaultDatasetId": run}})

    def get(url, params=None, headers=None, timeout=None):
        if not url.startswith("https://api.apify.com/"):
            pytest.fail(f"no request expected: {url}")
        if url.endswith("/items"):
            return Resp(200, runs[url.split("/")[-2]][0])
        if "/logs/" in url:
            log = Resp(200)
            log.text = runs[url.rsplit("/", 1)[-1]][1]
            return log
        run = url.rsplit("/", 1)[-1]
        return Resp(200, {"data": {"id": run, "status": "SUCCEEDED", "statusMessage": "Run finished.",
                                   "defaultDatasetId": run}})

    monkeypatch.setattr(requests, "post", post)
    monkeypatch.setattr(requests, "get", get)
    return payloads


def apify_payloads(monkeypatch):
    count = iter(range(1, 1000))
    return fake_apify(monkeypatch, lambda payload, headers: [{"offerCode": f"a{next(count)}", "title": "Admin",
                                                              "jobUrl": "https://x"}])


def test_each_keyword_is_searched_in_each_province_within_reach_and_once_fully_remote(tmp_path, monkeypatch):
    payloads = apify_payloads(monkeypatch)
    s = make(tmp_path, {"apify": {"api_key": "k"}, "infojobs": {"use_apify": True, "apify_jobs_per_search": 10}})
    keywords = ["administrativo", "auxiliar administrativo", "secretaria", "recepcionista"]
    recs = s.fetch({"keywords": keywords, "locations": ["Barcelona, Spain", "Bilbao, Spain", "Remote"]})
    searched = [(p["query"], p.get("province"), p.get("teleworking")) for p in payloads]
    assert searched == [(kw, where, mode) for kw in keywords for where, mode in
                        (("vizcaya-bizkaia", None), ("barcelona", None), (None, ["remote-only"]))]   # Bilbao, Barcelona, remote
    assert all(p["maxItems"] == 10 for p in payloads)                   # apify_jobs_per_search, for every search
    assert all(p["sortBy"] == "recent" and p["includeDescription"] is True and p["enrichOrganisation"] is False
               and p["enrichEmails"] is False for p in payloads)
    assert len(recs) == 12


def test_no_remote_search_when_the_profile_refuses_remote_jobs(tmp_path, monkeypatch):
    payloads = apify_payloads(monkeypatch)
    make(tmp_path, APIFY_CFG).fetch({**PROFILE, "locations": ["Barcelona, Spain"]})
    assert [(p.get("province"), p.get("teleworking")) for p in payloads] == [("barcelona", None)]


def test_a_profile_with_no_city_in_spain_gets_only_the_remote_search(tmp_path, monkeypatch, capsys):
    payloads = apify_payloads(monkeypatch)
    make(tmp_path, APIFY_CFG).fetch({**PROFILE, "locations": ["Paris, France", "Remote"]})
    assert [(p.get("province"), p.get("teleworking")) for p in payloads] == [(None, ["remote-only"])]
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
        return [{"offerCode": f"a{len(tokens)}", "title": "Admin", "jobUrl": "https://x"}]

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
    s.fetch({"_name": "ADMIN", "keywords": ["a", "b"], "use_apify": True, "apify_jobs_per_search": 5,
             "locations": ["Remote"]})
    assert [p["maxItems"] for p in payloads] == [5, 5]


# ── last-run date filter and spend counter (Apify route) ──────────────────────

APIFY_CFG = {"apify": {"api_key": "k"}}
PROFILE = {"_name": "ADMIN", "keywords": ["administrativo"], "use_apify": True, "locations": ["Remote"]}


def job_on(n, day):
    rec = {"offerCode": f"a{n}", "title": "Admin", "jobUrl": "https://x"}
    if day:
        rec["publishedAt"] = f"{day}T10:41:24Z"
    return rec


def test_every_job_apify_returns_is_kept_whatever_its_date(tmp_path, monkeypatch):
    batch = [job_on(1, "2026-09-01"), job_on(2, "2026-09-23"), job_on(3, "2026-09-25"), job_on(4, None)]
    fake_apify(monkeypatch, lambda payload, headers: batch)
    s = make(tmp_path, APIFY_CFG)
    s.since_date = date(2026, 9, 23)
    recs = s.fetch(PROFILE)
    assert [r["offerCode"] for r in recs] == ["a1", "a2", "a3", "a4"]   # a date never throws away a downloaded job
    assert s.fetch_completed is True


def test_without_a_since_date_nothing_is_dropped(tmp_path, monkeypatch):
    fake_apify(monkeypatch, lambda payload, headers: [job_on(1, "2020-01-01")])
    s = make(tmp_path, APIFY_CFG)
    assert len(s.fetch(PROFILE)) == 1


def test_hitting_the_cap_with_a_since_date_warns(tmp_path, monkeypatch, capsys):
    fake_apify(monkeypatch, lambda payload, headers: [job_on(1, "2026-09-25"), job_on(2, "2026-09-25")])
    s = make(tmp_path, {**APIFY_CFG, "infojobs": {"apify_jobs_per_search": 2}})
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


def test_spend_is_what_apify_charged_for_each_run(tmp_path, monkeypatch):
    """L2: before, the spend was the account's usage counter before and after the runs, which lags (a run of
    60 jobs recorded as $0.000008)."""
    monkeypatch.setattr(InfoJobsApiSource, "_apify_usage", lambda self, key: {
        "used": 1.12, "limit": 5.0, "cycle_end": "2026-10-16T23:59:59.999Z"})   # the same before and after
    charged = {"1": 0.009, "2": 0.001}
    monkeypatch.setattr(InfoJobsApiSource, "_run_cost", lambda self, run_id, key: charged[run_id])
    answers = iter([[job_on(n, None) for n in range(10)], []])
    fake_apify(monkeypatch, lambda payload, headers: next(answers))
    s = make(tmp_path, APIFY_CFG)
    s.fetch({**PROFILE, "keywords": ["a", "b"]})
    (ev,) = s.spend_events
    assert ev["cost_kind"] == "measured" and ev["cost_usd"] == pytest.approx(0.01) and ev["jobs"] == 10
    assert ev["account_month_usd"] == 1.12 and ev["cycle_end"].startswith("2026-10-16")


def test_a_run_whose_cost_cannot_be_read_counts_its_start_and_jobs_at_the_actors_price(tmp_path, monkeypatch):
    charged = {"1": 0.0026, "2": None}
    monkeypatch.setattr(InfoJobsApiSource, "_run_cost", lambda self, run_id, key: charged[run_id])
    fake_apify(monkeypatch, lambda payload, headers: [job_on(1, None), job_on(2, None)])
    s = make(tmp_path, APIFY_CFG)
    s.fetch({**PROFILE, "keywords": ["a", "b"]})
    (ev,) = s.spend_events
    assert ev["cost_kind"] == "estimate" and ev["cost_usd"] == pytest.approx(0.0026 + 0.001 + 2 * 0.0008)


def test_spend_falls_back_to_the_price_list_when_the_counter_is_unreadable(tmp_path, monkeypatch):
    fake_apify(monkeypatch, lambda payload, headers: [job_on(1, None), job_on(2, None)])
    s = make(tmp_path, APIFY_CFG)
    s.fetch({**PROFILE, "keywords": ["a", "b"]})
    (ev,) = s.spend_events
    assert ev["cost_kind"] == "estimate"
    assert ev["cost_usd"] == pytest.approx(2 * 0.001 + 4 * 0.0008)   # 2 runs (a start fee each), 2 jobs each


def test_a_high_spend_prints_a_warning(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(InfoJobsApiSource, "_apify_usage", lambda self, key: {"used": 4.1, "limit": 5.0, "cycle_end": "x"})
    fake_apify(monkeypatch, lambda payload, headers: [job_on(1, None)])
    make(tmp_path, APIFY_CFG).fetch(PROFILE)
    assert "82% of the Apify monthly credit" in capsys.readouterr().out


def test_no_cap_warning_when_the_oldest_job_returned_is_before_the_since_date(tmp_path, monkeypatch, capsys):
    fake_apify(monkeypatch, lambda payload, headers: [job_on(1, "2026-09-25"), job_on(2, "2026-09-10")])
    s = make(tmp_path, {**APIFY_CFG, "infojobs": {"apify_jobs_per_search": 2}})
    s.since_date = date(2026, 9, 23)
    s.fetch(PROFILE)
    assert "more may exist" not in capsys.readouterr().out


# ── keywords of the day under the daily budget (L2) ───────────────────────────

def keywords_of_day(profile, config, searched, left):
    return apify.keywords_to_search(profile, searched, left, InfoJobsApiSource.keyword_cost(profile, config))


def test_apify_keywords_rotate_under_the_daily_budget():
    """L2: before, only the first 3 keywords were ever searched through Apify."""
    keywords = [f"k{n}" for n in range(12)]
    profile = {"keywords": keywords, "locations": ["Barcelona, Spain", "Remote"]}   # 2 searches a keyword
    config = with_settings({"infojobs": {"apify_jobs_per_search": 10}})
    # A keyword costs 2 searches x ($0.001 start + 10 jobs x $0.0008) = $0.018: 8 fit in $0.15
    assert keywords_of_day(profile, config, {}, 0.15) == keywords[:8]
    searched = {k: "2026-12-09" for k in keywords[:8]}
    assert keywords_of_day(profile, config, searched, 0.15) == keywords[8:] + keywords[:4]   # never searched first
    searched = {k: "2026-12-09" for k in keywords} | {"k9": "2026-12-01"}
    assert keywords_of_day(profile, config, searched, 0.15) == ["k9", "k0", "k1", "k2", "k3", "k4", "k5",
                                                                      "k6"]                 # oldest first
    assert keywords_of_day(profile, config, {}, 0.03) == keywords[:1]   # $0.03 left today: one keyword
    assert keywords_of_day(profile, config, {}, 0.0) == []


def test_the_apify_route_searches_only_the_keywords_of_the_day(tmp_path, monkeypatch):
    payloads = apify_payloads(monkeypatch)
    s = make(tmp_path, APIFY_CFG)
    s.keywords_today = ["c"]
    s.fetch({**PROFILE, "keywords": ["a", "b", "c"]})
    assert [p["query"] for p in payloads] == ["c"]


@pytest.mark.parametrize("days_ago, expected, origin", [
    (None, "", "first run: 30 days back"),
    (0, "last-24-hours", "last complete run"),    # same day
    (1, "last-7-days", "last complete run"),      # yesterday: 24 h would miss yesterday morning
    (6, "last-7-days", "last complete run"),
    (7, "last-15-days", "last complete run"),
    (14, "last-15-days", "last complete run"),
    (15, "", "last complete run"),
])
def test_the_date_and_window_come_from_the_shared_helper(tmp_path, monkeypatch, capsys, days_ago, expected, origin):
    payloads = fake_apify(monkeypatch, lambda payload, headers: [])
    s = make(tmp_path, APIFY_CFG)
    s.since_date = None if days_ago is None else date.today() - timedelta(days=days_ago)
    s.fetch(PROFILE)
    assert [p["sinceDate"] for p in payloads] == [expected]
    assert f"({origin})" in capsys.readouterr().out


BARCELONA = {"id": 9, "label": "Barcelona", "slug": "barcelona"}


def test_the_actors_record_is_normalized(tmp_path, monkeypatch):
    """The actor's own record (memo23~infojobs-scraper, its fields as one run returned them)."""
    rec = {"type": "job", "jobId": "c8bc0d22", "offerCode": "c8bc0d22", "title": "Coordinador/a de Gestión SAD",
           "jobUrl": "https://www.infojobs.net/terrassa/coordinador-gestion-sad/of-ic8bc0d22",
           "companyName": "Qida", "city": "Terrassa", "province": BARCELONA, "remoteWork": "Presencial",
           "salary": {"min": 20000, "max": 22000, "currency": "EUR", "period": "year", "gross": True,
                      "raw": "20.000€ - 22.000€ Bruto/año"},
           "requiredSkills": ["Gestión de proyectos"], "description": "Tareas administrativas",
           "publishedAt": "2026-12-11T17:00:45.000+0000",
           "applyUrl": "https://www.infojobs.net/terrassa/coordinador-gestion-sad/of-ic8bc0d22"}
    fake_apify(monkeypatch, lambda payload, headers: [rec])
    s = make(tmp_path, APIFY_CFG)
    (raw,) = s.fetch({**PROFILE, "locations": ["Barcelona, Spain", "Remote"]})
    job = s.normalize(raw)
    assert (job["external_id"], job["title"], job["company_name"], job["url"], job["apply_url"]) == (
        "c8bc0d22", "Coordinador/a de Gestión SAD", "Qida", rec["jobUrl"], rec["applyUrl"])
    assert job["location"] == "Terrassa, Barcelona"         # so the Barcelona keep filter accepts it
    assert job["date_posted"] == "2026-12-11" and job["remote"] is False
    assert (job["salary_min"], job["salary_max"], job["salary_currency"]) == (20000, 22000, "EUR")
    assert job["tags"] == ["Gestión de proyectos", "onsite"] and job["description"] == "Tareas administrativas"
    assert s.normalize({**rec, "remoteWork": "Solo teletrabajo"})["remote"] is True


def detail_log(*jobs: tuple[int, dict]) -> str:
    """The actor's log of a run: one line per job page read (its place in InfoJobs's list, in the order the pages
    finished), then its closing line."""
    lines = [f"INFO  [INTERNAL] detail #{n} OK: {r['title']} ({r['companyName']}) | Salario no disponible"
             for n, r in jobs]
    return "\n".join(lines) + "\n" + done_log(len(jobs))


def test_a_republished_job_s_date_is_its_republication_date(tmp_path, monkeypatch):
    """InfoJobs lists a search newest first by its latest publication; the actor returns the jobs in the order their
    pages finished and gives only the first publication date (one run: administrativo, Barcelona, last-7-days)."""
    day = lambda n: (date.today() - timedelta(days=n)).isoformat()
    new = {"offerCode": "n", "title": "Administrativo/a", "companyName": "Humans HR", "publishedAt": f"{day(0)}T11:15:01.000+0000"}
    again = {"offerCode": "r", "title": "administrativo/a gestión servicios", "companyName": "IB FACILITY SERVICE SLU",
             "publishedAt": f"{day(40)}T16:44:16.000+0000"}
    yesterday = {"offerCode": "y", "title": "Coordinador/a", "companyName": "Qida", "publishedAt": f"{day(1)}T17:00:45.000+0000"}
    last = {"offerCode": "l", "title": "administrativa compras", "companyName": "TRUST4 INDUSTRIES S.L.",
            "publishedAt": f"{day(30)}T15:23:40.000+0000"}
    batch = [yesterday, new, last, again]
    fake_apify(monkeypatch, lambda payload, headers: (
        [dict(r) for r in batch], detail_log((3, yesterday), (1, new), (4, last), (2, again))))
    s = make(tmp_path, APIFY_CFG)
    s.since_date = date.today() - timedelta(days=3)                   # window last-7-days
    dates = {r["offerCode"]: s.normalize(r)["date_posted"] for r in s.fetch(PROFILE)}
    assert dates == {"n": day(0),     # new: its own date
                     "r": day(1),     # listed above a job published yesterday
                     "y": day(1),
                     "l": day(7)}     # last of the list: inside the window, so at least its first day


def test_a_job_missing_from_the_log_keeps_its_date_and_is_warned(tmp_path, monkeypatch, capsys):
    day = lambda n: (date.today() - timedelta(days=n)).isoformat()
    rec = {"offerCode": "r", "title": "Admin", "companyName": "X", "publishedAt": f"{day(40)}T16:44:16.000+0000"}
    fake_apify(monkeypatch, lambda payload, headers: ([rec], done_log(1)))
    s = make(tmp_path, APIFY_CFG)
    (raw,) = s.fetch(PROFILE)                                          # no window: nothing bounds its date
    assert s.normalize(raw)["date_posted"] == day(40)
    assert "1 of 1 jobs not in its log" in capsys.readouterr().out


def test_a_monthly_salary_is_a_tag_and_no_salary_is_empty(tmp_path):
    rec = {**APIFY_RECORD, "salary": {"min": 1500, "max": None, "currency": "EUR", "period": "month"}}
    job = make(tmp_path, APIFY_CFG).normalize(rec)
    assert (job["salary_min"], job["salary_max"], "EUR 1500 per month" in job["tags"]) == (None, None, True)
    job = make(tmp_path, APIFY_CFG).normalize({**APIFY_RECORD, "salary": None})
    assert (job["salary_min"], job["salary_max"], job["tags"]) == (None, None, [])


def test_a_job_without_its_province_gets_the_searched_one(tmp_path, monkeypatch):
    fake_apify(monkeypatch, lambda payload, headers: [{**APIFY_RECORD, "city": "Terrassa"}])
    s = make(tmp_path, APIFY_CFG)
    (raw,) = s.fetch({**PROFILE, "locations": ["Barcelona, Spain"]})
    assert s.normalize(raw)["location"] == "Terrassa, Barcelona"


def test_a_job_keeps_the_keyword_and_place_of_its_search(tmp_path, monkeypatch):
    count = iter(range(1, 1000))
    fake_apify(monkeypatch, lambda payload, headers: [{**APIFY_RECORD, "offerCode": f"a{next(count)}"}])
    s = make(tmp_path, APIFY_CFG)
    in_province, remote = s.fetch({**PROFILE, "locations": ["Barcelona, Spain", "Remote"]})
    assert in_province["search"] == {"keyword": "administrativo", "province": "Barcelona", "fully_remote": False}
    assert remote["search"] == {"keyword": "administrativo", "province": None, "fully_remote": True}
    assert s.normalize(remote)["raw_data"]["search"] == remote["search"]


APIFY_RECORD = {"offerCode": "a1", "jobUrl": "https://www.infojobs.net/a1", "title": "Administrativo/a", "companyName": "Acme",
                "city": "Barcelona", "description": "Tareas administrativas"}


@pytest.mark.parametrize("value,loose,shown", [("Solo teletrabajo", False, '["remote"]'),
                                               ("Teletrabajo posible", True, '["unknown"]')])
def test_a_loose_remote_flag_is_tagged(tmp_path, value, loose, shown):
    """V37.16: "Solo teletrabajo" is a clear remote sign (one setting per job, checked on the site); any other remote
    value keeps the job remote with the tag loose_remote, so the jobs page does not show it as Remote."""
    job = make(tmp_path, APIFY_CFG).normalize({**APIFY_RECORD, "remoteWork": value})
    assert (job["remote"], LOOSE_REMOTE in job["tags"], db.listing_values(job)[1]) == (True, loose, shown)


@pytest.mark.parametrize("value", ["Híbrido", "Teletrabajo parcial"])
def test_the_sites_hybrid_setting_is_hybrid(tmp_path, value):
    """V37.17: the site's hybrid setting tags the job hybrid and its location "(hybrid)", so the jobs page shows
    Hybrid."""
    job = make(tmp_path, APIFY_CFG).normalize({**APIFY_RECORD, "province": BARCELONA, "remoteWork": value})
    assert (job["remote"], job["location"], "hybrid" in job["tags"], db.listing_values(job)[1]) == (
        False, "Barcelona, Barcelona (hybrid)", True, '["hybrid"]')


@pytest.mark.parametrize("description,tags,shown", [
    ("Tareas administrativas", ["onsite"], '["onsite"]'),
    ("Trabajo presencial y 1 día de teletrabajo a la semana.", ["hybrid"], '["hybrid"]')])
def test_the_sites_on_site_setting_is_on_site(tmp_path, description, tags, shown):
    """V37.18: the site's on-site setting tags the job onsite, so the jobs page shows On-site; an ad naming a home day
    each week wins."""
    job = make(tmp_path, APIFY_CFG).normalize({**APIFY_RECORD, "remoteWork": "Presencial", "description": description})
    assert (job["remote"], job["tags"], db.listing_values(job)[1]) == (False, tags, shown)


def test_work_mode_and_date_come_from_the_shared_helpers(tmp_path, monkeypatch):
    """P108: the ad's own words decide the work mode (work_mode.py), the site's setting backs it; the date is
    read by dates.date_value. Real record: set "Presencial", its ad names a home day each week."""
    read = []
    monkeypatch.setattr(ij, "date_value", lambda value: read.append(value) or "2026-09-25")
    job = make(tmp_path, APIFY_CFG).normalize({
        **APIFY_RECORD, "title": "HR Generalist", "province": BARCELONA, "remoteWork": "Presencial",
        "publishedAt": "2026-09-25T16:36:11+00:00",
        "description": "Trabajo presencial en Parets y tras el período de formación 1 día de teletrabajo a la semana."})
    assert (job["remote"], job["location"], "hybrid" in job["tags"], db.listing_values(job)[1]) == (
        False, "Barcelona, Barcelona (hybrid)", True, '["hybrid"]')
    assert (read, job["date_posted"]) == (["2026-09-25T16:36:11+00:00"], "2026-09-25")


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

    fake_apify(monkeypatch, lambda payload, headers: [{"offerCode": payload["query"], "title": "Admin",
                                                       "jobUrl": "https://x"}])
    start_run = requests.post

    def fake_post(url, params=None, json=None, headers=None, timeout=None):
        timeouts.append(timeout)
        if json["query"] == "b":                     # Apify answers "b" after 200 s
            clock.now += timeout
            raise requests.ReadTimeout("read timed out")
        clock.now += 1
        return start_run(url, params=params, json=json, headers=headers, timeout=timeout)

    monkeypatch.setattr(requests, "post", fake_post)
    s = make(tmp_path, {**APIFY_CFG, **LIMIT_60})
    recs = s.fetch({**PROFILE, "keywords": ["a", "b", "c"]})
    assert [r["offerCode"] for r in recs] == ["a", "c"]
    assert timeouts[1] == 60                          # cut from the request's own 70 s to the search's 60 s
    assert "search 'b' fully remote stopped after 60s" in capsys.readouterr().out
    assert [n["search"] for n in s.searches_not_fetched] == ["'b' fully remote"]
    assert s.fetch_completed is False


def test_an_apify_answer_without_a_job_list_is_a_failed_keyword(tmp_path, monkeypatch, capsys):
    def answer(payload, headers):
        if payload["query"] == "b":                  # a success code with an error body, no job list
            return {"error": {"type": "run-failed", "message": "Actor run failed"}}
        return [{"offerCode": payload["query"], "title": "Admin", "jobUrl": "https://x"}]

    fake_apify(monkeypatch, answer)
    s = make(tmp_path, APIFY_CFG)
    recs = s.fetch({**PROFILE, "keywords": ["a", "b"]})
    assert [r["offerCode"] for r in recs] == ["a"]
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


# ── a search the actor could not complete (P540, P553) ───────────────────────

def test_a_search_whose_log_counts_failed_job_pages_is_run_once_more(tmp_path, monkeypatch, capsys):
    """The actor ends a search with failed requests SUCCEEDED, "Run finished."; only its log's DONE line counts
    them."""
    answers = iter([([], done_log(1, failed=1)), [job_on(1, None)]])
    payloads = fake_apify(monkeypatch, lambda payload, headers: next(answers))
    s = make(tmp_path, APIFY_CFG)
    recs = s.fetch(PROFILE)
    assert [r["offerCode"] for r in recs] == ["a1"] and len(payloads) == 2
    assert "Apify's search failed (DONE | listings=1 details=0/1 (failed=1" in capsys.readouterr().out
    assert s.searches_not_fetched == [] and s.fetch_completed is True


def test_a_search_that_fails_twice_is_not_fetched_and_keeps_its_jobs(tmp_path, monkeypatch, capsys):
    answers = iter([([job_on(1, None)], done_log(2, failed=1)), ([job_on(1, None), job_on(2, None)], done_log(3, failed=1))])
    fake_apify(monkeypatch, lambda payload, headers: next(answers))
    s = make(tmp_path, APIFY_CFG)
    recs = s.fetch(PROFILE)
    assert [r["offerCode"] for r in recs] == ["a1", "a2"]
    assert "search 'administrativo' fully remote failed" in capsys.readouterr().out
    (missed,) = s.searches_not_fetched
    assert missed["search"] == "'administrativo' fully remote" and "details=2/3 (failed=1" in missed["reason"]
    assert s.fetch_completed is False and not s._cache_path().exists()


def test_a_search_whose_log_does_not_say_it_finished_is_not_fetched(tmp_path, monkeypatch, capsys):
    fake_apify(monkeypatch, lambda payload, headers: ([job_on(1, None)], "INFO  [Status message]: Run finished."))
    s = make(tmp_path, APIFY_CFG)
    s.fetch(PROFILE)
    (missed,) = s.searches_not_fetched
    assert "its log has no DONE line" in missed["reason"] and s.fetch_completed is False


# ── rate limit (R11) ──────────────────────────────────────────────────────────

_APIFY_USAGE = InfoJobsApiSource._apify_usage   # the real one: the autouse stub replaces it


def test_every_apify_call_waits_the_pause_after_the_previous_one(tmp_path, monkeypatch):
    now = [1000.0]
    calls = []                                         # (address, start, end) of each call, 5 s each
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(base.time, "sleep", lambda s: now.__setitem__(0, now[0] + s))
    fake_apify(monkeypatch, lambda payload, headers: [job_on(payload["query"], None)])
    start_run, read_run = requests.post, requests.get
    usage = {"data": {"current": {"monthlyUsageUsd": 1.0}, "limits": {"maxMonthlyUsageUsd": 5.0},
                      "monthlyUsageCycle": {"endAt": "2026-12-31"}}}

    def timed(send):
        def call(url, *a, **k):
            start = now[0]
            now[0] += 5
            calls.append((url.split("/v2/")[1], start, now[0]))
            return Resp(200, usage) if url == apify._LIMITS_URL else send(url, *a, **k)
        return call

    monkeypatch.setattr(requests, "post", timed(start_run))
    monkeypatch.setattr(requests, "get", timed(read_run))
    monkeypatch.setattr(InfoJobsApiSource, "_apify_usage", _APIFY_USAGE)
    s = make(tmp_path, {**APIFY_CFG, "waits": {"pause_between_requests_seconds": 2}})
    s.fetch({**PROFILE, "keywords": ["a", "b"]})
    assert [c[0].split("/")[0] for c in calls] == ["acts", "actor-runs", "datasets", "logs", "acts", "actor-runs",
                                                   "datasets", "logs", "actor-runs", "actor-runs", "users"]
    # 2 searches (run, wait, jobs, log), their costs, usage
    assert [start - prev[2] for prev, (_, start, _) in zip(calls, calls[1:])] == [2] * 10


# ── a lost connection to api.apify.com (P555) ─────────────────────────────────

def lost_connection(sent: bool) -> requests.ConnectionError:
    """requests' error for a lost connection: the connection never opened (`sent` False), or broke once the
    request was sent."""
    if sent:
        return requests.ConnectionError(urllib3.exceptions.ProtocolError("Connection aborted.",
                                                                         ConnectionResetError(10054, "reset")))
    return requests.ConnectionError(urllib3.exceptions.MaxRetryError(
        None, apify._RUNS_URL.format(actor=InfoJobsApiSource.ACTOR_ID), urllib3.exceptions.NewConnectionError(None, "Failed to establish a new connection")))


def test_a_connection_error_on_the_dataset_read_is_retried_and_the_run_is_not_started_again(tmp_path, monkeypatch,
                                                                                           capsys):
    payloads = fake_apify(monkeypatch, lambda payload, headers: [job_on(1, None)])
    read_run, failures = requests.get, iter([lost_connection(sent=True)])

    def get(url, *a, **k):
        if url.endswith("/items"):
            error = next(failures, None)
            if error:
                raise error
        return read_run(url, *a, **k)

    monkeypatch.setattr(requests, "get", get)
    s = make(tmp_path, APIFY_CFG)
    recs = s.fetch(PROFILE)
    assert [r["offerCode"] for r in recs] == ["a1"] and len(payloads) == 1
    assert "lost the connection to api.apify.com" in capsys.readouterr().out
    assert s.searches_not_fetched == [] and s.fetch_completed is True


def test_a_run_whose_start_never_reached_apify_is_started_once_more(tmp_path, monkeypatch):
    payloads = fake_apify(monkeypatch, lambda payload, headers: [job_on(1, None)])
    start_run, failures = requests.post, iter([lost_connection(sent=False)])

    def post(url, *a, **k):
        error = next(failures, None)
        if error:
            raise error
        return start_run(url, *a, **k)

    monkeypatch.setattr(requests, "post", post)
    s = make(tmp_path, APIFY_CFG)
    assert [r["offerCode"] for r in s.fetch(PROFILE)] == ["a1"] and len(payloads) == 1
    assert s.searches_not_fetched == []


def test_a_run_whose_start_broke_once_sent_is_not_started_again(tmp_path, monkeypatch):
    sent = []

    def post(url, *a, **k):
        sent.append(url)
        raise lost_connection(sent=True)

    monkeypatch.setattr(requests, "post", post)
    s = make(tmp_path, APIFY_CFG)
    assert s.fetch(PROFILE) == [] and len(sent) == 1
    assert [n["search"] for n in s.searches_not_fetched] == ["'administrativo' fully remote"]
    assert s.fetch_completed is False


def test_an_answer_with_no_job_says_which_kind_it_was(tmp_path, monkeypatch, capsys):
    """P574 (R10, S54): a run with no job whose log says InfoJobs found none (the actor's line for "zqxwvjkp":
    "api search page 1/1 -> 0 vacancy links (totalResults=0, queued=0/10)") is named the site's own "no results";
    a run with no job and no such line, an empty data list; an answer with no job list is named so and listed as
    not fetched; a run with jobs is named nothing."""
    none_found = ("INFO  [INTERNAL] api search page 1/1 -> 0 vacancy links (totalResults=0, queued=0/10)\n"
                  "INFO  [INTERNAL] DONE | listings=1 details=0/0 (failed=0, skippedAlreadySeen=0) orgs=0 (failed=0)")
    answers = {"zqxwvjkp": ([], none_found), "empty": [], "nolist": {"error": "no items"}}
    fake_apify(monkeypatch, lambda payload, headers: answers.get(
        payload["query"], [{"offerCode": "a1", "title": "Admin", "jobUrl": "https://x"}]))
    source = make(tmp_path, APIFY_CFG)
    records = source.fetch({**PROFILE, "keywords": ["zqxwvjkp", "empty", "nolist", "administrativo"]})

    assert [r["offerCode"] for r in records] == ["a1"]
    assert source.empty_answers == [
        {"search": "'zqxwvjkp' fully remote", "kind": base.SITE_NO_RESULTS},
        {"search": "'empty' fully remote", "kind": base.EMPTY_DATA_LIST},
        {"search": "'nolist' fully remote", "kind": base.NO_JOB_LIST}]
    assert [(s["search"], s["reason"]) for s in source.searches_not_fetched] == [
        ("'nolist' fully remote", f"error: {base.NO_JOB_LIST}")]
    assert "'zqxwvjkp' fully remote: no job, the site's own \"no results\"" in capsys.readouterr().out
