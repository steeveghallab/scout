import time
from datetime import date, timedelta

import pytest
import requests

from conftest import with_settings
import db
from discovery import base, dates
from discovery.sources.passive import adzuna
from discovery.sources.passive.adzuna import AdzunaSource


def _raw(title, city, description):
    return {"id": 1, "title": title, "location": {"display_name": city}, "description": description,
            "company": {"display_name": "Acme"}, "created": "2026-12-01T00:00:00Z"}


def test_work_mode_comes_from_the_ads_words(tmp_path):
    """V37.8: Adzuna has no remote field; before: the word "remote" anywhere made a job remote, a hybrid
    job and "remote support" too."""
    source = AdzunaSource(with_settings({"cache_dir": str(tmp_path)}))
    hybrid = source.normalize(_raw("Senior Jira Administrator", "Madrid",
                                   "Location: Madrid (hybrid) / Spain / Remote. Start date: ASAP."))
    bare = source.normalize(_raw("IT Support Analyst", "Madrid", "You provide remote support to our users."))
    full = source.normalize(_raw("Jira Administrator", "Berlin", "The position is 100% remote and long-term."))
    titled = source.normalize(_raw("Product Manager (Remote)", "España", "Join our team."))
    assert (hybrid["remote"], hybrid["location"], "hybrid" in hybrid["tags"], db.listing_values(hybrid)[1]) == (
        False, "Madrid (hybrid)", True, '["hybrid"]')
    assert (bare["remote"], db.listing_values(bare)[1]) == (False, '["unknown"]')
    assert (full["remote"], db.listing_values(full)[1]) == (True, '["remote"]')
    assert (titled["remote"], db.listing_values(titled)[1]) == (True, '["remote"]')


@pytest.mark.parametrize("title, city, description, kept", [
    ("Jira Administrator", "Remote – US only", "The position is 100% remote.", False),
    ("Jira Administrator", "Madrid", "Hybrid role: 2 days a week in our office.", False),
    ("Jira Administrator", "España", "The position is 100% remote.", True),
    ("Jira Administrator", "Remote – EU", "The position is 100% remote.", True),
    ("Jira Administrator", "Barcelona", "Join our team.", True),
])
def test_adzuna_jobs_are_kept_by_the_profiles_work_mode_and_country(tmp_path, title, city, description, kept):
    """P004: an Adzuna job is kept or dropped by the shared keep filter, from its work mode (work_mode) and its
    place: a remote job limited to other countries and a hybrid job outside the profile's places are dropped."""
    source = AdzunaSource(with_settings({"cache_dir": str(tmp_path)}))
    assert source._matches_profile(source.normalize(_raw(title, city, description)), SG) is kept


@pytest.mark.parametrize("title, area, description, kept", [
    ("Project Coordinator", ["US", "New York", "Albany County", "Ny State Campus"], "This is a fully remote opportunity.", False),
    ("Project Operations Coordinator", ["US", "New York", "Albany County", "Ny State Campus"], "Join our team.", False),
    ("Project Manager", ["España", "Comunidad de Madrid", "Madrid", "Madrid"], "The position is 100% remote.", True),
])
def test_the_country_adzuna_gives_a_job_is_read(tmp_path, title, area, description, kept):
    """P004: Adzuna's display_name has no country ("Ny State Campus, Albany County"): a US job, remote or on-site, was
    kept as a place not found. Its country (location.area[0]) is now written after its place."""
    source = AdzunaSource(with_settings({"cache_dir": str(tmp_path)}))
    raw = {**_raw(title, area[-1], description), "location": {"display_name": f"{area[-1]}, {area[-2]}", "area": area}}
    job = source.normalize(raw)
    assert job["location"] == f"{area[-1]}, {area[-2]}, {area[0]}"
    assert source._matches_profile(job, SG) is kept


def test_missing_remote_words_stop_the_run_with_their_name(tmp_path):
    config = with_settings({"cache_dir": str(tmp_path), "adzuna": {"app_id": "id", "app_key": "key"}, "sources": FACTS})
    del config["adzuna"]["remote_words"]
    source = AdzunaSource(config)
    source.keywords_today = dict.fromkeys(SG["keywords"])
    with pytest.raises(KeyError, match="remote_words"):
        source.fetch(SG)


FACTS = {"adzuna": {"countries": {"value": ["GB", "BE", "DE", "ES", "FR", "NL"]}}}
SG = {"keywords": ["Project Manager"], "languages": ["en"], "locations": ["Barcelona, Spain", "Remote"], "nearby_km": 25}


