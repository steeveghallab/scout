import json
import re
from datetime import date, timedelta

import pytest
import requests

from conftest import with_settings
from storage import db
import fetch.base as base
import discovery.sources.passive.wellfound as wf
from discovery.sources.passive.wellfound import WellfoundSource


class JobPage:
    """A job page answer: `html` with status 200."""
    def __init__(self, html):
        self.status_code, self.headers, self.text = 200, {"Content-Type": "text/html; charset=utf-8"}, html
        self.content = html.encode("utf-8")

    def raise_for_status(self):
        pass


@pytest.fixture(autouse=True)
def job_pages(monkeypatch):
    """Job pages are never asked online: each one answers a page with no job data, unless a test sets
    `job_pages.html`; `job_pages.asked` lists the urls asked."""
    class Pages:
        html = "<html></html>"
        asked = []

    def fake_get(url, **kwargs):
        Pages.asked.append(url)
        return JobPage(Pages.html)

    monkeypatch.setattr(requests, "get", fake_get)
    return Pages


def page_html(ids, role=None):
    """A Wellfound page: the remote jobs of `role`, or (role None) the list of all remote jobs, where the site
    sends a role it does not have."""
    data = {f"JobListingSearchResult:{i}": {"id": i, "title": f"Job {i}"} for i in ids}
    next_data = {"page": "/seoLanding/roleRemoteSearch" if role else "/seoLanding/remoteSearch",
                 "query": {"role": role} if role else {},
                 "props": {"pageProps": {"apolloState": {"data": data}}}}
    return f'<script id="__NEXT_DATA__">{json.dumps(next_data)}</script>'


def test_wellfound_searches_every_profile_keyword(tmp_path, monkeypatch, capsys):
    """One role page per profile keyword, no role written in the code; a keyword the site has no role for is
    reported and the jobs of the page it lands on are not kept; a job found by two keywords is kept once."""
    roles = {"scrum-master": ["1", "11"], "agile-coach": ["1", "12"]}
    asked = []

    def fake_fetch_rendered(url, **kwargs):
        asked.append(url)
        role, page = re.match(r"https://wellfound\.com/role/r/([^?]+)\?remote=true&page=(\d+)$", url).groups()
        if role not in roles:
            return page_html(["99"])
        return page_html(roles[role] if page == "1" else [], role)

    monkeypatch.setattr(wf, "fetch_rendered", fake_fetch_rendered)
    source = WellfoundSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                                            "limits": {"max_pages_per_source": 20}}))
    recs = source.fetch({"keywords": ["Scrum Master", "Product Ops", "Agile Coach"], "locations": ["Remote"]})
    assert [url for url in asked if url.endswith("page=1")] == [
        "https://wellfound.com/role/r/scrum-master?remote=true&page=1",
        "https://wellfound.com/role/r/product-ops?remote=true&page=1",
        "https://wellfound.com/role/r/agile-coach?remote=true&page=1"]
    assert not any("product-manager" in url for url in asked)
    assert [r["id"] for r in recs] == ["1", "11", "12"]
    assert "'Product Ops'" in capsys.readouterr().out


def place_page_html(ids, role=None, place=None):
    """A Wellfound role-and-place page; for a role it does not have the site shows the list of the place's jobs
    (its page "/seoLanding/locationSearch"), for a place it does not have the list of the role's jobs
    ("/seoLanding/roleSearch"), the missing one not in the page's query."""
    data = {f"JobListingSearchResult:{i}": {"id": i, "title": f"Job {i}"} for i in ids}
    query = {k: v for k, v in (("role", role), ("location", place)) if v}
    page = "/seoLanding/roleLocationSearch" if role and place else "/seoLanding/roleSearch" if role else "/seoLanding/locationSearch"
    next_data = {"page": page, "query": query,
                 "props": {"pageProps": {"apolloState": {"data": data}}}}
    return f'<script id="__NEXT_DATA__">{json.dumps(next_data)}</script>'


