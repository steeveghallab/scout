import logging
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import jobspy  # noqa: E402

import discovery.sources.passive.linkedin as li  # noqa: E402
from discovery.sources.passive.linkedin import LinkedInSource  # noqa: E402

PROFILE = {"keywords": ["Product Ops", "Agile Coach"], "locations": ["Barcelona, Spain", "Remote"], "nearby_km": 30}
CITY_ONLY = {**PROFILE, "locations": ["Barcelona, Spain"]}


def make(tmp_path, search_pages=5):
    return LinkedInSource({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                           "limits": {"max_pages_per_source": 20},
                           "linkedin": {"days_back": 1, "search_pages": search_pages}})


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
    """P340: the city search and the remote search both read linkedin.search_pages pages (the guest
    search matches loosely: 20 pages per keyword do not fit limits.stop_source_after_seconds)."""
    calls = fake_jobspy(monkeypatch, lambda kw: page(0))
    src = make(tmp_path, search_pages=7)
    src._fetch_description = lambda url, selector=None: ""
    src.fetch({**PROFILE, "keywords": ["a"]})
    assert [c["results_wanted"] for c in calls] == [70, 70]          # city and remote: 7 pages of 10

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
    """R11: each search and the first job page come rate_limits' seconds after the previous search ended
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
    src = LinkedInSource({"cache_dir": str(tmp_path), "rate_limits": {"linkedin.com": 3},
                          "waits": {"pause_between_requests_seconds": 2, "after_429_seconds": 10},
                          "limits": {"max_pages_per_source": 20, "detail_429s_in_a_row": 3},
                          "linkedin": {"days_back": 1, "search_pages": 5}})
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
    per keyword, "<keyword> remote" in its country, linkedin.search_pages pages (the search matches
    loosely); that search's job pages are loaded in fetch(), so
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
        ("Product Ops", "Barcelona, Spain", 25, 24, 50), ("Product Ops remote", "Spain", None, 24, 50),
        ("Agile Coach", "Barcelona, Spain", 25, 24, 50), ("Agile Coach remote", "Spain", None, 24, 50)]
    assert loaded == ["https://www.linkedin.com/jobs/view/77/"]     # only the remote search's job, once
    src._defer_details = True                                        # run()'s first pass: no job pages
    job = src.normalize(next(r for r in recs if r["id"] == "li-77"))
    assert job["remote"] is True
    assert src._matches_profile(job, PROFILE)

    calls.clear()
    make(tmp_path / "city").fetch(CITY_ONLY)
    assert [c["location"] for c in calls] == ["Barcelona, Spain", "Barcelona, Spain"]   # no Remote: no remote search


def test_jobspy_waits_between_search_pages_as_rate_limits_says(tmp_path, monkeypatch):
    """P340: JobSpy waits delay + up to band_delay seconds between search pages (3-7 s); the plugin sets
    them to rate_limits' seconds for linkedin.com."""
    import jobspy.linkedin as jl

    seen = []
    fake_jobspy(monkeypatch, lambda kw: seen.append((jl.LinkedIn.delay, jl.LinkedIn.band_delay)) or pd.DataFrame())
    monkeypatch.setattr(jl.LinkedIn, "delay", 3)
    monkeypatch.setattr(jl.LinkedIn, "band_delay", 4)
    LinkedInSource({"cache_dir": str(tmp_path), "rate_limits": {"linkedin.com": 1},
                    "waits": {"pause_between_requests_seconds": 2}, "limits": {"max_pages_per_source": 20},
                    "linkedin": {"days_back": 1, "search_pages": 5}}).fetch(CITY_ONLY)
    assert seen == [(1, 0), (1, 0)]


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