@pytest.mark.parametrize("profile, description, kept", [
    (SG, "This is a fully remote role. You must live in the US.", False),
    (SG, "Join our fully remote team.", True),
    ({**SG, "locations": ["Barcelona, Spain"]}, "Join our fully remote team.", False),
])
def test_the_town_adzuna_gives_a_remote_job_is_not_read(tmp_path, profile, description, kept):
    """P357: Adzuna gives a remote job a town of its edition's country, whatever the job's own limit ("Marketing
    Operations Project Manager (Remote, La Paz)", open to Latin America or South Africa: "Asturias"). A town near the
    profile's city kept a remote job limited to other countries, and a remote job for a profile without "Remote".
    Only its country is read, then its description's limits."""
    source = AdzunaSource(with_settings({"cache_dir": str(tmp_path)}))
    raw = {**_raw("Project Manager", "Barcelona", description),
           "location": {"display_name": "Barcelona, Cataluña", "area": ["España", "Cataluña", "Barcelona"]}}
    job = source.normalize(raw)
    assert job["location"] == "Barcelona, Cataluña, España"
    assert source._matches_profile(job, profile) is kept


def make(tmp_path):
    source = AdzunaSource(with_settings({"cache_dir": str(tmp_path), "sources": FACTS, "remote_countries": {"en": ["Belgium"]},
                                         "waits": {"pause_between_requests_seconds": 0},
                                         "adzuna": {"app_id": "id", "app_key": "key", "remote_words": {"es": ["remoto"], "en": ["remote"]},
                                                    "remote_countries": ["ES", "BE", "LU"]}}))
    source.keywords_today = dict.fromkeys(SG["keywords"])
    return source


def record(monkeypatch):
    """(country edition, parameters) of every request sent to the API, in order; each answers no job."""
    calls = []

    class Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"results": []}

    def fake_get(url, params=None, **kw):
        calls.append((url.split("/jobs/")[1].split("/")[0], {k: v for k, v in params.items() if k in ("what", "where", "distance")}))
        return Resp()

    monkeypatch.setattr(requests, "get", fake_get)
    return calls


def test_searches_come_from_the_profiles_places(tmp_path, monkeypatch):
    """P001: before, every keyword was searched over the whole of es, gb, fr, de and nl (adzuna.countries),
    never in the profile's city and never for remote jobs."""
    calls = record(monkeypatch)
    make(tmp_path).fetch({**SG, "languages": ["es", "en"]})
    assert calls == [("es", {"what": "Project Manager", "where": "Barcelona", "distance": 25}),
                     ("es", {"what": "Project Manager remoto"}), ("es", {"what": "Project Manager remote"}),
                     ("be", {"what": "Project Manager remoto"}), ("be", {"what": "Project Manager remote"})]


@pytest.mark.parametrize("languages, words", [(["es"], ["remoto"]), (["en", "es"], ["remote", "remoto"])])
def test_remote_is_searched_with_the_words_of_the_profiles_languages(tmp_path, monkeypatch, languages, words):
    """P532: before, every profile searched "remoto" and "remote", whatever its languages: a profile reading only
    Spanish also searched "remote", whose English ads the language filter dropped, each search an Adzuna call."""
    calls = record(monkeypatch)
    make(tmp_path).fetch({**SG, "languages": languages})
    assert [search["what"] for country, search in calls if country == "es" and "where" not in search] == [
        f"Project Manager {word}" for word in words]


def test_a_profile_without_remote_runs_no_remote_search(tmp_path, monkeypatch):
    calls = record(monkeypatch)
    make(tmp_path).fetch({**SG, "locations": ["Barcelona, Spain"]})
    assert calls == [("es", {"what": "Project Manager", "where": "Barcelona", "distance": 25})]


def test_a_country_without_an_adzuna_edition_is_printed_and_skipped(tmp_path, monkeypatch, capsys):
    calls = record(monkeypatch)
    source = make(tmp_path)
    source.config["remote_countries"] = {"en": ["Belgium", "Luxembourg"]}
    source.fetch(SG)
    assert "no Adzuna edition for LU" in capsys.readouterr().out
    assert {cc for cc, _ in calls} == {"es", "be"}


def test_a_failed_search_is_reported_without_the_key_and_not_cached(tmp_path, monkeypatch):
    """P005: before, a failed search printed a WARN with the app_id and app_key in its URL, the run went on
    and the jobs of the other searches were cached as the day's complete answer."""
    calls = []

    class Resp:
        def __init__(self, url, status):
            self.url, self.status_code = url, status

        def raise_for_status(self):
            if self.status_code >= 400:
                raise requests.HTTPError(f"{self.status_code} Server Error: Service Temporarily Unavailable for url: {self.url}")

        def json(self):
            return {"results": [{"id": len(calls), "title": "PM"}]}

    def fake_get(url, params=None, **kw):
        calls.append(params["what"])
        full = url + "?" + "&".join(f"{k}={v}" for k, v in params.items())
        return Resp(full, 503 if len(calls) == 1 else 200)

    monkeypatch.setattr(requests, "get", fake_get)
    source = make(tmp_path)
    records = source.fetch({**SG, "languages": ["es", "en"]})
    assert len(calls) == 5 and len(records) == 4                     # the other searches still ran
    assert [s["search"] for s in source.searches_not_fetched] == ["'Project Manager' in Barcelona (es)"]
    reason = source.searches_not_fetched[0]["reason"]
    assert "503" in reason and "app_id=<hidden>&app_key=<hidden>&" in reason
    assert source._load_cache() is None