def test_wellfound_searches_the_country_of_each_profile_city_and_remote_only_when_wanted(tmp_path, monkeypatch, capsys):
    """Per keyword: the role's page in the country of each profile city (its nearby towns are in it), then the
    role's remote page only when the profile's locations include Remote; a country the site has no page for
    is reported and the jobs of the page it lands on are not kept; a job found twice is kept once."""
    countries = {"spain": ["1", "2"], "united-states": ["3"]}
    remote = ["2", "4"]
    asked = []

    def fake_fetch_rendered(url, **kwargs):
        asked.append(url)
        m = re.match(r"https://wellfound\.com/role/l/product-manager/([^?]+)\?page=(\d+)$", url)
        if m:
            place, page = m.groups()
            if place not in countries:
                return place_page_html(["99"], role="product-manager")
            return place_page_html(countries[place] if page == "1" else [], "product-manager", place)
        page = re.match(r"https://wellfound\.com/role/r/product-manager\?remote=true&page=(\d+)$", url).group(1)
        return page_html(remote if page == "1" else [], "product-manager")

    monkeypatch.setattr(wf, "fetch_rendered", fake_fetch_rendered)
    settings = {"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                "limits": {"max_pages_per_source": 20}}
    recs = WellfoundSource(with_settings(settings)).fetch(
        {"keywords": ["Product Manager"],
         "locations": ["Barcelona, Spain", "Sitges, Spain", "Atlantis, Narnia", "San Diego, California, United States",
                       "Remote"]})
    assert [url for url in asked if url.endswith("page=1")] == [
        "https://wellfound.com/role/l/product-manager/spain?page=1",
        "https://wellfound.com/role/l/product-manager/narnia?page=1",
        "https://wellfound.com/role/l/product-manager/united-states?page=1",
        "https://wellfound.com/role/r/product-manager?remote=true&page=1"]
    assert [r["id"] for r in recs] == ["1", "2", "3", "4"]
    assert "'Product Manager' in Narnia" in capsys.readouterr().out

    asked.clear()
    WellfoundSource(with_settings({**settings, "cache_dir": str(tmp_path / "2")})).fetch(
        {"keywords": ["Product Manager"], "locations": ["Barcelona, Spain"]})
    assert [url for url in asked if url.endswith("page=1")] == ["https://wellfound.com/role/l/product-manager/spain?page=1"]


def test_wellfound_drops_an_office_job_whose_every_city_is_far_and_a_remote_job_for_other_countries(tmp_path):
    """P263 (R9): an office job in several cities is kept when one of them is near a profile city and dropped
    when every one is far (the shared keep filter reads each city of the job); a remote job open only to
    other countries is dropped, one open to Spain or Europe kept."""
    source = WellfoundSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0}}))
    profile = {"locations": ["Barcelona, Spain", "Remote"], "nearby_km": 30, "languages": ["en"]}
    cases = {
        "office_far": {"id": "1", "title": "A", "remote": False, "locationNames": ["London", "Paris", "Madrid"]},
        "office_near": {"id": "2", "title": "B", "remote": False, "locationNames": ["London", "Barcelona"]},
        "remote_us": {"id": "3", "title": "C", "remote": True, "locationNames": ["New York"],
                      "acceptedRemoteLocationNames": ["United States"]},
        "remote_europe": {"id": "4", "title": "D", "remote": True, "locationNames": ["Berlin"],
                          "acceptedRemoteLocationNames": ["Europe"]},
    }
    assert {name: source._matches_profile(source.normalize(raw), profile) for name, raw in cases.items()} == {
        "office_far": False, "office_near": True, "remote_us": False, "remote_europe": True}


def test_wellfound_decides_a_remote_job_by_its_hire_countries_not_its_office(tmp_path):
    """P345 (R9): a remote job's place is its office ("Job Location"); the countries it hires in are
    `acceptedRemoteLocationNames`, none listed being "Everywhere". A remote job hiring everywhere is kept
    whatever its office, one hiring only in other countries dropped even with its office near Barcelona."""
    source = WellfoundSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0}}))
    profile = {"locations": ["Barcelona, Spain", "Remote"], "nearby_km": 30, "languages": ["en"]}
    cases = {
        "everywhere_office_abroad": {"id": "1", "title": "A", "remote": True, "locationNames": ["Romania"],
                                     "acceptedRemoteLocationNames": []},
        "us_office_near": {"id": "2", "title": "B", "remote": True, "locationNames": ["Barcelona"],
                           "acceptedRemoteLocationNames": ["United States"]},
        "everywhere_title_us": {"id": "3", "title": "Engineer - US Remote", "remote": True, "locationNames": [],
                                "acceptedRemoteLocationNames": []},
    }
    normalized = {name: source.normalize(raw) for name, raw in cases.items()}
    assert normalized["everywhere_office_abroad"]["location"] == "Remote: Everywhere (Romania)"
    assert {name: source._matches_profile(job, profile) for name, job in normalized.items()} == {
        "everywhere_office_abroad": True, "us_office_near": False, "everywhere_title_us": False}


