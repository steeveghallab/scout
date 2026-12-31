from datetime import date, timedelta

import requests

from conftest import with_settings
import discovery.base as base
from discovery.sources.passive.workable import WorkableSource


def make(tmp_path, **config):
    return WorkableSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                                         **config}))


def test_the_city_is_searched_without_its_country(tmp_path, monkeypatch):
    """P332: "Madrid, Spain" is searched as "Madrid"."""
    source = make(tmp_path)
    searches = []
    monkeypatch.setattr(source, "_get", lambda params: searches.append(params) or {"jobs": []})
    source._fetch_search({"keywords": ["scrum"], "locations": ["Madrid, Spain", "Remote"]})
    assert [s.get("location") for s in searches] == [None, "Madrid"]


class Resp:
    def __init__(self, status=200, body=None):
        self.status_code, self._body = status, body or {}

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} Client Error")


def _search_site(monkeypatch, codes=None, jobs_by_query=None):
    """jobs.workable.com/api/v1/jobs: each query answers its code in `codes` (default 200) with one job,
    unless listed in `jobs_by_query`. Every call's params recorded."""
    calls = []

    def get(url, params=None, headers=None, timeout=None):
        calls.append(params)
        query = params["query"]
        code = (codes or {}).get(query, 200)
        if jobs_by_query is not None:
            jobs = jobs_by_query.get(query, [])
        else:
            jobs = [{"id": f"{query}-1", "title": query}]
        return Resp(code, {"jobs": jobs, "nextPageToken": None, "totalSize": len(jobs)})

    monkeypatch.setattr(requests, "get", get)
    return calls


def _board_site(monkeypatch, codes=None):
    """apply.workable.com board requests: each token answers its code in `codes` (default 200) with one job."""
    asked = []

    def post(url, json=None, headers=None, timeout=None):
        token = url.rsplit("/", 2)[-2]
        asked.append(token)
        code = (codes or {}).get(token, 200)
        return Resp(code, {"results": [{"shortcode": token, "title": "Product Ops"}]})

    monkeypatch.setattr(requests, "post", post)
    return asked


PROFILE = {"keywords": ["scrum"], "locations": ["Remote"]}


def test_a_failed_search_is_reported_and_the_others_still_run(tmp_path, monkeypatch, capsys):
    """P272 (R10): a search that answers 403, 404 or 429 (after its retry) is printed and listed as not
    fetched; the other searches still run, and the partial result is not cached."""
    _search_site(monkeypatch, codes={"scrum": 403, "tech lead": 200})
    monkeypatch.setattr(requests, "post", lambda *a, **kw: Resp(200, {"results": []}))
    source = make(tmp_path, workable={"tokens": {}})
    records = source.fetch({"keywords": ["scrum", "tech lead"], "locations": ["Remote"]})

    assert [r["id"] for r in records] == ["tech lead-1"]
    assert [(s["search"], s["reason"]) for s in source.searches_not_fetched] == [
        ("'scrum' {'workplace': 'remote'}", "error: 403 Client Error")]
    assert "search 'scrum' {'workplace': 'remote'} failed" in capsys.readouterr().out
    assert source._load_cache() is None
    assert source.fetch_completed is False


def test_a_404_company_board_is_reported_like_any_other_error(tmp_path, monkeypatch, capsys):
    """P272 (R10): a company board that answers 404 is printed and listed as not fetched, not skipped
    silently; the other boards are still read."""
    _search_site(monkeypatch, jobs_by_query={})
    asked = _board_site(monkeypatch, codes={"b": 404})
    source = make(tmp_path, workable={"tokens": {"a": "A", "b": "B"}})
    records = source.fetch({"keywords": [], "locations": []})

    assert asked == ["a", "b"]
    assert [r["_token"] for r in records] == ["a"]
    assert [(s["search"], s["reason"]) for s in source.searches_not_fetched] == [
        ("company board 'b'", "error: 404 Client Error")]
    assert "search company board 'b' failed" in capsys.readouterr().out
    assert source._load_cache() is None


