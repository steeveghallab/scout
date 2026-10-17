import json
import logging
from pathlib import Path

import pandas as pd

import jobspy

from conftest import with_settings
import discovery.sources.passive.linkedin as li
from discovery.sources.passive.linkedin import LinkedInSource

PROFILE = {"keywords": ["Product Ops", "Agile Coach"], "locations": ["Barcelona, Spain", "Remote"], "nearby_km": 30}
CITY_ONLY = {**PROFILE, "locations": ["Barcelona, Spain"]}


def make(tmp_path, search_pages=5, remote_search_pages=1):
    return LinkedInSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                                         "limits": {"max_pages_per_source": 20, "stop_search_after_seconds": 300},
                                         "linkedin": {"days_back": 1, "search_pages": search_pages,
                                                      "remote_search_pages": remote_search_pages}}))


def page(start, n=10):
    return pd.DataFrame([{"id": f"li-{i}", "job_url": f"https://www.linkedin.com/jobs/view/{i}", "title": f"Job {i}",
                          "company": "C", "location": "Barcelona, Catalonia, Spain"} for i in range(start, start + n)])


def fake_jobspy(monkeypatch, answer):
    calls = []

    def scrape_jobs(**kw):
        calls.append(kw)
        return answer(kw)

    monkeypatch.setattr(jobspy, "scrape_jobs", scrape_jobs)
    monkeypatch.setattr(li.time, "sleep", lambda s: None)
    return calls


def test_one_search_per_keyword_and_city(tmp_path, monkeypatch):
    calls = fake_jobspy(monkeypatch, lambda kw: pd.DataFrame())
    make(tmp_path).fetch(CITY_ONLY)
    assert [(c["search_term"], c["location"]) for c in calls] == [("Product Ops", "Barcelona, Spain"),
                                                                    ("Agile Coach", "Barcelona, Spain")]
    for c in calls:
        assert c["site_name"] == ["linkedin"]
        assert c["distance"] == 25            # 30 km → the smallest of LinkedIn's radius choices covering it
        assert c["hours_old"] == 24           # linkedin.days_back: 1
        assert not c.get("is_remote")         # the guest search ignores the remote filter (P335)


def test_radius_is_one_of_linkedins_choices(tmp_path, monkeypatch):
    calls = fake_jobspy(monkeypatch, lambda kw: pd.DataFrame())
    for km in (5, 30, 100):
        make(tmp_path).fetch({**CITY_ONLY, "keywords": ["a"], "nearby_km": km})
    assert [c["distance"] for c in calls] == [5, 25, 50]


def test_every_search_reads_linkedin_search_pages(tmp_path, monkeypatch):
    """P340: the city search reads linkedin.search_pages pages (the guest search matches loosely: 20 pages
    per keyword do not fit limits.stop_source_after_seconds); P339: every remote search reads
    linkedin.remote_search_pages (its job pages are loaded: LinkedIn answers 429 after about 100 requests)."""
    calls = fake_jobspy(monkeypatch, lambda kw: page(0))
    src = make(tmp_path, search_pages=7, remote_search_pages=1)
    src._fetch_description = lambda url, selector=None: ""
    src.fetch({**PROFILE, "keywords": ["a"]})
    assert [c["results_wanted"] for c in calls] == [70, 10]          # city: 7 pages of 10; remote: 1

    calls = fake_jobspy(monkeypatch, lambda kw: page(0))
    src = make(tmp_path / "city", search_pages=7)
    recs = src.fetch({**CITY_ONLY, "keywords": ["a"]})
    assert [(c["results_wanted"], c.get("offset")) for c in calls] == [(70, None)]   # 7 pages of 10, JobSpy pages
    assert len(recs) == 10
    assert src.fetch_completed


def test_says_when_a_search_stops_at_the_page_limit(tmp_path, monkeypatch, capsys):
    """P327: JobSpy returning as many jobs as results_wanted means the search stopped at its pages
    (linkedin.search_pages)."""
    fake_jobspy(monkeypatch, lambda kw: page(0, kw["results_wanted"]))
    src = make(tmp_path / "full", search_pages=2)
    src.fetch({**CITY_ONLY, "keywords": ["a"]})
    assert src.page_limit_reached
    assert "page limit" in capsys.readouterr().out

    fake_jobspy(monkeypatch, lambda kw: page(0, 50) if kw["search_term"].endswith(" remote") else page(0, 3))
    src = make(tmp_path / "remote", search_pages=5)
    src._fetch_description = lambda url, selector=None: ""
    src.fetch({**PROFILE, "keywords": ["a"]})
    assert src.page_limit_reached                                    # remote search: 5 pages of 10

    fake_jobspy(monkeypatch, lambda kw: page(0, kw["results_wanted"] - 1))
    src = make(tmp_path / "short", search_pages=2)
    src._fetch_description = lambda url, selector=None: ""
    src.fetch({**PROFILE, "keywords": ["a"]})
    assert not src.page_limit_reached
    assert src.fetch_completed


