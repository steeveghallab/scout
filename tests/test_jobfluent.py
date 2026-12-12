from datetime import date, timedelta
from pathlib import Path

import pytest
import requests

from conftest import with_settings
import discovery.base as base
import discovery.sources.passive.jobfluent as jf
from discovery.dates import relative_date
from discovery.sources.passive.jobfluent import JobfluentSource

KW = ["Product Owner"]
# The lists the fake site has; any other place shows the Barcelona list, as Jobfluent does.
SITE_LISTS = {"/jobs-barcelona": "Barcelona", "/jobs-madrid": "Madrid", "/jobs-remote": "Remote"}
SG = {"keywords": KW, "locations": ["Barcelona, Spain", "Remote"], "nearby_km": 30}
# Spain only; its list cards show a date for jobs up to 14 days old (config/sources.yaml).
FACTS = {"jobfluent": {"countries": {"value": ["ES"]}, "dated_cards_days": {"value": 14}}}


class Resp:
    def __init__(self, text):
        self.status_code, self.text = 200, text

    def raise_for_status(self):
        pass


def site(monkeypatch):
    """Fake Jobfluent: two jobs on page 1 of each list, page 2 empty. Returns the requested paths."""
    calls = []

    def fake_get(url, params=None, headers=None, timeout=None):
        path = url.split("jobfluent.com")[-1]
        calls.append(path)
        place = SITE_LISTS.get(path, "Barcelona")
        cards = "" if params["page"] > 1 else "".join(
            f'<div><h3 class="offer-title"><a href="/jobs/{place.lower()}-{n}">Job {n} at Co</a></h3></div>'
            for n in (1, 2))
        return Resp(f"<h1>Startup jobs in {place}</h1>{cards}")

    monkeypatch.setattr(requests, "get", fake_get)
    return calls


def make(tmp_path):
    return JobfluentSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                                          "sources": FACTS}))


def lists(calls):
    return list(dict.fromkeys(calls))


def ids(records):
    return {r["external_id"] for r in records}


def test_reads_each_profile_city_and_the_remote_list(tmp_path, monkeypatch):
    calls = site(monkeypatch)
    recs = make(tmp_path).fetch({"keywords": KW, "locations": ["Barcelona, Spain", "Remote"]})
    assert lists(calls) == ["/jobs-barcelona", "/jobs-remote"]
    assert ids(recs) == {"barcelona-1", "barcelona-2", "remote-1", "remote-2"}


def test_the_remote_list_is_read_only_when_the_profile_has_remote(tmp_path, monkeypatch):
    calls = site(monkeypatch)
    make(tmp_path).fetch({"keywords": KW, "locations": ["Madrid, Spain"]})
    assert lists(calls) == ["/jobs-madrid"]


def test_a_place_the_site_does_not_have_is_skipped_and_said(tmp_path, monkeypatch, capsys):
    site(monkeypatch)
    recs = make(tmp_path).fetch({"keywords": KW, "locations": ["Lyon, France", "Remote"]})
    assert ids(recs) == {"remote-1", "remote-2"}
    assert "Lyon" in capsys.readouterr().out


def test_a_spanish_city_with_no_list_is_listed_as_not_fetched(tmp_path, monkeypatch, capsys):
    site(monkeypatch)
    src = make(tmp_path)
    recs = src.fetch({"keywords": KW, "locations": ["Sevilla, Spain", "Madrid, Spain"]})
    assert ids(recs) == {"madrid-1", "madrid-2"}
    assert [(s["search"], s["reason"]) for s in src.searches_not_fetched] == [
        ("the Sevilla list", "no Jobfluent list")]
    assert not src.fetch_completed
    assert "Sevilla" in capsys.readouterr().out


def test_a_missing_countries_stops_the_run_with_its_name(tmp_path, monkeypatch):
    site(monkeypatch)
    src = JobfluentSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                                         "sources": {"jobfluent": {"dated_cards_days": {"value": 14}}}}))
    with pytest.raises(KeyError, match="countries"):
        src.fetch(SG)


def test_no_place_is_written_in_the_code():
    assert "jobs-barcelona" not in Path(jf.__file__).read_text(encoding="utf-8")


