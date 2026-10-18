import pandas as pd

import jobspy

from conftest import with_settings
from discovery.sources.passive.indeed_fr import IndeedFrSource

PROFILE = {"keywords": ["Jira Administrator", "Product Ops", "Atlassian Consultant"],
           "locations": ["Barcelona, Spain", "Remote"]}


def config(tmp_path):
    return {"cache_dir": str(tmp_path)}


def fake_jobspy(monkeypatch, jobs_of=lambda kw: [], fail=()):
    calls = []

    def scrape_jobs(**kw):
        calls.append(kw)
        if kw["search_term"] in fail:
            raise RuntimeError("blocked")
        return pd.DataFrame(jobs_of(kw["search_term"]))

    monkeypatch.setattr(jobspy, "scrape_jobs", scrape_jobs)
    return calls


def test_one_search_per_profile_keyword(tmp_path, monkeypatch):
    """P099: every keyword of the profile is searched, one search each, in quotes; a job found by
    several keywords is kept once."""
    calls = fake_jobspy(monkeypatch, lambda term: [{"id": "1", "job_url": "u1"}, {"id": term, "job_url": term}])
    raw = IndeedFrSource(with_settings(config(tmp_path))).fetch(PROFILE)
    assert [c["search_term"] for c in calls] == ['"Jira Administrator"', '"Product Ops"', '"Atlassian Consultant"']
    assert [r["id"] for r in raw] == ["1", '"Jira Administrator"', '"Product Ops"', '"Atlassian Consultant"']


def test_no_keywords_no_search(tmp_path, monkeypatch, capsys):
    """P099: no search term written in the code; a profile with no keywords searches nothing."""
    calls = fake_jobspy(monkeypatch)
    assert IndeedFrSource(with_settings(config(tmp_path))).fetch({**PROFILE, "keywords": []}) == []
    assert calls == []
    assert "no keywords" in capsys.readouterr().out


def test_a_failed_keyword_is_listed_and_the_others_still_run(tmp_path, monkeypatch):
    """P099: a keyword whose search fails is listed as not fetched, the next keywords are searched,
    and the fetch is not cached."""
    calls = fake_jobspy(monkeypatch, lambda term: [{"id": term, "job_url": term}], fail={'"Product Ops"'})
    source = IndeedFrSource(with_settings(config(tmp_path)))
    raw = source.fetch(PROFILE)
    assert len(calls) == 3
    assert [r["id"] for r in raw] == ['"Jira Administrator"', '"Atlassian Consultant"']
    assert [s["search"] for s in source.searches_not_fetched] == ["'Product Ops'"]
    assert list(tmp_path.glob("indeed_fr*.json")) == []