def test_jobspy_reads_the_date_and_every_location_of_a_real_page(tmp_path, monkeypatch):
    """A saved LinkedIn search page (last 24 hours: every date is marked `listdate--new`; one job is
    listed as "Greater Barcelona Metropolitan Area"), read by the installed JobSpy."""
    import jobspy.linkedin as jl

    html = (Path(__file__).parent / "data" / "linkedin_search_page.html").read_text(encoding="utf-8")

    class Resp:
        status_code = 200

        def __init__(self, text):
            self.text = text

    class Session:
        headers = {}

        def get(self, url, params=None, **kw):
            return Resp(html if not params.get("start") else "")

    monkeypatch.setattr(jl, "create_session", lambda **kw: Session())
    monkeypatch.setattr(jl.time, "sleep", lambda s: None)
    monkeypatch.setattr(li.time, "sleep", lambda s: None)
    recs = make(tmp_path).fetch({**PROFILE, "keywords": ["Product Ops"]})
    assert len(recs) == 10
    assert all(r["date_posted"] for r in recs)
    assert all(r["location"] for r in recs)
    assert "Greater Barcelona Metropolitan Area" in {r["location"] for r in recs}
    src = make(tmp_path)
    src._fetch_description = lambda url, selector=None: ""
    assert src.normalize(recs[0])["date_posted"] == recs[0]["date_posted"][:10]


def test_error_jobspy_only_logs_leaves_the_fetch_not_complete(tmp_path, monkeypatch, capsys):
    def answer(kw):
        logging.getLogger("JobSpy:LinkedIn").error("429 Response - Blocked by LinkedIn for too many requests")
        return page(0, 3)

    fake_jobspy(monkeypatch, answer)
    src = make(tmp_path)
    recs = src.fetch(PROFILE)
    assert len(recs) == 3                     # what came before the block is kept
    assert not src.fetch_completed
    assert "429" in capsys.readouterr().out
    assert not list(tmp_path.glob("linkedin*.json"))   # a partial fetch is not cached


def test_normalize_keeps_the_job_id_and_url_of_earlier_runs(tmp_path):
    src = make(tmp_path)
    src._fetch_description = lambda url, selector=None: "Fully remote role."
    job = src.normalize({"id": "li-4475534780", "job_url": "https://www.linkedin.com/jobs/view/4475534780",
                         "title": "Product Operations Specialist", "company": "C",
                         "location": "Barcelona, Catalonia, Spain", "date_posted": "2026-10-05"})
    assert job["external_id"] == "4475534780"
    assert job["url"] == "https://www.linkedin.com/jobs/view/4475534780/"
    assert job["remote"] is True              # from work_mode() on the description
    assert job["date_posted"] == "2026-10-05"


def test_waits_between_searches_as_the_rate_limit_list_says(tmp_path, monkeypatch):
    """R11: each search and the first job page come linkedin's wait_seconds after the previous search ended
    (JobSpy's own page requests are not seen by wait_for_site)."""
    import requests

    clock = {"now": 1000.0}
    monkeypatch.setattr(li.time, "monotonic", lambda: clock["now"])
    monkeypatch.setattr(li.time, "sleep", lambda s: clock.update(now=clock["now"] + s))
    started, asked = [], []

    def scrape_jobs(**kw):
        started.append(clock["now"])
        clock["now"] += 10                    # JobSpy reads its pages for 10 s
        return page(len(started) * 10, 1)

    class Page:
        status_code, headers = 200, {"Content-Type": "text/html; charset=utf-8"}
        text = "<html><main>" + "job text " * 20 + "</main></html>"

        def raise_for_status(self):
            pass

    monkeypatch.setattr(jobspy, "scrape_jobs", scrape_jobs)
    monkeypatch.setattr(requests, "get", lambda url, **k: asked.append(clock["now"]) or Page())
    src = LinkedInSource(with_settings({"cache_dir": str(tmp_path), "sources": {"linkedin": {"wait_seconds": 3}},
                                        "waits": {"pause_between_requests_seconds": 2, "after_429_seconds": 10},
                                        "limits": {"max_pages_per_source": 20, "detail_429s_in_a_row": 3, "stop_search_after_seconds": 300},
                                        "linkedin": {"days_back": 1, "search_pages": 5, "remote_search_pages": 1}}))
    recs = src.fetch({**PROFILE, "locations": ["Barcelona, Spain"]})
    src.normalize(recs[0])
    assert started == [1000, 1013]            # 2nd search: 3 s after the 1st ended
    assert asked == [1026]                    # 1st job page: 3 s after the last search ended


