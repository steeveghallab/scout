import pandas as pd
import pytest

import jobspy

from conftest import with_settings
from storage import db
from discovery.sources.passive.indeed_es import IndeedEsSource

PROFILE = {"keywords": ["administrativa", "recursos humanos", "auxiliar administrativo"],
           "locations": ["Barcelona, Spain", "Remote"]}


def config(tmp_path, countries=("ES",)):
    # A first run of one day back: one piece per search (whole_list_hours)
    return {"cache_dir": str(tmp_path), "first_run": {"days_back": 1}, "sources": {"indeed_es": {"countries": {"value": list(countries)},
                                                                  "whole_list_results": {"value": 500},
                                                                  "whole_list_hours": {"value": 72}}}}


def fake_jobspy(monkeypatch):
    calls = []

    def scrape_jobs(**kw):
        calls.append(kw)
        return pd.DataFrame()

    monkeypatch.setattr(jobspy, "scrape_jobs", scrape_jobs)
    return calls


def test_one_search_per_profile_keyword(tmp_path, monkeypatch):
    """P092: every keyword of the profile is searched, in each place (city, then all of Spain for remote)."""
    calls = fake_jobspy(monkeypatch)
    IndeedEsSource(with_settings(config(tmp_path))).fetch(PROFILE)
    assert [(c["search_term"], c["location"]) for c in calls] == [
        ('"administrativa"', "Barcelona"), ('"administrativa"', None),
        ('"recursos humanos"', "Barcelona"), ('"recursos humanos"', None),
        ('"auxiliar administrativo"', "Barcelona"), ('"auxiliar administrativo"', None)]


def test_no_keywords_no_search(tmp_path, monkeypatch):
    """P092: no search term written in the code; a profile with no keywords searches nothing."""
    calls = fake_jobspy(monkeypatch)
    assert IndeedEsSource(with_settings(config(tmp_path))).fetch({**PROFILE, "keywords": []}) == []
    assert calls == []


def test_places_from_profile(tmp_path, monkeypatch):
    """P093: the profile's cities are searched, and all of the country only when it takes remote jobs."""
    calls = fake_jobspy(monkeypatch)
    IndeedEsSource(with_settings(config(tmp_path))).fetch({"keywords": ["secretaria"], "locations": ["Madrid, Spain", "Sevilla, Spain"]})
    assert [c["location"] for c in calls] == ["Madrid", "Sevilla"]   # P328: the city alone


def test_indeed_country_from_sources_yaml(tmp_path, monkeypatch):
    """P093: the Indeed country site is the one config/sources.yaml gives, none written in the code."""
    calls = fake_jobspy(monkeypatch)
    IndeedEsSource(with_settings(config(tmp_path, ["PT"]))).fetch(PROFILE)
    assert {c["country_indeed"] for c in calls} == {"portugal"}


def test_no_country_no_search(tmp_path, monkeypatch):
    """P093: without exactly one country in config/sources.yaml, nothing is searched and the run says why."""
    calls = fake_jobspy(monkeypatch)
    source = IndeedEsSource(with_settings(config(tmp_path, [])))
    assert source.fetch(PROFILE) == []
    assert calls == []
    assert source.not_run_reason.startswith("country missing:")


def test_a_missing_countries_stops_the_run_with_its_name(tmp_path, monkeypatch):
    fake_jobspy(monkeypatch)
    source = IndeedEsSource(with_settings({"cache_dir": str(tmp_path), "sources": {"indeed_es": {}}}))
    with pytest.raises(KeyError, match="countries"):
        source.fetch(PROFILE)


def test_page_limit_reported(tmp_path, monkeypatch):
    """P312: a search that fills every page up to limits.max_pages_per_source is reported (more jobs
    may exist); a search Indeed ends before the limit is not."""
    def scrape_jobs(**kw):
        n = kw["results_wanted"] if kw["location"] is None else 3
        return pd.DataFrame({"id": [f"{kw['location']}-{i}" for i in range(n)]})

    monkeypatch.setattr(jobspy, "scrape_jobs", scrape_jobs)
    limits = {"limits": {"max_pages_per_source": 2}}
    city_only = IndeedEsSource(with_settings({**config(tmp_path / "city"), **limits}))
    city_only.fetch({"keywords": ["secretaria"], "locations": ["Madrid, Spain"]})
    assert not city_only.page_limit_reached
    with_remote = IndeedEsSource(with_settings({**config(tmp_path / "remote"), **limits}))
    with_remote.fetch({"keywords": ["secretaria"], "locations": ["Madrid, Spain", "Remote"]})
    assert with_remote.page_limit_reached