def test_a_job_in_both_lists_names_both(tmp_path, monkeypatch):
    calls = site(monkeypatch)
    real_get = requests.get

    def get(url, params=None, **kw):   # the Remote list also shows barcelona-1 ("Barcelona or Remote")
        resp = real_get(url, params=params, **kw)
        if url.endswith("/jobs-remote") and params["page"] == 1:
            resp.text += '<div><h3 class="offer-title"><a href="/jobs/barcelona-1">Job 1 at Co</a></h3></div>'
        return resp

    monkeypatch.setattr(requests, "get", get)
    recs = make(tmp_path).fetch({"keywords": KW, "locations": ["Barcelona, Spain", "Remote"]})
    assert [r["lists"] for r in recs if r["external_id"] == "barcelona-1"] == [["Barcelona", "Remote"]]


def labelled(tmp_path, monkeypatch, slug, in_lists):
    src = make(tmp_path)
    monkeypatch.setattr(src, "_fetch_description", lambda url: None)
    job = src.normalize({"external_id": slug, "title": "Product Owner UX", "url": "https://www.jobfluent.com/jobs/" + slug,
                         "lists": in_lists})
    return job["remote"], job["location"]


def test_a_job_of_the_remote_list_is_remote_in_its_own_city(tmp_path, monkeypatch):
    assert labelled(tmp_path, monkeypatch, "product-owner-ux-madrid-2694a2", ["Remote"]) == (True, "Madrid")


def test_a_job_in_a_city_list_and_the_remote_list_is_remote(tmp_path, monkeypatch):
    assert labelled(tmp_path, monkeypatch, "sr-engineer-barcelona-1a2b3c", ["Barcelona", "Remote"]) == (True, "Barcelona")


def test_a_job_only_in_a_city_list_is_on_site_there(tmp_path, monkeypatch):
    assert labelled(tmp_path, monkeypatch, "kotlin-developer-barcelona-1faa19", ["Barcelona"]) == (False, "Barcelona")


def paid(tmp_path, monkeypatch, pay):
    """The saved job of a card showing `pay` (None: a card with no pay)."""
    salary = f'<span class="salary"><span class="text-dark">\n      {pay}\n    </span></span>' if pay else ""
    card, = jf._parse_page(f'<div><h3 class="offer-title"><a href="/jobs/backend-engineer-barcelona-f82f8b">'
                           f'Backend Engineer at Co</a></h3>{salary}</div>')
    src = make(tmp_path)
    monkeypatch.setattr(src, "_fetch_description", lambda url: None)
    return src.normalize({**card, "lists": ["Barcelona"]})


def test_the_salary_is_read_by_the_shared_reader(tmp_path, monkeypatch):
    job = paid(tmp_path, monkeypatch, "47.000 € - 55.000 €")
    assert (job["salary_min"], job["salary_max"], job["salary_currency"]) == (47000, 55000, "EUR")
    job = paid(tmp_path, monkeypatch, "60.000 €")   # one amount: both ends, as on every site
    assert (job["salary_min"], job["salary_max"], job["salary_currency"]) == (60000, 60000, "EUR")
    job = paid(tmp_path, monkeypatch, None)
    assert (job["salary_min"], job["salary_max"], job["salary_currency"]) == (None, None, None)


def test_the_cards_pay_text_is_kept_in_the_raw_data(tmp_path, monkeypatch):
    assert paid(tmp_path, monkeypatch, "47.000 € - 55.000 €")["raw_data"]["salary_text"] == "47.000 € - 55.000 €"


class Page(Resp):
    headers = {"Content-Type": "text/html; charset=utf-8"}


def job_page(city, remote, ad):
    """A Jobfluent job page: its city, "or Remote" when its Workplace is Remote (microdata TELECOMMUTE), its ad."""
    workplace = '<span itemprop="additionalProperty"><meta itemprop="value" content="TELECOMMUTE"></span>' if remote else ""
    return Page(f'<h1><span itemprop="title">Product Owner</span> in <span itemprop="jobLocation">'
                f'<span itemprop="address"><span itemprop="addressLocality">{city}</span>'
                f'<meta itemprop="addressCountry" content="ES"></span>{workplace}</span>{" or Remote" if remote else ""}'
                f'</h1><div class="description">{ad}</div>')


