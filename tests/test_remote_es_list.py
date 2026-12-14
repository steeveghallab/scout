"""P201: remote_es_list searches each profile keyword with the site's own search (/api/jobs?q=<keyword>).
Fake site, no network."""
from datetime import date

import pytest
import requests

from conftest import with_settings
from discovery import base
from discovery.sources.passive import remote_es_list


class _Response:
    status_code = 200

    def __init__(self, data):
        self._data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self._data


class _Page:
    """A job page."""
    status_code = 200
    headers = {"Content-Type": "text/html; charset=utf-8"}

    def __init__(self, text):
        self.text = text
        self.content = text.encode("utf-8")

    def raise_for_status(self):
        pass


def _page(job_ids, has_more):
    cards = "".join(f'<article class="job-row" data-href="/job-{i}"><h3>Job {i}</h3></article>' for i in job_ids)
    return _Response({"html": cards, "hasMore": has_more})


# Each keyword: 2 pages, then hasMore false. Job 99 is found by both keywords. No title holds a keyword.
SITE = {
    ("administrativa", 1): _page([11, 99], True), ("administrativa", 2): _page([12], False),
    ("recursos humanos", 1): _page([21, 99], True), ("recursos humanos", 2): _page([22], False),
}


def test_remote_es_list_searches_each_profile_keyword(monkeypatch, tmp_path):
    searches = []

    def fake_get(url, params=None, **kwargs):
        assert url == remote_es_list._API_URL
        key = (params["q"], params["page"])
        searches.append(key)
        return SITE[key]

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(remote_es_list, "_spellings", lambda keyword: [keyword])   # spellings: the test below
    source = remote_es_list.RemoteEsListSource(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 5},
                                                              "waits": {"pause_between_requests_seconds": 0}}))
    records = source.fetch({"_name": "SG_test", "keywords": ["administrativa", "recursos humanos"]})

    assert searches == [("administrativa", 1), ("administrativa", 2), ("recursos humanos", 1), ("recursos humanos", 2)]
    assert sorted(r["external_id"] for r in records) == ["11", "12", "21", "22", "99"]


# P443: the site's search matches the exact capital letters. Job 99 is found by every spelling.
CASE_SITE = {
    ("project manager", 1): _page([31, 99], False), ("Project Manager", 1): _page([32, 99], False),
    ("SAFe", 1): _page([41], False), ("safe", 1): _page([42], False), ("Safe", 1): _page([43, 99], False),
}


def test_remote_es_list_also_searches_lower_case_and_capitalised(monkeypatch, tmp_path):
    searches = []

    def fake_get(url, params=None, **kwargs):
        key = (params["q"], params["page"])
        searches.append(key)
        return CASE_SITE[key]

    monkeypatch.setattr(requests, "get", fake_get)
    source = remote_es_list.RemoteEsListSource(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 5},
                                                              "waits": {"pause_between_requests_seconds": 0}}))
    records = source.fetch({"_name": "SG_test", "keywords": ["project manager", "SAFe"]})

    assert [q for q, _ in searches] == ["project manager", "Project Manager", "SAFe", "safe", "Safe"]
    assert sorted(r["external_id"] for r in records) == ["31", "32", "41", "42", "43", "99"]


def test_location_and_date_come_from_the_job_page(monkeypatch, tmp_path):
    """P434 (R9, §3): the list card names no place and says "1 month ago"; the job page's green chip
    ("Remote · United Kingdom") is the location and its JSON-LD datePosted the date. The shared keep filter
    drops the job for the UK only and keeps the one open worldwide, with the page's date."""
    def job_page(chip):
        return _Page('<html><script type="application/ld+json">{"@type": "JobPosting", "datePosted": "2026-09-06",'
                     ' "jobLocationType": "TELECOMMUTE", "description": "' + "An ad long enough to be read. " * 3 + '"}'
                     '</script><div class="chips"><span class="chip chip-green">' + chip + '</span></div>'
                     '<div class="chips"><span class="chip chip-green">Remote</span></div></html>')

    cards = "".join(f'<article class="job-row" data-href="/job-{i}"><h3>Product Manager</h3>'
                    f'<span class="chip chip-green">Remote</span><span class="posted">1 month ago</span></article>'
                    for i in (1, 2))
    pages = {"https://remote.es/job-1": job_page("Remote · United Kingdom"),
             "https://remote.es/job-2": job_page("Remote · Worldwide")}

    def fake_get(url, params=None, **kwargs):
        return _Response({"html": cards, "hasMore": False}) if url == remote_es_list._API_URL else pages[url]

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(remote_es_list, "_spellings", lambda keyword: [keyword])
    jobs = _source(tmp_path).run({"_name": "SG_test", "keywords": ["product"], "locations": ["Barcelona, Spain", "Remote"],
                                  "languages": ["en"]})

    assert [(job["url"], job["location"], job["date_posted"]) for job in jobs] == [
        ("https://remote.es/job-2", "Worldwide", "2026-09-06")]
    assert jobs[0]["raw_data"]["detail"] == {"place": "Worldwide"}