def test_wellfound_error_page_keeps_pages_read_and_is_not_cached(tmp_path, monkeypatch, capsys):
    """P264 (R10): a page with no `__NEXT_DATA__` (the site's 404 page, a block) and a render that fails are
    errors of their search only: each is printed and listed as not fetched, the jobs of the pages read before
    are kept, the next search runs, and nothing is cached."""
    asked = []

    def fake_fetch_rendered(url, **kwargs):
        asked.append(url)
        if "scrum-master" in url:
            raise RuntimeError("Page.goto: Timeout 25000ms exceeded")
        if url.endswith("page=1"):
            return place_page_html(["1", "2"], "product-ops", "spain")
        return "<title>Page not found - 404 | Wellfound</title>"

    monkeypatch.setattr(wf, "fetch_rendered", fake_fetch_rendered)
    source = WellfoundSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                                            "limits": {"max_pages_per_source": 20}}))
    recs = source.fetch({"keywords": ["Product Ops", "Scrum Master"], "locations": ["Barcelona, Spain"]})
    assert asked == ["https://wellfound.com/role/l/product-ops/spain?page=1",
                     "https://wellfound.com/role/l/product-ops/spain?page=2",
                     "https://wellfound.com/role/l/scrum-master/spain?page=1"]
    assert [r["id"] for r in recs] == ["1", "2"]
    assert [s["search"] for s in source.searches_not_fetched] == ["'Product Ops' in Spain", "'Scrum Master' in Spain"]
    out = capsys.readouterr().out
    assert "search 'Product Ops' in Spain failed" in out and "no __NEXT_DATA__ on page 2" in out
    assert "search 'Scrum Master' in Spain failed" in out
    assert not list(tmp_path.glob("wellfound*.json"))
    assert source.fetch_completed is False


def test_wellfound_reports_the_page_limit(tmp_path, monkeypatch, capsys):
    """A search still finding new jobs at limits.max_pages_per_source marks the run "page limit reached"."""
    monkeypatch.setattr(wf, "fetch_rendered",
                        lambda url, **kwargs: place_page_html([url[-1]], "product-ops", "spain"))
    source = WellfoundSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                                            "limits": {"max_pages_per_source": 2}}))
    source.fetch({"keywords": ["Product Ops"], "locations": ["Barcelona, Spain"]})
    assert source.page_limit_reached is True
    assert "stopped at the page limit (limits.max_pages_per_source=2)" in capsys.readouterr().out
    assert source.fetch_completed is False   # may have more, older, jobs past the page limit


def test_wellfound_waits_the_pause_between_page_requests(tmp_path, monkeypatch):
    """P265 (R11): every page is rendered from one host: each request after the first waits
    waits.pause_between_requests_seconds."""
    now, slept = [1000.0], []
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])

    def sleep(seconds):
        slept.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(base.time, "sleep", sleep)
    monkeypatch.setattr(wf, "fetch_rendered", lambda url, **kwargs: place_page_html(
        ["1"] if url.endswith("page=1") else [], "product-ops", "spain"))
    source = WellfoundSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 2},
                                            "limits": {"max_pages_per_source": 20}}))
    source.fetch({"keywords": ["Product Ops"], "locations": ["Barcelona, Spain", "Remote"]})
    assert slept == [2, 2]   # 3 requests: Spain page 1 and 2, remote page 1


def test_wellfound_stops_a_search_over_its_time_limit(tmp_path, monkeypatch, capsys):
    """P426 (R12, S18): each search (one keyword in one place) is run by run_search; past
    limits.stop_search_after_seconds before its next page request, no request is sent, the search is printed
    and listed as not fetched, and the next search is tried."""
    clock = iter(range(0, 10**6, 1000))
    monkeypatch.setattr(base.time, "monotonic", lambda: float(next(clock)))
    asked = []
    monkeypatch.setattr(wf, "fetch_rendered", lambda url, **kwargs: asked.append(url))
    source = WellfoundSource(with_settings({"cache_dir": str(tmp_path), "limits": {"stop_search_after_seconds": 300}}))
    assert source.fetch({"keywords": ["Product Ops"], "locations": ["Barcelona, Spain", "Remote"]}) == []
    assert asked == []
    assert [s["search"] for s in source.searches_not_fetched] == ["'Product Ops' in Spain", "'Product Ops' in remote"]
    assert ("search 'Product Ops' in Spain stopped after 300s (limits.stop_search_after_seconds): its pages not "
            "read yet are not fetched, so some of its jobs may be missing") in capsys.readouterr().out