def test_each_request_waits_the_pause_between_requests(tmp_path, monkeypatch):
    """P273 (R11): workable has no published rate limit, so the shared default wait applies between
    two requests to the same host — the search's (jobs.workable.com) and the boards' (apply.workable.com)."""
    now, slept = [1000.0], []
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])

    def sleep(seconds):
        slept.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(base.time, "sleep", sleep)
    _search_site(monkeypatch)
    _board_site(monkeypatch)
    source = make(tmp_path, waits={"pause_between_requests_seconds": 2}, workable={"tokens": {"a": "A", "b": "B"}})
    source.fetch({"keywords": ["scrum", "lead"], "locations": ["Remote"]})

    assert slept.count(2) == 2   # one between the 2 search requests, one between the 2 board requests


def test_the_search_asks_for_jobs_since_the_last_complete_run(tmp_path, monkeypatch):
    """P270 (R7): the search sends day_range, the days back to the last complete run (checked live
    2026-10-27: Workable's day_range takes any number of days, not fixed buckets)."""
    calls = _search_site(monkeypatch)
    _board_site(monkeypatch)
    source = make(tmp_path, workable={"tokens": {}})
    source.since_date = date.today() - timedelta(days=5)
    source.fetch(PROFILE)

    assert all(c["day_range"] == 6 for c in calls)   # that day included


def test_a_first_run_asks_one_month_back(tmp_path, monkeypatch):
    """P270 (R7): no last complete run yet: day_range is config's first_run.days_back."""
    calls = _search_site(monkeypatch)
    _board_site(monkeypatch)
    source = make(tmp_path, workable={"tokens": {}}, first_run={"days_back": 30})
    source.fetch(PROFILE)

    assert all(c["day_range"] == 31 for c in calls)   # that day included


def test_a_board_job_is_dropped_by_its_own_hybrid_text_not_the_board_flag(tmp_path, monkeypatch):
    """P271: a board job the board flags remote, whose ad says it is hybrid in a city outside the
    profile's places, is read as hybrid from the ad (work_mode) and dropped like any other distant
    on-site job -- not kept as an open remote job because the board's own flag said "remote"."""
    source = make(tmp_path)
    monkeypatch.setattr(source, "_fetch_description", lambda url: "This is a hybrid role: 3 days a week in our Milan office.")
    raw = {"shortcode": "x1", "title": "Ops Manager", "city": "Milan", "country": "Italy",
           "workplace": "remote", "url": "https://jobs.example/x1"}
    normalized = source._normalize_board(raw)
    assert normalized["remote"] is False
    assert normalized["location"] == "Milan, Italy (hybrid)"


def test_a_search_job_is_read_remote_only_when_the_ad_itself_says_so(tmp_path, monkeypatch):
    """P271: a search job the site flags remote, whose ad describes a hybrid role, is read as hybrid
    (work_mode on title + description) -- the ad's own words win over the site's workplace dropdown."""
    source = make(tmp_path)
    raw = {"id": "s1", "title": "Ops Manager", "workplace": "remote",
           "location": {"city": "Milan", "subregion": None, "countryName": "Italy"},
           "description": "This is a hybrid role: 3 days a week in our Milan office."}
    normalized = source._normalize_search(raw)
    assert normalized["remote"] is False
    assert normalized["location"] == "Milan, Italy (hybrid)"


def test_a_workable_ad_with_bold_marks_between_its_words_is_hybrid(tmp_path):
    """P664 (R9): "<strong>Format</strong>: Hybrid" in an ad the site flags remote is read as hybrid: the work mode
    is read from the clean description, the one saved in the job."""
    raw = {"id": "s1", "title": "Senior Project Manager (Influencer Marketing)", "workplace": "remote",
           "location": {"city": "", "subregion": None, "countryName": "Spain"},
           "description": "<p><strong>Format</strong>: Hybrid</p><p><strong>Duration</strong>: 6 months</p>"}
    normalized = make(tmp_path)._normalize_search(raw)
    assert normalized["remote"] is False
    assert normalized["location"] == "Spain (hybrid)"
    assert normalized["description"] == "Format: Hybrid\n\nDuration: 6 months"