def test_the_job_page_and_the_ads_words_decide_the_work_mode(tmp_path, monkeypatch):
    """P118 (R9): the job page's Workplace is the site's remote flag and the ad's words win over it, whatever
    list the job was found in; a hybrid job far from the profile's cities is dropped."""
    jobs = {  # link: (lists the job was found in, its page)
        "remote-madrid-aaaaaa": (["Remote"], job_page("Madrid", True, "Work from anywhere in Spain.")),
        "hybrid-madrid-bbbbbb": (["Remote"], job_page("Madrid", True, "Hybrid model: 2 days a week in our office.")),
        "hybrid-barcelona-cccccc": (["Barcelona"], job_page("Barcelona", False, "Hybrid work: 3 days per week at our office.")),
        "remote-barcelona-dddddd": (["Barcelona"], job_page("Barcelona", True, "Join our product team.")),
    }
    monkeypatch.setattr(requests, "get", lambda url, **kw: jobs[url.rsplit("/", 1)[-1]][1])
    src = make(tmp_path)
    seen = {}
    for slug, (in_lists, _) in jobs.items():
        raw = {"external_id": slug, "title": "Product Owner", "url": "https://www.jobfluent.com/jobs/" + slug,
               "lists": in_lists}
        job = src.normalize(raw)
        seen[slug] = (job["remote"], job["location"], job["tags"], src._prepare(raw, {**SG, "languages": ["en"]}) is not None)
    assert seen == {
        "remote-madrid-aaaaaa": (True, "Madrid", [], True),
        "hybrid-madrid-bbbbbb": (False, "Madrid (hybrid)", ["hybrid"], False),
        "hybrid-barcelona-cccccc": (False, "Barcelona (hybrid)", ["hybrid"], True),
        "remote-barcelona-dddddd": (True, "Barcelona", [], True),
    }


def test_the_city_is_asked_for_without_its_country(tmp_path, monkeypatch):
    calls = site(monkeypatch)
    recs = make(tmp_path).fetch({"keywords": KW, "locations": ["Madrid, Spain", "Remote"]})
    assert lists(calls) == ["/jobs-madrid", "/jobs-remote"]
    assert {r["external_id"] for r in recs if r["lists"] == ["Madrid"]} == {"madrid-1", "madrid-2"}


def dated(tmp_path, monkeypatch, page_date=None, saved_date=None):
    """date_posted of a job whose card says "added 8 days ago"."""
    src = make(tmp_path)
    url = "https://www.jobfluent.com/jobs/kotlin-developer-barcelona-1faa19"
    monkeypatch.setattr(src, "_fetch_description", lambda u: src._detail_dates.update({u: page_date} if page_date else {}))
    monkeypatch.setattr(src, "_known_job", lambda u: {"date_posted": saved_date})
    job = src.normalize({"external_id": "kotlin-developer-barcelona-1faa19", "title": "Kotlin Developer", "url": url,
                         "lists": ["Barcelona"], "date_raw": "added 8 days ago"})
    return job["date_posted"]


def test_the_date_is_the_job_pages_not_the_cards_count(tmp_path, monkeypatch):
    assert dated(tmp_path, monkeypatch, page_date="2026-10-09") == "2026-10-09"


def test_a_saved_date_is_kept_when_the_page_is_not_loaded(tmp_path, monkeypatch):
    assert dated(tmp_path, monkeypatch, saved_date="2026-10-09") == "2026-10-09"


def test_the_cards_count_is_the_date_when_there_is_no_other(tmp_path, monkeypatch):
    assert dated(tmp_path, monkeypatch) == relative_date("added 8 days ago")


def dated_site(monkeypatch, ages_per_page):
    """Fake Jobfluent with a Barcelona list of pages of cards "added N days ago" (None: a card without a date),
    newest first. Returns the requested pages."""
    pages = []

    def fake_get(url, params=None, headers=None, timeout=None):
        n = params["page"]
        pages.append(n)
        ages = ages_per_page[n - 1] if n <= len(ages_per_page) else []
        cards = "".join(
            f'<div><h3 class="offer-title"><a href="/jobs/job-{n}-{i}-barcelona">Job at Co</a></h3>'
            + (f'<span class="published-date">added {age} days ago</span>' if age is not None else "") + "</div>"
            for i, age in enumerate(ages))
        return Resp(f"<h1>Startup jobs in Barcelona</h1>{cards}")

    monkeypatch.setattr(requests, "get", fake_get)
    return pages