def test_wellfound_drops_a_job_older_than_the_last_run(tmp_path, monkeypatch):
    """P310 (R7), P615 (R10): the list is not sorted newest first, so a job older than fetch_since()'s date is
    dropped per job, not by stopping paging, and counted under its own reason apart from a job outside the
    profile's places; a job on or after that date is kept."""
    from datetime import datetime, timezone

    def live_start_at(days_ago):
        return int(datetime.combine(date.today() - timedelta(days=days_ago), datetime.min.time(),
                                    tzinfo=timezone.utc).timestamp())

    def job(i, days_ago, countries):
        return {"id": i, "title": f"Job {i}", "remote": True, "acceptedRemoteLocationNames": countries,
                "liveStartAt": live_start_at(days_ago)}

    records = [job("1", 8, []), job("2", 6, []), job("3", 6, ["Japan"])]
    source = WellfoundSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0}}))
    monkeypatch.setattr(source, "fetch", lambda profile: records)
    source._since = date.today() - timedelta(days=7)
    jobs = source.run({"locations": ["Barcelona, Spain", "Remote"], "languages": ["en"]})
    assert [j["title"] for j in jobs] == ["Job 2"]
    assert source.dropped == {base.OLDER_THAN_ASKED: 1, base.OUTSIDE_PLACES: 1}


def test_wellfound_marks_its_fetch_complete(tmp_path, monkeypatch, capsys):
    """P310 (R10): a run that reads every page with no error and no page limit marks its fetch complete, so
    run_jobs.py moves the last-run date; the date it asked for is printed."""
    monkeypatch.setattr(wf, "fetch_rendered",
                        lambda url, **kwargs: place_page_html(["1"] if url.endswith("page=1") else [],
                                                              "product-ops", "spain"))
    source = WellfoundSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                                            "limits": {"max_pages_per_source": 20}}))
    source.since_date = date.today() - timedelta(days=7)
    source.fetch({"keywords": ["Product Ops"], "locations": ["Barcelona, Spain"]})
    assert source.fetch_completed is True
    assert f"jobs from {source.since_date.isoformat()} (last complete run)" in capsys.readouterr().out


def test_wellfound_reads_the_posting_date_with_the_shared_date_reader(tmp_path):
    """P325: `liveStartAt` (Unix seconds) is read with the shared `date_value` (dates.py), not the
    plugin's own `datetime.fromtimestamp`; a value outside 2000-2100 (not a date) gives None."""
    source = WellfoundSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0}}))
    assert source.normalize({"id": "1", "title": "A", "liveStartAt": 1700000000})["date_posted"] == "2023-11-14"
    assert source.normalize({"id": "2", "title": "B", "liveStartAt": 1})["date_posted"] is None
    assert source.normalize({"id": "3", "title": "C"})["date_posted"] is None


def test_wellfound_keeps_a_hybrid_job_flagged_remote_by_the_site_as_hybrid(tmp_path):
    """P325: the site's `remote` flag is not trusted blindly — the ad's own words (title +
    description, `work_mode`) decide; a job the site flags remote whose text names partial home
    office is kept as hybrid (tagged "hybrid", "(hybrid)" after its place), like every other
    plugin, not as a remote job."""
    source = WellfoundSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0}}))
    profile = {"locations": ["Barcelona, Spain", "Remote"], "nearby_km": 30, "languages": ["en"]}
    hybrid_raw = {"id": "1", "title": "Product Manager", "remote": True, "locationNames": ["Barcelona"],
                  "acceptedRemoteLocationNames": [], "description": "2 days a week home office, 3 in our office."}
    full_remote_raw = {"id": "2", "title": "Product Manager", "remote": True, "locationNames": ["Berlin"],
                       "acceptedRemoteLocationNames": [], "description": "Fully remote position."}

    hybrid = source.normalize(hybrid_raw)
    full_remote = source.normalize(full_remote_raw)

    assert hybrid["remote"] is False
    assert hybrid["tags"] == ["hybrid", "loose_remote"]
    assert hybrid["location"] == "Barcelona (hybrid)"
    assert source._matches_profile(hybrid, profile) is True   # office near Barcelona

    assert full_remote["remote"] is True
    assert "hybrid" not in full_remote["tags"]