def test_the_salary_comes_from_the_job_page_else_the_card(monkeypatch, tmp_path):
    """P444 (R13): the card's span.salary is the pay converted to euros; the job page's JSON-LD baseSalary is the
    employer's own. The page's pay is saved, the card's when the page has none: a yearly pay in the salary fields,
    any other period as a tag. The card's pay stays in raw_data, the page's in raw_data["detail"]."""
    def job_page(salary):
        base = f', "baseSalary": {salary}' if salary else ""
        return _Page('<html><script type="application/ld+json">{"@type": "JobPosting", "datePosted": "2026-09-06",'
                     ' "description": "' + "An ad long enough to be read. " * 3 + '"' + base + '}</script>'
                     '<span class="chip chip-green">Remote · Worldwide</span></html>')

    def card(i, minimum=None, maximum=None, period=None):
        pay = (f'<span class="salary" data-currency="EUR" data-max="{maximum}" data-min="{minimum}" '
               f'data-period="{period}" data-period-label="/ {period}" data-salary="">{minimum} € / {period}</span>'
               if minimum else "")
        return (f'<article class="job-row" data-href="/job-{i}"><h3>Product Manager</h3>'
                f'<span class="chip chip-green">Remote</span>{pay}<span class="posted">1 month ago</span></article>')

    hourly = '{"@type": "MonetaryAmount", "currency": "GBP", "value": {"minValue": 14, "maxValue": 14, "unitText": "HOUR"}}'
    yearly = '{"currency": "GBP", "value": {"minValue": 35714, "maxValue": 35714, "unitText": "YEAR"}}'
    cards = card(1, 17, 17, "hour") + card(2, 42157, 42157, "year") + card(3, 78593, 91325, "year") + card(4)
    pages = {"https://remote.es/job-1": job_page(hourly), "https://remote.es/job-2": job_page(yearly),
             "https://remote.es/job-3": job_page(None), "https://remote.es/job-4": job_page(None)}

    def fake_get(url, params=None, **kwargs):
        return _Response({"html": cards, "hasMore": False}) if url == remote_es_list._API_URL else pages[url]

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(remote_es_list, "_spellings", lambda keyword: [keyword])
    jobs = _source(tmp_path).run({"_name": "SG_test", "keywords": ["product"], "locations": ["Barcelona, Spain", "Remote"],
                                  "languages": ["en"]})

    assert [(job["external_id"], job["salary_min"], job["salary_max"], job["salary_currency"], job["tags"])
            for job in sorted(jobs, key=lambda job: job["external_id"])] == [
        ("1", None, None, None, ["GBP 14 per hour"]),
        ("2", 35714, 35714, "GBP", []),
        ("3", 78593, 91325, "EUR", []),
        ("4", None, None, None, []),
    ]
    first = next(job for job in jobs if job["external_id"] == "1")
    assert first["raw_data"]["salary"] == {"min": 17, "max": 17, "currency": "EUR", "unit": "hour"}
    assert first["raw_data"]["detail"] == {"place": "Worldwide",
                                           "salary": {"min": 14, "max": 14, "currency": "GBP", "unit": "HOUR"}}


class _Answer:
    """A list page answer with an error status, or a body that is not JSON."""

    def __init__(self, status_code, data=None):
        self.status_code = status_code
        self._data = data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} Error")

    def json(self):
        if self._data is None:
            raise ValueError("Expecting value: line 1 column 1 (char 0)")
        return self._data


def _source(tmp_path, sources=None):
    """The source, its last complete run on 1 September 2026: the job pages' 2026-09-06 is not older than asked."""
    source = remote_es_list.RemoteEsListSource(with_settings({
        "cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 5, "stop_search_after_seconds": 300},
        "waits": {"pause_between_requests_seconds": 0}, **({"sources": sources} if sources else {})}))
    source.since_date = date(2026, 9, 1)
    return source