def test_docstring_no_false_remote_filter_claims():
    """P448: Indeed's remote filter applies the keyword and hours_old (checked live, P313); the
    docstring does not say otherwise."""
    import discovery.sources.passive.indeed_es as plugin
    doc = " ".join(plugin.__doc__.split())
    assert "remote filter ignores the keyword" not in doc
    assert "cannot combine" not in doc


def test_date_posted_is_indeed_latest_date(tmp_path, monkeypatch):
    """P447: a job put online again is saved with Indeed's latest date (`dateOnIndeed`, the date its
    job page shows), not its first publication date (`datePublished`)."""
    import jobspy.indeed

    job = {"key": "9bf430385d1418b5", "title": "Auxiliar administrativo", "sourceEmployerName": "Acme",
           "datePublished": 1777629600000, "dateOnIndeed": 1791959496184,   # 2026-05-01, 2026-10-14
           "description": {"html": "<p>Tareas administrativas.</p>"},
           "location": {"countryCode": "ES", "city": "Terrassa", "admin1Code": "CT",
                        "formatted": {"short": "Terrassa", "long": "Terrassa, Barcelona"}},
           "compensation": {"baseSalary": None, "estimated": None, "currencyCode": None},
           "attributes": [], "employer": None, "recruit": {"viewJobUrl": "https://es.indeed.com/viewjob?jk=9bf430385d1418b5"}}

    class Answer:
        status_code = 200

        def json(self):
            return {"data": {"jobSearch": {"pageInfo": {"nextCursor": None}, "results": [{"job": job}]}}}

    class Session:
        def post(self, *args, **kwargs):
            return Answer()

    monkeypatch.setattr(jobspy.indeed, "create_session", lambda *a, **kw: Session())
    source = IndeedEsSource(with_settings({**config(tmp_path), "limits": {"max_pages_per_source": 1}}))
    raw = source.fetch({"keywords": ["auxiliar administrativo"], "locations": ["Remote"]})
    assert [source.normalize(r)["date_posted"] for r in raw] == ["2026-10-14"]


def test_the_city_is_searched_without_its_country(tmp_path, monkeypatch):
    """P328: "Madrid, Spain" is searched as "Madrid"."""
    calls = fake_jobspy(monkeypatch)
    IndeedEsSource(with_settings(config(tmp_path))).fetch({"keywords": ["secretaria"], "locations": ["Madrid, Spain"]})
    assert [c["location"] for c in calls] == ["Madrid"]


def test_the_remote_search_also_runs_on_each_remote_country_site(tmp_path, monkeypatch):
    """P446: the search with no place also runs on the Indeed site of each of the profile's
    `remote_countries`; the city search stays on the country of config/sources.yaml."""
    calls = fake_jobspy(monkeypatch)
    cfg = {**config(tmp_path), "remote_countries": {"en": ["Belgium", "United Kingdom"]}}
    IndeedEsSource(with_settings(cfg)).fetch({"keywords": ["scrum master"], "locations": ["Barcelona, Spain", "Remote"],
                                              "languages": ["en", "es"]})
    assert [(c["location"], c["country_indeed"]) for c in calls] == [
        ("Barcelona", "spain"), (None, "spain"), (None, "belgium"), (None, "uk")]
    calls.clear()
    IndeedEsSource(with_settings({**cfg, "cache_dir": str(tmp_path / "es")})).fetch(
        {"keywords": ["scrum master"], "locations": ["Barcelona, Spain", "Remote"], "languages": ["es"]})
    assert [(c["location"], c["country_indeed"]) for c in calls] == [("Barcelona", "spain"), (None, "spain")]


