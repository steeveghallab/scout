import pandas as pd

import jobspy

from discovery.sources.passive.indeed_es import IndeedEsSource

PROFILE = {"keywords": ["administrativa", "recursos humanos", "auxiliar administrativo"],
           "locations": ["Barcelona, Spain", "Remote"]}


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
    IndeedEsSource({"cache_dir": str(tmp_path)}).fetch(PROFILE)
    assert [(c["search_term"], c["location"]) for c in calls] == [
        ('"administrativa"', "Barcelona, Spain"), ('"administrativa"', None),
        ('"recursos humanos"', "Barcelona, Spain"), ('"recursos humanos"', None),
        ('"auxiliar administrativo"', "Barcelona, Spain"), ('"auxiliar administrativo"', None)]


def test_no_keywords_no_search(tmp_path, monkeypatch):
    """P092: no search term written in the code; a profile with no keywords searches nothing."""
    calls = fake_jobspy(monkeypatch)
    assert IndeedEsSource({"cache_dir": str(tmp_path)}).fetch({**PROFILE, "keywords": []}) == []
    assert calls == []