def pages(monkeypatch, sizes):
    """Each call answers the next page of `sizes` jobs, every job new; returns the pages asked."""
    asked = []

    class Resp:
        def __init__(self, n):
            self.n = n

        def raise_for_status(self):
            pass

        def json(self):
            return {"results": [{"id": f"{len(asked)}-{i}", "title": "PM"} for i in range(self.n)]}

    def fake_get(url, params=None, **kw):
        asked.append(int(url.rsplit("/", 1)[1]))
        return Resp(sizes[len(asked) - 1])

    monkeypatch.setattr(requests, "get", fake_get)
    return asked


def test_a_search_stops_at_the_page_limit_and_says_so(tmp_path, monkeypatch, capsys):
    """P002: before, every search stopped after 2 full pages (fixed in the code) and printed nothing."""
    asked = pages(monkeypatch, [50, 50, 50, 50])
    source = make(tmp_path)
    source.config["adzuna"]["max_pages"] = 3
    records = source.fetch({**SG, "locations": ["Barcelona, Spain"]})
    assert asked == [1, 2, 3] and len(records) == 150
    assert source.page_limit_reached
    assert "stopped at the page limit (adzuna.max_pages=3)" in capsys.readouterr().out


def test_a_search_stops_on_an_empty_page_without_a_warning(tmp_path, monkeypatch, capsys):
    asked = pages(monkeypatch, [50, 0, 50])
    source = make(tmp_path)
    source.config["adzuna"]["max_pages"] = 3
    records = source.fetch({**SG, "locations": ["Barcelona, Spain"]})
    assert asked == [1, 2] and len(records) == 50
    assert not source.page_limit_reached and "page limit" not in capsys.readouterr().out


class Clock:
    """time.monotonic that a fake request or a wait moves forward; `sleeps`: each wait."""

    def __init__(self, monkeypatch):
        self.now, self.sleeps = 1000.0, []
        monkeypatch.setattr(time, "monotonic", lambda: self.now)
        monkeypatch.setattr(time, "sleep", self.sleep)

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


def test_a_search_over_its_time_limit_is_stopped_and_the_next_one_runs(tmp_path, monkeypatch, capsys):
    """P377: before, nothing checked a search's time: a search that hung was never stopped."""
    clock = Clock(monkeypatch)
    timeouts = []

    class Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"results": [{"id": f"{len(timeouts)}-{i}", "title": "PM"} for i in range(50)]}

    def fake_get(url, params=None, timeout=None, **kw):
        timeouts.append(timeout)
        clock.now += 50 if "/es/" in url and params["what"] == "Project Manager remoto" else 1   # each page: 50 s
        return Resp()

    monkeypatch.setattr(requests, "get", fake_get)
    source = make(tmp_path)
    source.config["limits"]["stop_search_after_seconds"] = 60
    source.config["waits"]["api_seconds"] = 100
    source.config["adzuna"]["max_pages"] = 3
    source.timeout_api = 100
    records = source.fetch({**SG, "languages": ["es", "en"]})
    assert "search 'Project Manager remoto' in the whole country (es) stopped after 60s" in capsys.readouterr().out
    assert [s["search"] for s in source.searches_not_fetched] == ["'Project Manager remoto' in the whole country (es)"]
    assert len(timeouts) == 3 + 2 + 3 + 3 + 3 and len(records) == 4 * 150 + 100   # its 3rd page never asked
    assert timeouts[4] == 10                         # cut from the request's own 100 s to the search's 10 s left
    assert source.fetch_completed is False and source._load_cache() is None


def test_adzuna_waits_between_two_calls(tmp_path, monkeypatch):
    """P006: before, the calls ran back to back, nothing kept them under Adzuna's 25/minute."""
    clock = Clock(monkeypatch)
    pages(monkeypatch, [50, 50, 0])
    source = make(tmp_path)
    source.config["sources"] = {"adzuna": {**FACTS["adzuna"], "wait_seconds": 2.4}}
    source.config["adzuna"]["max_pages"] = 3
    source.fetch({**SG, "locations": ["Barcelona, Spain"]})
    assert clock.sleeps == pytest.approx([2.4, 2.4])