def test_a_remote_country_without_an_indeed_site_is_reported_not_fetched(tmp_path, monkeypatch, capsys):
    """P446: a country of `remote_countries` with no Indeed site in JobSpy is warned about and listed as
    not fetched; the other searches run."""
    calls = fake_jobspy(monkeypatch)
    cfg = {**config(tmp_path), "remote_countries": {"en": ["Iceland"]}}
    source = IndeedEsSource(with_settings(cfg))
    source.fetch({"keywords": ["scrum master"], "locations": ["Remote"], "languages": ["en"]})
    assert [(c["location"], c["country_indeed"]) for c in calls] == [(None, "spain")]
    assert "no Indeed site for IS" in capsys.readouterr().out
    assert [s["search"] for s in source.searches_not_fetched] == ["remote jobs in IS"]


def test_only_a_job_of_indeed_spain_starts_as_spanish(tmp_path):
    """P496: `posting_language` "es" only for a job of Indeed Spain (the Indeed site of config/sources.yaml
    countries); None for a job of another Indeed site, so run() keeps the language it detects, or none."""
    source = IndeedEsSource(with_settings(config(tmp_path)))
    job = {"title": "Project Manager", "location": "Sint-Martens-Latem, VOV, Belgium", "description": "Projecten."}
    assert source.normalize({**job, "job_url": "https://es.indeed.com/viewjob?jk=1"})["posting_language"] == "es"
    assert source.normalize({**job, "job_url": "https://be.indeed.com/viewjob?jk=2"})["posting_language"] is None


def test_a_job_with_no_place_gets_the_country_of_its_indeed_site(tmp_path):
    """P501: a job Indeed gives no place is placed in the country of the Indeed site it was found on, as
    JobSpy writes that country; not in Spain."""
    source = IndeedEsSource(with_settings(config(tmp_path)))
    job = {"title": "Project Manager", "location": None, "description": "Projecten."}
    places = [source.normalize({**job, "job_url": f"https://{host}.indeed.com/viewjob?jk=1"})["location"]
              for host in ("es", "be", "uk", "www")]
    assert places == ["Spain", "Belgium", "UK", "USA"]


def test_no_total_cap_on_results(tmp_path, monkeypatch):
    """P094: each search asks JobSpy for every page up to limits.max_pages_per_source, at JobSpy's own
    Indeed page size; no total is shared across the searches, every job they return is kept."""
    import jobspy.indeed

    def scrape_jobs(**kw):
        return pd.DataFrame({"id": [f"{kw['search_term']}-{kw['location']}-{i}" for i in range(kw["results_wanted"])]})

    monkeypatch.setattr(jobspy, "scrape_jobs", scrape_jobs)
    monkeypatch.setattr(jobspy.indeed, "jobs_per_page", 7)
    source = IndeedEsSource(with_settings({**config(tmp_path), "limits": {"max_pages_per_source": 2}}))
    jobs = source.fetch({"keywords": ["secretaria", "recepcionista"], "locations": ["Madrid, Spain", "Remote"]})
    assert len(jobs) == 2 * 2 * 2 * 7


def test_the_search_asks_for_jobs_since_the_last_complete_run(tmp_path, monkeypatch):
    """P095: every search asks Indeed for the jobs since the profile's last complete run, that day
    included (days_since, in hours); a first run asks first_run.days_back days back. No fixed window."""
    from datetime import date, timedelta

    calls = fake_jobspy(monkeypatch)
    source = IndeedEsSource(with_settings({**config(tmp_path / "since"), "first_run": {"days_back": 30}}))
    source.since_date = date.today() - timedelta(days=4)
    source.fetch(PROFILE)
    assert max(c["hours_old"] for c in calls) == 5 * 24
    calls.clear()
    IndeedEsSource(with_settings({**config(tmp_path / "first"), "first_run": {"days_back": 30}})).fetch(PROFILE)
    assert max(c["hours_old"] for c in calls) == 31 * 24


def test_the_fetch_is_complete_only_when_every_search_ran(tmp_path, monkeypatch):
    """P095: the fetch is marked complete (the last-run date moves to today) only when every search ran
    to its end: not after a JobSpy error, nor an Indeed error JobSpy only logs, nor at the page limit."""
    def answer(fail=None, full=False, logged=False):
        def scrape_jobs(**kw):
            if fail is not None and kw["location"] == fail:
                raise RuntimeError("Indeed answered 403")
            if logged:
                jobspy.Indeed.failure = "Indeed answered 429 with no job list"   # JobSpy only logs it
            n = kw["results_wanted"] if full else 3
            return pd.DataFrame({"id": [f"{kw['search_term']}-{kw['location']}-{i}" for i in range(n)]})
        return scrape_jobs

    limits = {"limits": {"max_pages_per_source": 1}}
    for name, scrape_jobs, complete in [("all", answer(), True), ("error", answer(fail="Barcelona"), False),
                                        ("limit", answer(full=True), False), ("logged", answer(logged=True), False)]:
        monkeypatch.setattr(jobspy, "scrape_jobs", scrape_jobs)
        source = IndeedEsSource(with_settings({**config(tmp_path / name), **limits}))
        source.fetch(PROFILE)
        assert source.fetch_completed is complete, name