def test_a_search_over_its_time_limit_is_not_asked_for(tmp_path, monkeypatch, capsys):
    """P428 (R12, S18): each keyword+place search is one search; past limits.stop_search_after_seconds
    before its request, no request is sent, the search is printed and listed as not fetched, and the
    next search is still tried."""
    clock = iter(range(0, 10**6, 1000))
    monkeypatch.setattr(base.time, "monotonic", lambda: float(next(clock)))
    calls = _search_site(monkeypatch)
    source = make(tmp_path, limits={"stop_search_after_seconds": 300}, workable={"tokens": {}})
    records = source.fetch({"keywords": ["scrum", "lead"], "locations": ["Remote"]})

    assert records == []
    assert calls == []
    assert [s["search"] for s in source.searches_not_fetched] == [
        "'scrum' {'workplace': 'remote'}", "'lead' {'workplace': 'remote'}"]
    assert "search 'scrum' {'workplace': 'remote'} stopped after 300s" in capsys.readouterr().out
    assert source.fetch_completed is False


def test_the_fetch_is_complete_only_when_every_search_and_board_ran(tmp_path, monkeypatch):
    """P270/P272 (R7): every search and board read: the fetch is complete, so the last-run date can
    advance; one failed, or the profile's cap stopped a part early: not complete."""
    _search_site(monkeypatch)
    _board_site(monkeypatch)
    source = make(tmp_path, workable={"tokens": {"a": "A"}})
    source.fetch(PROFILE)
    assert source.fetch_completed is True

    _search_site(monkeypatch, codes={"scrum": 500})
    _board_site(monkeypatch)
    source = make(tmp_path / "failed", workable={"tokens": {"a": "A"}})
    source.fetch(PROFILE)
    assert source.fetch_completed is False

    _search_site(monkeypatch)
    _board_site(monkeypatch)
    source = make(tmp_path / "cap", workable={"tokens": {"a": "A", "b": "B"}})
    monkeypatch.setattr(source, "_prepare", lambda raw, profile: raw)
    source._profile = {**PROFILE, "max_jobs_per_source": 1}
    source.fetch({**PROFILE, "max_jobs_per_source": 1})
    assert source.fetch_completed is False


def test_an_answer_with_no_job_says_which_kind_it_was(tmp_path, monkeypatch, capsys):
    """P607 (R10, S54): a search whose job list is empty (the site's answer to "zqxwvjkp": jobs [], totalSize 0) and
    a board whose results are empty (skyscanner, live) are read and named an empty data list; a search or board
    answer with no job list is named so and listed as not fetched; an answer with jobs is named nothing."""
    answers = {"empty": {"title": "Workable", "totalSize": 0, "jobs": [], "autoAppliedFilters": {}},
               "nolist": {"title": "Workable"}}
    monkeypatch.setattr(requests, "get", lambda url, params=None, headers=None, timeout=None: Resp(
        200, answers.get(params["query"], {"jobs": [{"id": "1", "title": "Scrum"}], "totalSize": 1})))
    boards = {"e": {"results": [], "total": 0}, "n": {}, "j": {"results": [{"shortcode": "j", "title": "PO"}]}}
    monkeypatch.setattr(requests, "post", lambda url, json=None, headers=None, timeout=None: Resp(
        200, boards[url.rsplit("/", 2)[-2]]))
    source = make(tmp_path, workable={"tokens": {"e": "E", "n": "N", "j": "J"}})
    records = source.fetch({"keywords": ["empty", "nolist", "scrum"], "locations": ["Remote"]})

    assert [r.get("id") or r.get("shortcode") for r in records] == ["1", "j"]
    assert source.empty_answers == [
        {"search": "'empty' {'workplace': 'remote'}", "kind": base.EMPTY_DATA_LIST},
        {"search": "'nolist' {'workplace': 'remote'}", "kind": base.NO_JOB_LIST},
        {"search": "company board 'e'", "kind": base.EMPTY_DATA_LIST},
        {"search": "company board 'n'", "kind": base.NO_JOB_LIST}]
    assert [(s["search"], s["reason"]) for s in source.searches_not_fetched] == [
        ("'nolist' {'workplace': 'remote'}", f"error: {base.NO_JOB_LIST}"),
        ("company board 'n'", f"error: {base.NO_JOB_LIST}")]
    assert "'empty' {'workplace': 'remote'}: no job, empty data list" in capsys.readouterr().out