def test_the_date_comes_from_the_shared_date_value(tmp_path, monkeypatch):
    """P170: date_posted is dates.date_value of JobSpy's date, not the plugin's own copy."""
    seen = []
    monkeypatch.setattr(li, "date_value", lambda v: seen.append(v) or "2026-10-05")
    src = make(tmp_path)
    src._fetch_description = lambda url, selector=None: ""
    job = src.normalize({"id": "li-1", "title": "T", "date_posted": "2026-10-05T00:00:00"})
    assert seen == ["2026-10-05T00:00:00"]
    assert job["date_posted"] == "2026-10-05"
    assert not hasattr(li, "_iso_day")


def test_remote_search_in_the_profile_country(tmp_path, monkeypatch):
    """P335: the guest search ignores the remote filter, so a profile with Remote gets one more search
    per keyword, "<keyword> remote" in its country, linkedin.remote_search_pages pages; that search's job pages are loaded in fetch(), so
    the keep filter sees a "Madrid" job whose ad says "100% remoto" as remote."""
    def answer(kw):
        if kw["search_term"].endswith(" remote"):
            return pd.DataFrame([{"id": "li-77", "title": "Product Owner", "company": "C",
                                  "location": "Madrid, Community of Madrid, Spain"}])
        return page(0, 1)

    calls = fake_jobspy(monkeypatch, answer)
    src = make(tmp_path)
    loaded = []
    src._fetch_description = lambda url, selector=None: loaded.append(url) or "Trabajo 100% remoto desde España."
    recs = src.fetch(PROFILE)
    assert [(c["search_term"], c["location"], c["distance"], c["hours_old"], c["results_wanted"]) for c in calls] == [
        ("Product Ops", "Barcelona, Spain", 25, 24, 50), ("Agile Coach", "Barcelona, Spain", 25, 24, 50),
        ("Product Ops remote", "Spain", None, 24, 10), ("Agile Coach remote", "Spain", None, 24, 10)]
    assert loaded == ["https://www.linkedin.com/jobs/view/77/"]     # only the remote search's job, once
    src._defer_details = True                                        # run()'s first pass: no job pages
    job = src.normalize(next(r for r in recs if r["id"] == "li-77"))
    assert job["remote"] is True
    assert src._matches_profile(job, PROFILE)

    calls.clear()
    make(tmp_path / "city").fetch(CITY_ONLY)
    assert [c["location"] for c in calls] == ["Barcelona, Spain", "Barcelona, Spain"]   # no Remote: no remote search


def test_remote_search_in_each_remote_country(tmp_path, monkeypatch):
    """P339: a profile reading English also gets "<keyword> remote" in each country of remote_countries.en,
    after every city search and every search in its own country; their job pages are loaded and a remote
    job listed there is kept. A profile that does not read English gets none."""
    def answer(kw):
        if (kw["search_term"], kw["location"]) == ("Product Ops remote", "Qatar"):
            return pd.DataFrame([{"id": "li-88", "title": "Product Ops Lead", "company": "C", "location": "Doha, Qatar"}])
        return pd.DataFrame()

    calls = fake_jobspy(monkeypatch, answer)
    src = make(tmp_path)
    src.config["remote_countries"] = {"en": ["Belgium", "Qatar"]}
    loaded = []
    src._fetch_description = lambda url, selector=None: loaded.append(url) or "This is a fully remote role."
    english = {**PROFILE, "languages": ["en", "es"]}
    recs = src.fetch(english)
    assert [(c["search_term"], c["location"], c["distance"]) for c in calls] == [
        ("Product Ops", "Barcelona, Spain", 25), ("Agile Coach", "Barcelona, Spain", 25),
        ("Product Ops remote", "Spain", None), ("Agile Coach remote", "Spain", None),
        ("Product Ops remote", "Belgium", None), ("Agile Coach remote", "Belgium", None),
        ("Product Ops remote", "Qatar", None), ("Agile Coach remote", "Qatar", None)]
    assert loaded == ["https://www.linkedin.com/jobs/view/88/"]
    src._defer_details = True
    job = src.normalize(recs[0])
    assert job["remote"] is True
    assert src._matches_profile(job, english)

    calls.clear()
    spanish = make(tmp_path / "es")
    spanish.config["remote_countries"] = {"en": ["Belgium", "Qatar"]}
    spanish.fetch({**PROFILE, "languages": ["es"]})
    assert [c["location"] for c in calls] == ["Barcelona, Spain", "Barcelona, Spain", "Spain", "Spain"]