def test_a_window_indeed_does_not_send_whole_is_asked_in_halves(tmp_path, monkeypatch):
    """P095: a piece of the window for which Indeed sends `whole_list_results` results or more is asked
    again in two halves (start to middle, middle to end, in hours back), until each half is smaller; the
    jobs of every piece are kept; the fetch is complete."""
    def scrape_jobs(**kw):
        start, end = kw["hours_old"], jobspy.Indeed.end
        jobspy.Indeed.results = 10 * (start - end)   # 10 results an hour
        return pd.DataFrame({"id": [f"{start}-{end}"]})

    monkeypatch.setattr(jobspy, "scrape_jobs", scrape_jobs)
    cfg = with_settings({**config(tmp_path), "first_run": {"days_back": 1}})   # 2 days: 48 hours
    cfg["sources"]["indeed_es"]["whole_list_results"]["value"] = 150
    source = IndeedEsSource(cfg)
    jobs = source.fetch({"keywords": ["secretaria"], "locations": ["Madrid, Spain"]})
    assert sorted(j["id"] for j in jobs) == sorted(["48-0", "48-24", "24-0", "48-36", "36-24", "24-12", "12-0"])
    assert source.fetch_completed


def test_indeed_is_asked_newest_first_for_the_hours_of_the_piece():
    """P095: the request JobSpy builds for Indeed is changed to newest first (`sort: DATE`) with the
    piece's end (`end: "<N>h"`); fails when JobSpy's own request text changes."""
    import jobspy
    from jobspy.model import Country, ScraperInput
    from discovery.sources.passive.indeed_es import _newest_first

    scraper_class = _newest_first(jobspy.Indeed, None)   # no request sent: no source needed
    scraper = scraper_class()
    scraper.scraper_input = ScraperInput(search_term='"secretaria"', country=Country.SPAIN, hours_old=744)
    scraper_class.end = 336
    filters = scraper._build_filters()
    assert 'start: "744h", end: "336h"' in filters
    assert "sort: DATE" in scraper._build_query(filters, None)
    scraper_class.end = 0
    assert "end:" not in scraper._build_filters()

    class ChangedJobSpy(jobspy.Indeed):
        def _build_query(self, filters, cursor):
            return "sort: SOMETHING_ELSE"

    changed = _newest_first(ChangedJobSpy, None)
    with pytest.raises(RuntimeError):
        changed()._build_query("", None)
    assert "sort: RELEVANCE" in changed.failure   # JobSpy only logs the error: the fetch sees it here


def test_the_window_is_asked_in_pieces_of_whole_list_hours(tmp_path, monkeypatch):
    """P095: Indeed leaves jobs out of a list of a window longer than `whole_list_hours`, so the window
    is asked in pieces of at most that many hours, the oldest one shorter."""
    calls = fake_jobspy(monkeypatch)
    source = IndeedEsSource(with_settings({**config(tmp_path), "first_run": {"days_back": 6}}))   # 7 days: 168 hours
    source.fetch({"keywords": ["secretaria"], "locations": ["Madrid, Spain"]})
    assert sorted(c["hours_old"] for c in calls) == [72, 144, 168]


def test_remote_is_indeeds_own_flag(tmp_path):
    """P096: the site's remote flag is Indeed's own (JobSpy's is_remote), not a word list on the place;
    the ad's words then decide by the shared work_mode."""
    source = IndeedEsSource(with_settings(config(tmp_path)))
    job = {"title": "Product Owner", "location": "En remoto, Spain", "description": "Producto digital.",
           "job_url": "https://es.indeed.com/viewjob?jk=1"}
    not_flagged, flagged = source.normalize({**job, "is_remote": False}), source.normalize({**job, "is_remote": True})
    hybrid = source.normalize({**job, "is_remote": True, "description": "Modelo híbrido: 2 días en oficina."})
    assert (not_flagged["remote"], not_flagged["tags"]) == (False, [])
    assert (flagged["remote"], flagged["tags"]) == (True, ["remote", "loose_remote"])
    assert (hybrid["remote"], hybrid["tags"], hybrid["location"]) == (False, ["hybrid", "loose_remote"], "En remoto, Spain (hybrid)")