def test_wellfound_renders_a_page_with_the_configured_wait(tmp_path, monkeypatch):
    """P470: the wait for a page to render comes from waits.browser_render_seconds, not a number fixed
    in the plugin."""
    timeouts = []

    def fake_fetch_rendered(url, **kwargs):
        timeouts.append(kwargs["timeout"])
        return place_page_html(["1"] if url.endswith("page=1") else [], "product-ops", "spain")

    monkeypatch.setattr(wf, "fetch_rendered", fake_fetch_rendered)
    source = WellfoundSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0,
                                                                                   "browser_render_seconds": 5},
                                            "limits": {"max_pages_per_source": 20}}))
    source.fetch({"keywords": ["Product Ops"], "locations": ["Barcelona, Spain"]})
    assert timeouts and all(t == 5000 for t in timeouts)


def test_wellfound_date_filter_still_applies_on_a_cache_hit(tmp_path, monkeypatch):
    """P310: the cache holds every job the site returned, old ones included (nothing is dropped while
    paging); fetch_since() must still be set when fetch() returns straight from the cache, so a cached
    run drops old jobs exactly as a fresh one does."""
    monkeypatch.setattr(wf, "fetch_rendered",
                        lambda url, **kwargs: place_page_html(["1"] if url.endswith("page=1") else [],
                                                              "product-ops", "spain"))
    settings = {"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                "limits": {"max_pages_per_source": 20}}
    first = WellfoundSource(with_settings(settings))
    first.since_date = date.today() - timedelta(days=7)
    first.fetch({"keywords": ["Product Ops"], "locations": ["Barcelona, Spain"]})

    cached_source = WellfoundSource(with_settings(settings))
    cached_source.since_date = date.today() - timedelta(days=7)
    cached_source.fetch({"keywords": ["Product Ops"], "locations": ["Barcelona, Spain"]})
    assert cached_source._since == cached_source.since_date


def test_a_loose_remote_flag_is_tagged(tmp_path):
    """V37.3: `remote` is loose (set on jobs whose ad says hybrid, and whose work type is ONSITE); the work type
    (remoteConfig.kind REMOTE) is clear."""
    source = WellfoundSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0}}))
    raw = {"id": "1", "title": "Product Manager", "remote": True, "locationNames": ["Miami"],
           "acceptedRemoteLocationNames": [], "description": "Join our team."}
    loose = source.normalize({**raw, "remoteConfig": {"kind": "ONSITE_OR_REMOTE"}})
    clear = source.normalize({**raw, "remoteConfig": {"kind": "REMOTE"}})
    assert (loose["remote"], "loose_remote" in loose["tags"], db.listing_values(loose)[1]) == (True, True, '["unknown"]')
    assert (clear["remote"], "loose_remote" in clear["tags"], db.listing_values(clear)[1]) == (True, False, '["remote"]')


def test_a_wellfound_search_with_no_job_says_why(tmp_path, monkeypatch):
    """P605 (R10): a first page with no job is named from the site's own marks: another list (the site has no
    such role), a page with no `__NEXT_DATA__` (its search listed as not fetched), or the role's page with no
    job; a search with jobs is named nothing."""
    def fake_fetch_rendered(url, **kwargs):
        role, page = re.match(r"https://wellfound\.com/role/r/([^?]+)\?remote=true&page=(\d+)$", url).groups()
        return {"zqxwvjkp": page_html(["99"]), "broken": "<title>Page not found - 404 | Wellfound</title>",
                "empty": page_html([], "empty"),
                "product-ops": page_html(["1"] if page == "1" else [], "product-ops")}[role]

    monkeypatch.setattr(wf, "fetch_rendered", fake_fetch_rendered)
    source = WellfoundSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                                            "limits": {"max_pages_per_source": 20}}))
    recs = source.fetch({"keywords": ["zqxwvjkp", "Broken", "Empty", "Product Ops"], "locations": ["Remote"]})

    assert [r["id"] for r in recs] == ["1"]
    assert source.empty_answers == [{"search": "'zqxwvjkp' in remote", "kind": base.SITE_NO_RESULTS},
                                    {"search": "'Broken' in remote", "kind": base.NO_JOB_LIST},
                                    {"search": "'Empty' in remote", "kind": base.EMPTY_DATA_LIST}]
    assert [s["search"] for s in source.searches_not_fetched] == ["'Broken' in remote"]