class Clock:
    """time.monotonic and time.sleep of every module (one `time` module): sleeping moves the clock."""

    def __init__(self, monkeypatch):
        self.now = 1000.0
        monkeypatch.setattr(li.time, "monotonic", lambda: self.now)
        monkeypatch.setattr(li.time, "sleep", self.sleep)

    def sleep(self, seconds):
        self.now += seconds


def jobspy_reads(monkeypatch, clock, seconds, pages):
    """The installed JobSpy reads a saved search page from a fake LinkedIn: each page request takes
    seconds(keyword), and a keyword has pages(keyword) pages (10 other jobs on each, page 1 the same for
    every keyword), then LinkedIn's empty page. Returns the time of each page request."""
    import re

    import jobspy.linkedin as jl

    html = (Path(__file__).parent / "data" / "linkedin_search_page.html").read_text(encoding="utf-8")
    empty = "<!DOCTYPE html>\n\n<!---->"   # what LinkedIn answers after the last page of a search
    asked = []

    def jobs_from(start):
        return re.sub(r"jobPosting:(\d+)", lambda m: f"jobPosting:{int(m.group(1)) + start}", html)

    class Resp:
        status_code = 200

        def __init__(self, text):
            self.text = text

    class Session:
        headers = {}

        def get(self, url, params=None, **kw):
            asked.append(clock.now)
            clock.now += seconds(params["keywords"])
            start = params.get("start", 0)
            return Resp(jobs_from(start) if start // 10 < pages(params["keywords"]) else empty)

    monkeypatch.setattr(jl, "create_session", lambda **kw: Session())
    return asked


def test_jobspy_waits_between_search_pages_as_rate_limits_says(tmp_path, monkeypatch):
    """P340, P375: between two search pages JobSpy waits through the plugin's wait_for_site: linkedin's
    wait_seconds, counted from the previous page request."""
    clock = Clock(monkeypatch)
    asked = jobspy_reads(monkeypatch, clock, seconds=lambda k: 1, pages=lambda k: 3)
    LinkedInSource(with_settings({"cache_dir": str(tmp_path), "sources": {"linkedin": {"wait_seconds": 3}},
                                  "waits": {"pause_between_requests_seconds": 2},
                                  "limits": {"max_pages_per_source": 20, "stop_search_after_seconds": 300},
                                  "linkedin": {"days_back": 1, "search_pages": 5, "remote_search_pages": 1}})).fetch({**CITY_ONLY, "keywords": ["a"]})
    assert asked == [1000, 1003, 1006, 1009]  # 3 pages of jobs, then the empty page that ends the search


def test_search_stopped_between_its_search_pages(tmp_path, monkeypatch, capsys):
    """P375 (R12, S18): a search still reading JobSpy's search pages after limits.stop_search_after_seconds
    stops at its next page; the next search runs and finds the same jobs again, which are kept."""
    clock = Clock(monkeypatch)
    jobspy_reads(monkeypatch, clock, seconds=lambda k: 200 if k == "Jira" else 1,
                 pages=lambda k: 99 if k == "Jira" else 1)
    src = LinkedInSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                                        "limits": {"max_pages_per_source": 20, "stop_search_after_seconds": 300},
                                        "linkedin": {"days_back": 1, "search_pages": 5, "remote_search_pages": 1}}))
    recs = src.fetch({**CITY_ONLY, "keywords": ["Jira", "Agile"]})
    assert len(recs) == 10                    # Agile's page: the same 10 jobs Jira's stopped search had
    out = capsys.readouterr().out
    assert "'Jira' in Barcelona, Spain" in out and "stop_search_after_seconds" in out
    assert not src.fetch_completed
    assert not list(tmp_path.glob("linkedin*.json"))   # a fetch with a stopped search is not cached