def _indeed_answers(monkeypatch, pages_of, sent):
    """JobSpy's real Indeed scraper over a fake connection: `pages_of(query)` gives the job keys of the
    page asked and whether another page follows; the monotonic time and query of each request go to `sent`."""
    import time
    import jobspy.indeed

    def job(key):
        return {"key": key, "title": "Scrum Master", "sourceEmployerName": "Acme", "datePublished": 1791959496184,
                "dateOnIndeed": 1791959496184, "description": {"html": "<p>Scrum.</p>"},
                "location": {"countryCode": "ES", "city": "Barcelona", "admin1Code": "CT",
                             "formatted": {"short": "Barcelona", "long": "Barcelona"}},
                "compensation": {"baseSalary": None, "estimated": None, "currencyCode": None},
                "attributes": [], "employer": None, "recruit": {"viewJobUrl": f"https://es.indeed.com/viewjob?jk={key}"}}

    class Answer:
        status_code = 200

        def __init__(self, keys, more):
            self.keys, self.more = keys, more

        def json(self):
            return {"data": {"jobSearch": {"pageInfo": {"nextCursor": "next" if self.more else None},
                                           "results": [{"job": job(k)} for k in self.keys]}}}

    class Session:
        def post(self, *args, json=None, **kwargs):
            sent.append((time.monotonic(), json["query"]))
            return Answer(*pages_of(json["query"]))

    monkeypatch.setattr(jobspy.indeed, "create_session", lambda *a, **kw: Session())


def test_a_search_over_its_time_limit_is_stopped_and_the_next_runs(tmp_path, monkeypatch, capsys):
    """P394: a search (one keyword in one place) still running after limits.stop_search_after_seconds is
    stopped at its next Indeed page, printed and listed as not fetched; the next search runs and keeps its
    jobs, and the fetch is not complete."""
    import time

    sent = []

    def pages_of(query):
        if "Agile Coach" in query:   # a list of 5 pages, each slower than the time limit
            time.sleep(0.2)
            return [f"agile{len(sent)}"], sum("Agile Coach" in q for _, q in sent) < 5
        return ["scrum1"], False

    _indeed_answers(monkeypatch, pages_of, sent)
    source = IndeedEsSource(with_settings({**config(tmp_path), "limits": {"max_pages_per_source": 50,
                                                                          "stop_search_after_seconds": 0.1},
                                           "waits": {"pause_between_requests_seconds": 0}}))
    raw = source.fetch({"keywords": ["Agile Coach", "Scrum Master"], "locations": ["Remote"]})
    assert [r["id"] for r in raw] == ["in-scrum1"]
    assert sum("Agile Coach" in q for _, q in sent) == 1
    assert [s["search"] for s in source.searches_not_fetched] == ["'Agile Coach' in all of spain"]
    assert "time limit" in source.searches_not_fetched[0]["reason"]
    assert "search 'Agile Coach' in all of spain stopped" in capsys.readouterr().out
    assert source.fetch_completed is False


def test_each_indeed_page_waits_for_the_site(tmp_path, monkeypatch):
    """P097: two requests to Indeed are at least the site's wait apart (waits.pause_between_requests_seconds,
    indeed_es has no wait_seconds), counted from the end of the previous one."""
    sent = []
    _indeed_answers(monkeypatch, lambda query: ([f"job{len(sent)}"], len(sent) < 2), sent)
    source = IndeedEsSource(with_settings({**config(tmp_path), "limits": {"max_pages_per_source": 50},
                                           "waits": {"pause_between_requests_seconds": 0.3}}))
    source.fetch({"keywords": ["Scrum Master"], "locations": ["Remote"]})
    assert len(sent) == 2
    assert sent[1][0] - sent[0][0] >= 0.3