def fetch_since(tmp_path, since):
    src = make(tmp_path)
    src.since_date = since
    return src, src.fetch({"keywords": KW, "locations": ["Barcelona, Spain"]})


def test_paging_stops_at_the_first_job_older_than_the_last_run(tmp_path, monkeypatch):
    # the card count is one day later than the real date: "added 9 days ago" is a job of 10 days ago or more
    pages = dated_site(monkeypatch, [[1, 3], [5, 9, 6], [20, 25]])
    src, recs = fetch_since(tmp_path, date.today() - timedelta(days=7))
    assert pages == [1, 2]
    assert ids(recs) == {"job-1-0-barcelona", "job-1-1-barcelona", "job-2-0-barcelona"}
    assert src.fetch_completed


def test_an_undated_card_after_a_dated_one_stops_the_paging(tmp_path, monkeypatch):
    # cards are dated up to 14 days back, the last run is 7 days back: an undated card is older than it
    pages = dated_site(monkeypatch, [[1, None], [None, 30]])
    _, recs = fetch_since(tmp_path, date.today() - timedelta(days=7))
    assert pages == [1]
    assert len(recs) == 1


def test_an_undated_card_does_not_stop_the_paging_past_the_dated_days(tmp_path, monkeypatch):
    # the last run is 20 days back: an undated card (over 14 days) can be newer than it
    pages = dated_site(monkeypatch, [[1, None], [None, 30]])
    _, recs = fetch_since(tmp_path, date.today() - timedelta(days=20))
    assert pages == [1, 2]
    assert len(recs) == 3


def test_a_list_with_no_dated_card_is_read_to_the_end(tmp_path, monkeypatch):
    pages = dated_site(monkeypatch, [[None, None], [None]])
    _, recs = fetch_since(tmp_path, date.today() - timedelta(days=7))
    assert pages == [1, 2, 3]
    assert len(recs) == 3


def test_the_first_run_goes_thirty_days_back(tmp_path, monkeypatch, capsys):
    pages = dated_site(monkeypatch, [[2, 29], [31, 40], [50]])
    src, recs = fetch_since(tmp_path, None)
    assert pages == [1, 2]
    assert len(recs) == 2
    assert f"first run: {src.first_run_days} days back" in capsys.readouterr().out


def test_the_fetch_is_not_complete_when_the_page_limit_is_reached(tmp_path, monkeypatch):
    pages = dated_site(monkeypatch, [[1], [2], [3], [4]])
    src = JobfluentSource(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 2},
                                         "waits": {"pause_between_requests_seconds": 0}, "sources": FACTS}))
    src.since_date = date.today() - timedelta(days=7)
    src.fetch({"keywords": KW, "locations": ["Barcelona, Spain"]})
    assert pages == [1, 2] and src.page_limit_reached and not src.fetch_completed


def test_a_failed_list_is_printed_listed_and_not_cached(tmp_path, monkeypatch, capsys):
    calls = site(monkeypatch)
    fake_get = requests.get

    def get(url, params=None, **kw):   # the Barcelona list answers 429 on its page 2
        if url.endswith("/jobs-barcelona") and params["page"] == 2:
            raise requests.HTTPError("429 Client Error: Too Many Requests")
        return fake_get(url, params=params, **kw)

    monkeypatch.setattr(requests, "get", get)
    src = make(tmp_path)
    recs = src.fetch({"keywords": KW, "locations": ["Barcelona, Spain", "Remote"]})
    assert ids(recs) == {"barcelona-1", "barcelona-2", "remote-1", "remote-2"}   # its page 1 is kept
    assert [s["search"] for s in src.searches_not_fetched] == ["'Product Owner' in the Barcelona list"]
    assert "429" in src.searches_not_fetched[0]["reason"]
    assert "'Product Owner' in the Barcelona list" in capsys.readouterr().out
    assert not list(tmp_path.glob("jobfluent*.json"))