def test_a_failed_search_is_reported_and_not_cached(monkeypatch, tmp_path, capsys):
    """P203 (R10): a 403 on page 2, a timeout, an answer that is not JSON and a 500 each stop their search only:
    printed and listed as not fetched, the jobs of the pages read kept, the next search run, nothing cached."""
    answers = {("a", 1): _page([1], True), ("a", 2): _Answer(403), ("c", 1): _Answer(200),
               ("d", 1): _Answer(500), ("e", 1): _page([5], False)}

    def fake_get(url, params=None, **kwargs):
        if params["q"] == "b":
            raise requests.exceptions.Timeout("read timed out")
        return answers[(params["q"], params["page"])]

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(remote_es_list, "_spellings", lambda keyword: [keyword])
    source = _source(tmp_path)
    records = source.fetch({"_name": "SG_test", "keywords": ["a", "b", "c", "d", "e"]})

    assert sorted(r["external_id"] for r in records) == ["1", "5"]
    assert [s["search"] for s in source.searches_not_fetched] == ["'a'", "'b'", "'c'", "'d'"]
    assert not list(tmp_path.glob("remote_es_list*.json"))
    out = capsys.readouterr().out
    assert "search 'a' failed, error: 403 Error" in out and "search 'b' failed, error: read timed out" in out
    assert "search 'c' failed, error: Expecting value" in out and "search 'd' failed, error: 500 Error" in out


def test_a_search_over_its_time_limit_is_stopped_and_the_next_one_runs(monkeypatch, tmp_path, capsys):
    """P415 (R12): a search still being read after limits.stop_search_after_seconds stops at its next page,
    is printed and listed as not fetched, its jobs dropped; the next search runs."""
    from discovery import base
    now = [1000.0]
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])
    answers = {("slow", 1): _page([1], True), ("b", 1): _page([2], False)}

    def fake_get(url, params=None, **kwargs):
        now[0] += 400 if params["q"] == "slow" else 1
        return answers[(params["q"], params["page"])]

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(remote_es_list, "_spellings", lambda keyword: [keyword])
    source = _source(tmp_path)
    records = source.fetch({"_name": "SG_test", "keywords": ["slow", "b"]})

    assert [r["external_id"] for r in records] == ["2"]
    assert [s["search"] for s in source.searches_not_fetched] == ["'slow'"]
    assert "search 'slow' stopped after 300s" in capsys.readouterr().out


def test_the_list_and_job_pages_are_spaced_as_the_wait_list_says(monkeypatch, tmp_path):
    """P204 (R11): the list pages, then each job page, on the same host: each request waits the source's
    wait_seconds, counted from the end of the previous request."""
    from discovery import base
    now = [1000.0]
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(base.time, "sleep", lambda seconds: now.__setitem__(0, now[0] + seconds))
    asked = []
    job_page = _Page('<html><script type="application/ld+json">{"@type": "JobPosting", "datePosted": "2026-09-06",'
                     ' "description": "' + "An ad long enough to be read. " * 3 + '"}</script>'
                     '<span class="chip chip-green">Remote · Worldwide</span></html>')

    def fake_get(url, params=None, **kwargs):
        asked.append(now[0])
        if url != remote_es_list._API_URL:
            return job_page
        return _page([1], True) if params["page"] == 1 else _page([2], False)

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(remote_es_list, "_spellings", lambda keyword: [keyword])
    monkeypatch.setattr(remote_es_list.RemoteEsListSource, "_matches_profile", lambda self, job, profile: True)
    source = _source(tmp_path, {"remote_es_list": {"wait_seconds": 3}})
    source.run({"_name": "SG_test", "keywords": ["a"], "languages": ["en"], "locations": ["Remote"]})

    assert asked == [1000, 1003, 1006, 1009]


def test_a_job_whose_page_names_a_town_in_another_country_is_dropped(monkeypatch, tmp_path):
    """S41 (§3): the job page's chip "Remote · London" says applicants must live there: dropped for a profile in
    Barcelona; "Remote · Madrid" is in Spain: kept."""
    def job_page(chip):
        return _Page('<html><script type="application/ld+json">{"@type": "JobPosting", "datePosted": "2026-09-06",'
                     ' "description": "' + "An ad long enough to be read. " * 3 + '"}</script>'
                     '<span class="chip chip-green">' + chip + '</span></html>')

    cards = "".join(f'<article class="job-row" data-href="/job-{i}"><h3>Product Manager</h3>'
                    f'<span class="chip chip-green">Remote</span></article>' for i in (1, 2))
    pages = {"https://remote.es/job-1": job_page("Remote · London"), "https://remote.es/job-2": job_page("Remote · Madrid")}

    def fake_get(url, params=None, **kwargs):
        return _Response({"html": cards, "hasMore": False}) if url == remote_es_list._API_URL else pages[url]

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(remote_es_list, "_spellings", lambda keyword: [keyword])
    jobs = _source(tmp_path).run({"_name": "SG_test", "keywords": ["product"], "locations": ["Barcelona, Spain", "Remote"],
                                  "languages": ["en"]})

    assert [(job["url"], job["location"]) for job in jobs] == [("https://remote.es/job-2", "Madrid")]