def test_the_date_comes_from_the_shared_date_value(tmp_path, monkeypatch):
    """P098: date_posted is dates.date_value of JobSpy's date, not the plugin's own copy."""
    from datetime import date
    from discovery.sources.passive import indeed_es

    seen = []
    monkeypatch.setattr(indeed_es, "date_value", lambda v: seen.append(v) or "2026-10-20")
    source = IndeedEsSource(with_settings(config(tmp_path)))
    job = source.normalize({"title": "Administrativa", "description": "Tareas.", "date_posted": date(2026, 10, 20),
                            "job_url": "https://es.indeed.com/viewjob?jk=1"})
    assert seen == [date(2026, 10, 20)]
    assert job["date_posted"] == "2026-10-20"
    assert not hasattr(indeed_es, "_parse_date")


def test_a_pay_that_is_not_yearly_is_a_tag(tmp_path):
    """P511: the shared _salary_by_period sorts JobSpy's pay: a yearly pay in the salary fields, any other
    period as a tag ("EUR 1200–1400 per month"), not turned into a yearly amount."""
    from discovery.sources.passive import indeed_es

    source = IndeedEsSource(with_settings(config(tmp_path)))

    def pay(interval, low, high):
        job = source.normalize({"title": "Administrativa", "description": "Tareas.", "min_amount": low, "max_amount": high,
                                "currency": "EUR", "interval": interval, "job_url": "https://es.indeed.com/viewjob?jk=1"})
        return job["salary_min"], job["salary_max"], job["salary_currency"], job["tags"]

    assert pay("yearly", 24000, 28000) == (24000, 28000, "EUR", [])
    assert pay("monthly", 1200, 1400) == (None, None, None, ["EUR 1200–1400 per month"])
    assert pay("hourly", 10.5, 10.5) == (None, None, None, ["EUR 10.5 per hour"])
    assert pay("daily", 80, 100) == (None, None, None, ["EUR 80–100 per day"])
    assert pay(None, None, None) == (None, None, None, [])
    assert not hasattr(indeed_es, "_annualize")


def test_a_loose_remote_flag_is_tagged(tmp_path):
    """V37.3: Indeed's "Teletrabajo" attribute is loose (checked live: part-time, optional and 1-day-a-week
    telework carry it); the ad's words still decide."""
    source = IndeedEsSource(with_settings(config(tmp_path)))
    job = {"title": "Administrativo/a", "location": "Madrid, MD, Spain", "job_url": "https://es.indeed.com/viewjob?jk=1",
           "is_remote": True}
    loose = source.normalize({**job, "description": "Teletrabajo opcional."})
    worded = source.normalize({**job, "description": "Teletrabajo 100%."})
    assert (loose["remote"], "loose_remote" in loose["tags"], db.listing_values(loose)[1]) == (True, True, '["unknown"]')
    assert db.listing_values(worded)[1] == '["remote"]'


def test_a_search_with_no_job_says_why(tmp_path, monkeypatch):
    """P572: a search whose Indeed answers hold no job says which kind it was: an empty job list
    ({"data":{"jobSearch":{"results":[]}}}, Indeed's answer to a search with no match) is an empty data
    list; an answer that is no data (a web page) or data with no job list is a page with no job list,
    its search not fetched. A search with jobs says nothing."""
    import jobspy.indeed

    _indeed_answers(monkeypatch, lambda query: (["scrum1"], False), [])
    with_jobs = jobspy.indeed.create_session().post

    class Answer:
        def __init__(self, status, body):
            self.status_code, self.body = status, body
            self.text = body if isinstance(body, str) else str(body)

        def json(self):
            if isinstance(self.body, str):
                raise ValueError("no JSON")
            return self.body

    class Session:
        def post(self, *args, json=None, **kwargs):
            query = json["query"]
            if "Nada" in query:
                return Answer(200, {"data": {"jobSearch": {"pageInfo": {"nextCursor": None}, "results": []}}})
            if "Bloqueo" in query:
                return Answer(403, "<html><title>Security Check</title></html>")
            if "Roto" in query:
                return Answer(200, {"data": None, "errors": [{"message": "bad query"}]})
            return with_jobs(*args, json=json, **kwargs)

    monkeypatch.setattr(jobspy.indeed, "create_session", lambda *a, **kw: Session())
    source = IndeedEsSource(with_settings({**config(tmp_path), "limits": {"max_pages_per_source": 1},
                                           "waits": {"pause_between_requests_seconds": 0}}))
    raw = source.fetch({"keywords": ["Nada", "Bloqueo", "Roto", "Scrum Master"], "locations": ["Remote"]})
    assert [r["id"] for r in raw] == ["in-scrum1"]
    assert source.empty_answers == [{"search": "'Nada' in all of spain", "kind": "empty data list"},
                                    {"search": "'Bloqueo' in all of spain", "kind": "page with no job list"},
                                    {"search": "'Roto' in all of spain", "kind": "page with no job list"}]
    assert [s["search"] for s in source.searches_not_fetched] == ["'Bloqueo' in all of spain", "'Roto' in all of spain"]