def test_no_company_board_is_written_in_the_code(tmp_path, monkeypatch):
    """P614 (R2): with no `workable.tokens` in config, no company board is asked; only the search runs."""
    _search_site(monkeypatch)
    asked = _board_site(monkeypatch)
    make(tmp_path).fetch(PROFILE)
    assert asked == []


def _limited(tmp_path, limit=10):
    return make(tmp_path, workable={"tokens": {}}, sources={"workable": {"requests_per_run": limit}})


def test_a_run_asks_at_most_its_requests_per_run_in_the_order_given(tmp_path, monkeypatch, capsys):
    """P668 (R11): Workable answers 10 requests, then refuses for hours. A run asks 10 searches of the 12, in the
    order run_jobs.py gives, each from its own day; the 2 others wait for a later run and are no error."""
    calls = _search_site(monkeypatch)
    profile = {"keywords": [f"k{n:02}" for n in range(12)], "locations": ["Remote"]}
    names = list(WorkableSource.search_names(profile))
    source = _limited(tmp_path)
    five_days_ago = (date.today() - timedelta(days=5)).isoformat()
    source.keywords_today = {names[11]: None, **dict.fromkeys(names[:11], five_days_ago)}
    source.fetch(profile)

    assert [c["query"] for c in calls] == ["k11"] + [f"k{n:02}" for n in range(9)]
    assert [c["day_range"] for c in calls] == [31] + [6] * 9
    assert source.searches_done == source.searches_tried == [names[11], *names[:9]]
    assert source.searches_not_fetched == []
    assert source.fetch_completed is False
    assert f"2 searches wait for a later run: {names[9]}, {names[10]}" in capsys.readouterr().out


def test_after_a_429_no_more_search_is_asked(tmp_path, monkeypatch):
    """P668 (R11): a 429 (Retry-After: 0) is not asked again and ends the run's searches; the refused search keeps
    its turn, the ones not asked are no error."""
    calls = _search_site(monkeypatch, codes={"b": 429})
    source = _limited(tmp_path)
    records = source.fetch({"keywords": ["a", "b", "c"], "locations": ["Remote"]})

    assert [c["query"] for c in calls] == ["a", "b"]
    assert [r["id"] for r in records] == ["a-1"]
    a, b, _ = WorkableSource.search_names({"keywords": ["a", "b", "c"], "locations": ["Remote"]})
    assert source.searches_done == source.searches_tried == [a]
    assert source.searches_not_fetched == [{"search": b, "reason": "error: 429 Client Error"}]


def test_a_search_longer_than_the_requests_left_keeps_its_jobs_and_is_not_done(tmp_path, monkeypatch):
    """P668: a search still going at the run's last request is listed as not fetched, the jobs of its pages kept;
    it is tried, so the other searches go before it next time, and not done, so it keeps its day."""
    pages = iter(range(100))
    monkeypatch.setattr(requests, "get", lambda *a, **kw: Resp(
        200, {"jobs": [{"id": next(pages), "title": "a"}], "nextPageToken": "next"}))
    source = _limited(tmp_path, limit=3)
    records = source.fetch(PROFILE)

    assert [r["id"] for r in records] == [0, 1, 2]
    assert source.searches_done == []
    assert source.searches_tried == ["'scrum' {'workplace': 'remote'}"]
    assert [s["reason"] for s in source.searches_not_fetched] == [
        "error: the run's 3 requests (requests_per_run) are used; its pages not read yet are not fetched"]