def test_search_stopped_between_its_job_pages(tmp_path, monkeypatch, capsys):
    """P375 (R12, S18): the remote search's job pages are part of its search; a search over
    limits.stop_search_after_seconds stops at its next job page, its jobs are dropped, the next searches
    run and their jobs are kept."""
    clock = Clock(monkeypatch)

    def answer(kw):
        if kw["search_term"] == "Product Ops remote":
            return page(100, 5)
        return page(0, 1) if kw["search_term"] == "Product Ops" else page(100, 2)

    fake_jobspy(monkeypatch, answer)
    monkeypatch.setattr(li.time, "sleep", clock.sleep)
    src = LinkedInSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                                        "limits": {"max_pages_per_source": 20, "stop_search_after_seconds": 300},
                                        "linkedin": {"days_back": 1, "search_pages": 5, "remote_search_pages": 1}}))

    def job_page(url, selector=None):
        src.wait_for_site(url)
        clock.now += 200                      # each job page of the searches takes 200 s
        return "text"

    src._fetch_description = job_page
    recs = src.fetch(PROFILE)
    # Product Ops remote: stopped at its 3rd job page; Agile Coach in Barcelona finds 2 of its jobs again;
    # Agile Coach remote: the same 2 jobs, already kept, so no job page.
    assert sorted(r["id"] for r in recs) == ["li-0", "li-100", "li-101"]
    out = capsys.readouterr().out
    assert "'Product Ops remote' in Spain" in out and "stop_search_after_seconds" in out
    assert not src.fetch_completed
    assert not list(tmp_path.glob("linkedin*.json"))


def test_job_page_comes_from_the_light_address(tmp_path, monkeypatch):
    """P340: the description is read from LinkedIn's light job address (jobs-guest/jobs/api/jobPosting/<id>,
    1/5 the size of /jobs/view/<id>/); the job's url stays /jobs/view/<id>/."""
    import requests

    asked = []

    class Page:
        status_code, headers = 200, {"Content-Type": "text/html; charset=utf-8"}
        text = ('<html><section class="description"><div class="show-more-less-html__markup">'
                + "Trabajo 100% remoto. " * 5 + '</div><button>Show more</button></section></html>')

        def raise_for_status(self):
            pass

    monkeypatch.setattr(requests, "get", lambda url, **k: asked.append(url) or Page())
    job = make(tmp_path).normalize({"id": "li-77", "title": "Product Owner", "company": "C", "location": "Madrid"})
    assert asked == ["https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/77"]
    assert job["url"] == "https://www.linkedin.com/jobs/view/77/"
    assert job["description"].startswith("Trabajo 100% remoto.")
    assert "Show more" not in job["description"]


def test_each_search_keeps_its_jobs(tmp_path, monkeypatch):
    """S19.1 (R10): the jobs of each search that ends are written to the partial file, so a fetch killed
    during a later search keeps them."""
    def answer(kw):
        if kw["search_term"] == "Agile Coach":
            raise SystemExit("killed")            # a killed process stops here: nothing after it runs
        return page(0, 2)

    fake_jobspy(monkeypatch, answer)
    src = make(tmp_path)
    src.partial_path = tmp_path / "linkedin.partial.json"
    src._fetch_description = lambda url, selector=None: "The ad."
    src._matches_profile = lambda job, profile: True
    try:
        src.run(CITY_ONLY)
    except SystemExit:
        pass
    partial = json.loads(src.partial_path.read_text(encoding="utf-8"))
    assert [j["external_id"] for j in partial["jobs"]] == ["0", "1"]
    assert all(j["dedup_hash"] for j in partial["jobs"])
    assert partial["running"] == "'Agile Coach' in Barcelona, Spain"


def test_a_429_lists_the_search_and_the_ones_not_run(tmp_path, monkeypatch, capsys):
    """S19.1 (R10): a 429 still stops LinkedIn (it blocks after a few requests); the search that got it is
    listed with the error, each search after it as not run."""
    def answer(kw):
        logging.getLogger("JobSpy:LinkedIn").error("429 Response - Blocked by LinkedIn for too many requests")
        return page(0, 3)

    fake_jobspy(monkeypatch, answer)
    src = make(tmp_path)
    recs = src.fetch(PROFILE)
    assert len(recs) == 3
    assert [s["search"] for s in src.searches_not_fetched] == [
        "'Product Ops' in Barcelona, Spain", "'Agile Coach' in Barcelona, Spain",
        "'Product Ops remote' in Spain", "'Agile Coach remote' in Spain"]
    assert src.searches_not_fetched[0]["reason"].startswith("error: 429")
    assert all(s["reason"].startswith("not run") for s in src.searches_not_fetched[1:])
    assert not src.fetch_completed