def test_a_job_of_a_failed_lists_pages_read_names_every_list_it_is_in(tmp_path, monkeypatch):
    site(monkeypatch)
    fake_get = requests.get

    def get(url, params=None, **kw):   # Barcelona fails on page 2; the Remote list also shows barcelona-1
        if url.endswith("/jobs-barcelona") and params["page"] == 2:
            raise requests.HTTPError("429")
        resp = fake_get(url, params=params, **kw)
        if url.endswith("/jobs-remote") and params["page"] == 1:
            resp.text += '<div><h3 class="offer-title"><a href="/jobs/barcelona-1">Job 1 at Co</a></h3></div>'
        return resp

    monkeypatch.setattr(requests, "get", get)
    recs = make(tmp_path).fetch({"keywords": KW, "locations": ["Barcelona, Spain", "Remote"]})
    assert [r["lists"] for r in recs if r["external_id"] == "barcelona-1"] == [["Barcelona", "Remote"]]


def test_a_list_over_its_time_limit_is_stopped_and_the_next_one_runs(tmp_path, monkeypatch, capsys):
    """Each place's list is one search under limits.stop_search_after_seconds: a list still running after it
    stops at its next page, is printed and listed as not fetched, its jobs dropped; the next list runs."""
    now = [1000.0]
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])
    calls = site(monkeypatch)
    fake_get = requests.get

    def slow_get(url, params=None, headers=None, timeout=None):
        now[0] += 400 if url.endswith("/jobs-barcelona") else 1
        return fake_get(url, params=params, headers=headers, timeout=timeout)

    monkeypatch.setattr(requests, "get", slow_get)
    src = make(tmp_path)
    recs = src.fetch({"keywords": KW, "locations": ["Barcelona, Spain", "Madrid, Spain", "Remote"]})
    assert calls == ["/jobs-barcelona", "/jobs-madrid", "/jobs-madrid", "/jobs-remote", "/jobs-remote"]
    assert ids(recs) == {"madrid-1", "madrid-2", "remote-1", "remote-2"}
    assert src.searches_not_fetched[0]["search"] == "'Product Owner' in the Barcelona list"
    assert not src.fetch_completed
    assert "search 'Product Owner' in the Barcelona list stopped after 300s" in capsys.readouterr().out


def test_the_list_and_job_pages_are_spaced_as_the_wait_list_says(tmp_path, monkeypatch):
    """P120 (R11): the list pages, then each job page, on the same host: each request waits the source's
    wait_seconds."""
    now = [1000.0]
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(base.time, "sleep", lambda seconds: now.__setitem__(0, now[0] + seconds))
    asked = []

    def get(url, params=None, headers=None, timeout=None):
        asked.append(now[0])
        if "/jobs/" in url:
            return job_page("Barcelona", False, "Buscamos una persona para la oficina de Barcelona.")
        cards = "" if params["page"] > 1 else "".join(
            f'<div><h3 class="offer-title"><a href="/jobs/job-barcelona-00000{n}">Job {n} at Co</a></h3></div>'
            for n in (1, 2))
        return Resp(f"<h1>Startup jobs in Barcelona</h1>{cards}")

    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(JobfluentSource, "_matches_profile", lambda self, job, profile: True)
    src = JobfluentSource(with_settings({"cache_dir": str(tmp_path),
                                         "sources": {"jobfluent": {**FACTS["jobfluent"], "wait_seconds": 3}}}))
    src.run({"_name": "SG_test", "keywords": KW, "languages": ["es"], "locations": ["Barcelona, Spain"]})
    assert asked == [1000, 1003, 1006, 1009]


def keyword_site(monkeypatch, answers):
    """Fake Jobfluent's keyword search: `answers[(path, q)]` is page 1's cards (job links) or a whole page
    (str); page 2 is empty. Returns the (path, q, page) asked."""
    asked = []

    def fake_get(url, params=None, headers=None, timeout=None):
        path = url.split("jobfluent.com")[-1]
        asked.append((path, params.get("q"), params["page"]))
        answer = answers.get((path, params.get("q")), [])
        if isinstance(answer, str):
            return Resp(answer)
        place = SITE_LISTS.get(path, "Barcelona")
        cards = "" if params["page"] > 1 else "".join(   # the site's job link carries the search
            f'<div><h3 class="offer-title"><a href="/jobs/{slug}?q={params["q"]}&amp;result={n}">Job at Co</a></h3></div>'
            for n, slug in enumerate(answer))
        return Resp(f'<h1 class="pg-title">{params["q"]} jobs in {place}</h1>{cards}')

    monkeypatch.setattr(requests, "get", fake_get)
    return asked