def test_keywords_rotate_under_the_daily_budget():
    """L1: before, only the first 5 keywords were ever searched, whatever the calls left in Adzuna's quota.
    A keyword costs 6 calls here (Barcelona, "remoto" and "remote" in Spain only, 2 pages each)."""
    config = with_settings({"sources": FACTS, "remote_countries": {"en": ["Belgium"]},
                            "adzuna": {"remote_words": {"es": ["remoto"], "en": ["remote"]}, "remote_countries": ["ES"], "daily_calls": 80}})
    profile = {**SG, "keywords": ["a", "b", "c", "d", "e"], "languages": ["es", "en"], "adzuna_daily_calls": 12}
    assert adzuna.keyword_calls(profile, config) == 6
    searched: dict[str, str] = {}
    days = []
    for day in ("2026-12-01", "2026-12-02", "2026-12-03"):
        picked = adzuna.keywords_to_search(profile, config, searched, 0, day)
        days.append(picked)
        searched.update(dict.fromkeys(picked, day))
    assert days == [["a", "b"], ["c", "d"], ["e", "a"]]
    # a rerun the same day: the profile's share is used
    assert adzuna.keywords_to_search(profile, config, searched, 0, "2026-12-03") == []
    # every profile's calls of the day count against adzuna.daily_calls
    assert adzuna.keywords_to_search(profile, config, searched, 74, "2026-12-04") == ["b"]
    # a profile with no share runs no search
    assert adzuna.keywords_to_search({**SG, "keywords": ["a"]}, config, {}, 0, "2026-12-04") == []


def test_each_keyword_asks_for_jobs_since_its_last_search(tmp_path, monkeypatch, capsys):
    """P003: before, no search sent max_days_old: every run read each keyword's newest jobs again, whatever
    their date."""
    asked = []

    class Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"results": []}

    monkeypatch.setattr(requests, "get", lambda url, params=None, **kw: asked.append(
        (params["what"], params.get("max_days_old"))) or Resp())
    source = make(tmp_path)
    three_days_ago = (date.today() - timedelta(days=3)).isoformat()
    source.keywords_today = {"Jira": three_days_ago, "Product Ops": None}
    source.fetch({**SG, "locations": ["Barcelona, Spain"]})
    assert asked == [("Jira", 4), ("Product Ops", 31)]   # the day last searched included; never searched: 30 days back
    out = capsys.readouterr().out
    assert f"'Jira': jobs from {three_days_ago} (last searched)" in out
    assert "'Product Ops': jobs from" in out and "(first run: 30 days back)" in out


def test_the_date_comes_from_the_shared_date_reader(tmp_path, monkeypatch):
    """P007: before, Adzuna cut the first 10 characters of `created` itself instead of using date_value."""
    read = []
    monkeypatch.setattr(adzuna, "date_value", lambda value: read.append(value) or dates.date_value(value))
    job = AdzunaSource(with_settings({"cache_dir": str(tmp_path)})).normalize(_raw("Jira Administrator", "Madrid", ""))
    assert (read, job["date_posted"]) == (["2026-12-01T00:00:00Z"], "2026-12-01")


def test_an_answer_with_no_job_says_which_kind_it_was(tmp_path, monkeypatch, capsys):
    """P556 (R10, S54): a search whose first page holds an empty job list (the site's answer to "zqxwvjkp":
    {"count": 0, "results": []}) is named an empty data list; an answer with no job list is named so and listed
    as not fetched; an answer with jobs is named nothing."""
    answers = {"zqxwvjkp": {"count": 0, "results": [], "__CLASS__": "Adzuna::API::Response::JobSearchResults"},
               "nolist": {"count": 0}}

    class Resp:
        def __init__(self, answer):
            self.answer = answer

        def raise_for_status(self):
            pass

        def json(self):
            return self.answer

    monkeypatch.setattr(requests, "get", lambda url, params=None, **kw: Resp(
        answers.get(params["what"], {"count": 1, "results": [{"id": 1, "title": "Scrum"}]})))
    source = make(tmp_path)
    source.keywords_today = dict.fromkeys(["zqxwvjkp", "nolist", "scrum"])
    records = source.fetch({**SG, "locations": ["Barcelona, Spain"]})

    assert [r["id"] for r in records] == [1]
    assert source.empty_answers == [
        {"search": "'zqxwvjkp' in Barcelona (es)", "kind": base.EMPTY_DATA_LIST},
        {"search": "'nolist' in Barcelona (es)", "kind": base.NO_JOB_LIST}]
    assert [(s["search"], s["reason"]) for s in source.searches_not_fetched] == [
        ("'nolist' in Barcelona (es)", f"error: {base.NO_JOB_LIST}")]
    assert "'zqxwvjkp' in Barcelona (es): no job, empty data list" in capsys.readouterr().out