def test_a_job_with_no_text_in_the_list_is_saved_with_the_text_of_its_job_page(tmp_path, job_pages):
    """P621 (R13): the list's job data has no ad text; the job page's JSON-LD JobPosting has it: the job is saved
    with that text and the page's JobPosting in raw_data["job_page"]. A job whose list data has the text is saved
    with it, its job page not asked."""
    posting = {"@type": "JobPosting", "title": "Project Manager",
               "description": "<p><strong>AeroCloud</strong> builds software for airports. You lead our projects.</p>"}
    job_pages.html = f'<script type="application/ld+json">{json.dumps(posting)}</script>'
    source = WellfoundSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0}}))

    job = source.normalize({"id": "5245760", "slug": "project-manager", "title": "Project Manager"})
    assert job_pages.asked == ["https://wellfound.com/jobs/5245760-project-manager"]
    assert "builds software for airports. You lead our projects." in job["description"]
    assert job["raw_data"]["job_page"] == posting

    listed = source.normalize({"id": "2", "slug": "pm", "title": "PM", "description": "Lead the projects of our team."})
    assert job_pages.asked == ["https://wellfound.com/jobs/5245760-project-manager"]
    assert listed["description"] == "Lead the projects of our team."


def test_a_remote_job_whose_list_names_a_us_city_and_whose_job_page_names_the_united_states_is_dropped(
        tmp_path, job_pages):
    """P622 (R9, §3): the countries a remote hire may live in are the job page's JSON-LD applicantLocationRequirements,
    where the list's acceptedRemoteLocationNames may hold a city ("Charleston, South Carolina") or none ("Everywhere").
    A job whose page names only the United States is dropped for a profile in Spain; one whose page names Spain among
    other countries is kept, though its list names none; a job page naming none leaves the list's names."""
    def page(*countries):
        return ('<script type="application/ld+json">' + json.dumps(
            {"@type": "JobPosting", "description": "<p>Lead our projects.</p>", "jobLocationType": "TELECOMMUTE",
             "applicantLocationRequirements": [{"@type": "Country", "name": c} for c in countries]}) + "</script>")
    source = WellfoundSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0}}))
    profile = {"locations": ["Barcelona, Spain", "Remote"], "nearby_km": 30, "languages": ["en"]}

    job_pages.html = page("United States")
    us = source.normalize({"id": "5146740", "slug": "project-manager-construction", "title": "Project Manager",
                           "remote": True, "remoteConfig": {"kind": "REMOTE"},
                           "acceptedRemoteLocationNames": ["Charleston, South Carolina"]})
    job_pages.html = page("Portugal", "Poland", "Spain")
    europe = source.normalize({"id": "5245335", "slug": "freelance-project-manager", "title": "Project Manager",
                               "remote": True, "remoteConfig": {"kind": "REMOTE"}, "acceptedRemoteLocationNames": []})
    job_pages.html = page("Portugal", "Poland")
    abroad = source.normalize({"id": "3", "slug": "pm", "title": "Project Manager", "remote": True,
                               "remoteConfig": {"kind": "REMOTE"}, "acceptedRemoteLocationNames": []})
    job_pages.html = page()
    listed = source.normalize({"id": "4", "slug": "pm", "title": "Project Manager", "remote": True,
                               "remoteConfig": {"kind": "REMOTE"}, "acceptedRemoteLocationNames": ["United States"]})

    assert [us["location"], europe["location"], listed["location"]] == [
        "Remote: United States", "Remote: Portugal, Poland, Spain", "Remote: United States"]
    assert [source._matches_profile(job, profile) for job in (us, europe, abroad, listed)] == [False, True, False, False]


def test_a_job_at_a_clients_site_all_week_is_not_remote(tmp_path):
    """P641: the site's remote flag does not make remote a job whose ad says it is at a client's site five days a
    week; its location is its office."""
    source = WellfoundSource(with_settings({"cache_dir": str(tmp_path)}))
    job = source.normalize({"id": "5169896", "slug": "technical-project-manager", "title": "Technical Project Manager",
                            "remote": True, "locationNames": ["Pittsburgh, Pennsylvania"],
                            "description": "This position is located at our client site five days a week in Pittsburgh."})
    assert (job["remote"], job["location"]) == (False, "Pittsburgh, Pennsylvania")