def test_the_search_with_no_place_keeps_only_remote_jobs(tmp_path, monkeypatch):
    """P639: the search with no place (all of Spain) is there for remote jobs: an on-site job only it found is
    dropped, whatever its place says ("Spain", a region code); an on-site job a city search also found is kept."""
    ad = "Buscamos una persona para tareas administrativas en nuestra oficina."
    jobs = {"near": {"title": "Administrativo/a", "location": "Sabadell, CT, Spain", "description": ad},
            "far": {"title": "Auxiliar administrativo", "location": "Spain", "description": ad},
            "remote": {"title": "Administrativo/a", "location": "Spain", "description": "Trabajo 100% remoto. " + ad}}
    found = {"Barcelona": ["near"], None: ["near", "far", "remote"]}

    def scrape_jobs(**kw):
        return pd.DataFrame([{**jobs[k], "job_url": f"https://es.indeed.com/viewjob?jk={k}", "is_remote": False}
                             for k in found[kw["location"]]])

    monkeypatch.setattr(jobspy, "scrape_jobs", scrape_jobs)
    source = IndeedEsSource(with_settings(config(tmp_path)))
    kept = source.run({"keywords": ["administrativo"], "locations": ["Barcelona, Spain", "Remote"], "nearby_km": 30,
                       "languages": ["es"]})
    assert sorted(j["url"].rsplit("=", 1)[1] for j in kept) == ["near", "remote"]


def test_a_text_sent_with_broken_accents_is_repaired(tmp_path):
    """P661: a title, company name or ad Indeed sends broken (UTF-8 read as cp1252) is saved with its accents, a
    letter whose second character is lost being the one that makes a word; raw_data keeps what Indeed sent; a
    correct job is not changed."""
    source = IndeedEsSource(with_settings(config(tmp_path)))

    def saved(title, company, ad):
        raw = {"title": title, "company": company, "description": ad, "location": "Barcelona, CT, Spain",
               "job_url": "https://es.indeed.com/viewjob?jk=1"}
        job = source.normalize(raw)
        assert (job["raw_data"]["title"], job["raw_data"]["description"]) == (title, ad)
        return job["title"], job["company_name"], job["description"]

    assert saved("TÃ‰CNICO/A DE LOGÃ\ufffdSTICA BÃ\ufffdSICA â€“ RUBÃ\ufffd", "FundaciÃ³n AsesorÃa",
                 "GestiÃ³n de tesorerÃa. Â¿Te gustarÃa? TÃ\ufffdTOL. FormaciÃ³ mecÃ nica i metÃ lÂ·lica, Ã rea "
                 "hidrÃ ulica, catalÃ (parlat MitjÃ ), castellÃ i anglÃ¨s. AsÃ como matÃ (20h) en RubÃ (Barcelona), "
                 "Sant MartÃ. CatalÃ\n\ndecisi&Atilde;&sup3;n") == (
        "TÉCNICO/A DE LOGÍSTICA BÁSICA – RUBÍ", "Fundación Asesoría",
        "Gestión de tesorería. ¿Te gustaría? TÍTOL. Formació mecànica i metàl·lica, àrea "
        "hidràulica, català (parlat Mitjà), castellà i anglès. Así como matí (20h) en Rubí (Barcelona), "
        "Sant Martí. Català\n\ndecisión")
    correct = ("Técnico/a en SÃO PAULO", "IRMÃOS Âgées", "“CAFÉ” à Barcelona, así como català i anglès · 20 €")
    assert saved(*correct) == correct
