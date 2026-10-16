import pandas as pd

import jobspy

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
    IndeedEsSource(config(tmp_path)).fetch(PROFILE)
    assert [(c["search_term"], c["location"]) for c in calls] == [
        ('"administrativa"', "Barcelona, Spain"), ('"administrativa"', None),
        ('"recursos humanos"', "Barcelona, Spain"), ('"recursos humanos"', None),
        ('"auxiliar administrativo"', "Barcelona, Spain"), ('"auxiliar administrativo"', None)]


def test_no_keywords_no_search(tmp_path, monkeypatch):
    """P092: no search term written in the code; a profile with no keywords searches nothing."""
    calls = fake_jobspy(monkeypatch)
    assert IndeedEsSource(config(tmp_path)).fetch({**PROFILE, "keywords": []}) == []
    assert calls == []


def test_places_from_profile(tmp_path, monkeypatch):
    """P093: the profile's cities are searched, and all of the country only when it takes remote jobs."""
    calls = fake_jobspy(monkeypatch)
    IndeedEsSource(config(tmp_path)).fetch({"keywords": ["secretaria"], "locations": ["Madrid, Spain", "Sevilla, Spain"]})
    assert [c["location"] for c in calls] == ["Madrid, Spain", "Sevilla, Spain"]


def test_indeed_country_from_sources_yaml(tmp_path, monkeypatch):
    """P093: the Indeed country site is the one config/sources.yaml gives, none written in the code."""
    calls = fake_jobspy(monkeypatch)
    IndeedEsSource(config(tmp_path, ["PT"])).fetch(PROFILE)
    assert {c["country_indeed"] for c in calls} == {"portugal"}


def test_no_country_no_search(tmp_path, monkeypatch, capsys):
    """P093: without exactly one country in config/sources.yaml, nothing is searched and the run says why."""
    calls = fake_jobspy(monkeypatch)
    assert IndeedEsSource(config(tmp_path, [])).fetch(PROFILE) == []
    assert calls == []
    assert "WARN [indeed_es]" in capsys.readouterr().out