def test_each_keyword_is_searched_in_each_list(tmp_path, monkeypatch):
    """P611 (R1): one search per keyword and list with the site's own keyword search (`q`); a job found by
    several keywords is kept once, its list named once; its link is saved without the search."""
    asked = keyword_site(monkeypatch, {
        ("/jobs-barcelona", "Product Ops"): ["ops-manager-barcelona-b8fde4", "jira-admin-barcelona-aaaaaa"],
        ("/jobs-barcelona", "Jira"): ["jira-admin-barcelona-aaaaaa"],
        ("/jobs-remote", "Product Ops"): ["ops-lead-madrid-cccccc"]})
    recs = make(tmp_path).fetch({"keywords": ["Product Ops", "Jira"], "locations": ["Barcelona, Spain", "Remote"]})
    assert [(path, q) for path, q, page in asked if page == 1] == [
        ("/jobs-barcelona", "Product Ops"), ("/jobs-barcelona", "Jira"),
        ("/jobs-remote", "Product Ops"), ("/jobs-remote", "Jira")]
    assert {r["external_id"]: r["lists"] for r in recs} == {
        "ops-manager-barcelona-b8fde4": ["Barcelona"], "jira-admin-barcelona-aaaaaa": ["Barcelona"],
        "ops-lead-madrid-cccccc": ["Remote"]}
    assert {r["url"] for r in recs} == {"https://www.jobfluent.com/jobs/" + r["external_id"] for r in recs}


def test_an_answer_with_no_job_says_which_kind_it_was(tmp_path, monkeypatch, capsys):
    """P576 (R10, S54): a search's first page with the site's own "no results" (its live text: "No zqxwvjkp
    jobs found in Barcelona", and no job card) is named so; a page with neither a job card nor that text is
    named a page with no job list and its search listed as not fetched; a search with jobs is named nothing.
    The site has no check page. An empty page past the last one is the list's end, named nothing."""
    no_results = ('<h1 class="pg-title"></h1><div class="col-md-6" id="results-number">\n'
                  '    No zqxwvjkp jobs found in Barcelona\n  </div><p>All results loaded</p>')
    asked = keyword_site(monkeypatch, {
        ("/jobs-barcelona", "zqxwvjkp"): no_results,
        ("/jobs-barcelona", "Jira"): "<html><body><p>We are improving Jobfluent</p></body></html>",
        ("/jobs-barcelona", "Product Ops"): ["ops-manager-barcelona-b8fde4"]})
    src = make(tmp_path)
    recs = src.fetch({"keywords": ["zqxwvjkp", "Jira", "Product Ops"], "locations": ["Barcelona, Spain"]})
    assert ids(recs) == {"ops-manager-barcelona-b8fde4"}
    assert src.empty_answers == [{"search": "'zqxwvjkp' in the Barcelona list", "kind": base.SITE_NO_RESULTS},
                                 {"search": "'Jira' in the Barcelona list", "kind": base.NO_JOB_LIST}]
    assert [(s["search"], s["reason"]) for s in src.searches_not_fetched] == [
        ("'Jira' in the Barcelona list", f"error: {base.NO_JOB_LIST}")]
    assert ("/jobs-barcelona", "zqxwvjkp", 2) not in asked
    out = capsys.readouterr().out
    assert "'zqxwvjkp' in the Barcelona list: no job, the site's own \"no results\"" in out


def test_a_place_with_no_list_and_no_result_is_skipped_not_named_no_results(tmp_path, monkeypatch, capsys):
    """P576: the site answers a search with no result in a place it has no list for with its Barcelona line
    (live: /jobs-sevilla?q=zqxwvjkp shows "No zqxwvjkp jobs found in Barcelona", no heading): the place is
    skipped as one with no list, not named the site's own "no results"."""
    keyword_site(monkeypatch, {("/jobs-sevilla", "zqxwvjkp"): '<div id="results-number">\n'
                                                              '    No zqxwvjkp jobs found in Barcelona\n  </div>'})
    src = make(tmp_path)
    src.fetch({"keywords": ["zqxwvjkp"], "locations": ["Sevilla, Spain"]})
    assert not src.empty_answers
    assert [(s["search"], s["reason"]) for s in src.searches_not_fetched] == [("the Sevilla list", "no Jobfluent list")]
