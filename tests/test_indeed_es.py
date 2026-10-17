import pandas as pd

import jobspy

from conftest import with_settings
from discovery.sources.passive.indeed_es import IndeedEsSource

PROFILE = {"keywords": ["administrativa", "recursos humanos", "auxiliar administrativo"],
           "locations": ["Barcelona, Spain", "Remote"]}


def config(tmp_path, countries=("ES",)):
    return {"cache_dir": str(tmp_path), "sources": {"indeed_es": {"countries": {"value": list(countries)}}}}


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


def test_no_country_no_search(tmp_path, monkeypatch, capsys):
    """P093: without exactly one country in config/sources.yaml, nothing is searched and the run says why."""
    calls = fake_jobspy(monkeypatch)
    assert IndeedEsSource(with_settings(config(tmp_path, []))).fetch(PROFILE) == []
    assert calls == []
    assert "WARN [indeed_es]" in capsys.readouterr().out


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