def _dated_page(cards, has_more):
    """A list page of (job id, card date) cards."""
    html = "".join(f'<article class="job-row" data-href="/job-{i}"><h3>Job {i}</h3><span class="posted">{when}</span>'
                   f'</article>' for i, when in cards)
    return _Response({"html": html, "hasMore": has_more})


def test_a_search_still_going_at_the_page_limit_is_reported(monkeypatch, tmp_path, capsys):
    """P202 (R5): the site still says it has more at limits.max_pages_per_source: each search stops there, the run
    is told once ("page limit reached") and the fetch is not complete."""
    asked = []

    def fake_get(url, params=None, **kwargs):
        asked.append((params["q"], params["page"]))
        return _page([ord(params["q"]) * 10 + params["page"]], True)

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(remote_es_list, "_spellings", lambda keyword: [keyword])
    source = remote_es_list.RemoteEsListSource(with_settings({
        "cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 2}, "waits": {"pause_between_requests_seconds": 0}}))
    source.fetch({"_name": "SG_test", "keywords": ["a", "b"]})

    assert asked == [("a", 1), ("a", 2), ("b", 1), ("b", 2)]
    assert source.page_limit_reached
    assert capsys.readouterr().out.count("stopped at the page limit") == 1
    assert not source.fetch_completed


def test_reading_stops_on_an_empty_page(monkeypatch, tmp_path, capsys):
    """P202 (R5): a page with no job ends the search, even when the site says it has more; no page limit reached,
    the fetch is complete."""
    asked = []
    site = {1: _page([1, 2], True), 2: _page([], True), 3: _page([3], False)}

    def fake_get(url, params=None, **kwargs):
        asked.append(params["page"])
        return site[params["page"]]

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(remote_es_list, "_spellings", lambda keyword: [keyword])
    source = _source(tmp_path)
    records = source.fetch({"_name": "SG_test", "keywords": ["a"]})

    assert asked == [1, 2]
    assert [r["external_id"] for r in records] == ["1", "2"]
    assert not source.page_limit_reached and "page limit" not in capsys.readouterr().out
    assert source.fetch_completed


def test_paging_stops_at_the_first_card_older_than_the_last_run(monkeypatch, tmp_path, capsys):
    """P303 (R7): a search lists its jobs newest first; it stops at the first card older than the last complete
    run (that day included), without the older cards; an undated card does not stop it. The run prints the date
    asked for, and the fetch is complete."""
    from datetime import timedelta
    asked = []
    site = {1: _dated_page([(1, "2 days ago"), (2, ""), (3, "1 week ago")], True),
            2: _dated_page([(4, "10 days ago"), (5, "11 days ago"), (6, "1 month ago")], True),
            3: _dated_page([(7, "1 month ago")], False)}

    def fake_get(url, params=None, **kwargs):
        asked.append(params["page"])
        return site[params["page"]]

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(remote_es_list, "_spellings", lambda keyword: [keyword])
    source = _source(tmp_path)
    source.since_date = date.today() - timedelta(days=10)
    records = source.fetch({"_name": "SG_test", "keywords": ["a"]})

    assert asked == [1, 2]
    assert [r["external_id"] for r in records] == ["1", "2", "3", "4"]
    assert f"jobs from {source.since_date.isoformat()} (last complete run)" in capsys.readouterr().out
    assert source.fetch_completed


def test_the_saved_text_is_the_jobs_own_ad_only(monkeypatch, tmp_path):
    """P530: the job's own ad sits in its page's .job-body panel; a "Similar jobs" list of other companies'
    listings follows it on the same page (outside that panel). The saved text is the job's own ad only,
    never another job's title or pay."""
    job_page = _Page(
        '<html><script type="application/ld+json">{"@type": "JobPosting", "datePosted": "2026-09-06"}</script>'
        '<span class="chip chip-green">Remote · Worldwide</span>'
        '<main><div class="panel job-body"><section><h2>About the role</h2>'
        + "An ad long enough to be read. " * 3 +
        '</section></div>'
        '<aside><div class="similar">Similar jobs'
        '<div>Twilio</div><div>Digital Sales Representative</div><div>17 € / hour</div></div></aside>'
        '</main></html>')
    cards = ('<article class="job-row" data-href="/job-1"><h3>Product Manager</h3>'
             '<span class="chip chip-green">Remote</span></article>')

    def fake_get(url, params=None, **kwargs):
        return _Response({"html": cards, "hasMore": False}) if url == remote_es_list._API_URL else job_page

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(remote_es_list, "_spellings", lambda keyword: [keyword])
    jobs = _source(tmp_path).run({"_name": "SG_test", "keywords": ["product"], "locations": ["Remote"],
                                  "languages": ["en"]})

    assert "An ad long enough to be read." in jobs[0]["description"]
    assert "Twilio" not in jobs[0]["description"]
    assert "Similar jobs" not in jobs[0]["description"]


def test_the_card_date_comes_from_the_shared_relative_date(monkeypatch, tmp_path):
    """P205: a job page with no date: date_posted is dates.relative_date of the card's "x ago", not the plugin's
    own copy."""
    seen = []
    monkeypatch.setattr(remote_es_list, "relative_date", lambda text: seen.append(text) or "2026-09-23")
    monkeypatch.setattr(remote_es_list.RemoteEsListSource, "_fetch_description", lambda self, url, selector=None: None)
    job = _source(tmp_path).normalize({"external_id": "1", "title": "Job", "url": "https://remote.es/job-1",
                                       "date_text": "1 month ago"})

    assert seen == ["1 month ago"]
    assert job["date_posted"] == "2026-09-23"
    assert not hasattr(remote_es_list, "_parse_relative_date")


@pytest.mark.parametrize("answer, kind, kept", [
    ({"html": '<article class="job-row" data-href="/job-1"><h3>Job 1</h3></article>', "hasMore": False, "total": 1},
     None, ["1"]),
    ({"html": "", "page": 1, "hasMore": False, "total": 0}, base.EMPTY_DATA_LIST, []),
    ({"message": "Server Error"}, base.NO_JOB_LIST, None),
    ({"html": "<div>Maintenance</div>", "hasMore": False, "total": 0}, base.NO_JOB_LIST, None),
])
def test_an_answer_with_no_job_says_which_kind_it_was(answer, kind, kept, monkeypatch, tmp_path, capsys):
    """P594 (R10, S54): the site answers a search with JSON {html, page, hasMore, total} (checked live: no match
    is html "" and total 0, with no "no results" text and no check page). A first page with no job card is named:
    an empty html an empty data list, the search read; no html, or html with no job list, a page with no job
    list, the search not fetched; a page with jobs is named nothing."""
    monkeypatch.setattr(requests, "get", lambda url, params=None, **kwargs: _Response(answer))
    monkeypatch.setattr(remote_es_list, "_spellings", lambda keyword: [keyword])
    source = _source(tmp_path)
    records = source.fetch({"_name": "SG_test", "keywords": ["a"]})

    assert [r["external_id"] for r in records] == (kept or [])
    assert [s["search"] for s in source.searches_not_fetched] == ([] if kept is not None else ["'a'"])
    assert source.empty_answers == ([{"search": "'a'", "kind": kind}] if kind else [])
    assert ("'a': no job" in capsys.readouterr().out) is bool(kind)


def test_a_job_its_job_page_dates_before_the_date_asked_is_dropped(monkeypatch, tmp_path):
    """S57 (R7): the card's "4 months ago" is within the date asked; the job page's datePosted, the job's date, is
    before it: the job is dropped as older than the date asked, the one its page dates after it kept. The same
    from the cache."""
    from datetime import timedelta
    since = date.today() - timedelta(days=150)

    def job_page(posted):
        return _Page('<html><script type="application/ld+json">{"@type": "JobPosting", "datePosted": "'
                     + posted.isoformat() + '", "description": "' + "An ad long enough to be read. " * 3 + '"}'
                     '</script><span class="chip chip-green">Remote · Worldwide</span></html>')

    pages = {"https://remote.es/job-1": job_page(since - timedelta(days=10)),
             "https://remote.es/job-2": job_page(since + timedelta(days=5))}

    def fake_get(url, params=None, **kwargs):
        return _dated_page([(1, "4 months ago"), (2, "4 months ago")], False) if url == remote_es_list._API_URL \
            else pages[url]

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(remote_es_list, "_spellings", lambda keyword: [keyword])
    profile = {"_name": "SG_test", "keywords": ["a"], "locations": ["Barcelona, Spain", "Remote"], "languages": ["en"]}
    for _ in ("fetched", "cached"):
        source = _source(tmp_path)
        source.since_date = since
        jobs = source.run(profile)

        assert [(job["url"], job["date_posted"]) for job in jobs] == [
            ("https://remote.es/job-2", (since + timedelta(days=5)).isoformat())]
        assert source.dropped == {base.OLDER_THAN_ASKED: 1}
