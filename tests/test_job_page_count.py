"""F3: each source's result line says how many job pages were opened and how many reused from an earlier run."""
import json

import pytest
import requests

import discovery.base as base
import scripts.run_jobs as rj
from conftest import with_settings
from discovery.base import BaseSource
from discovery.sources.passive.landing_jobs import LandingJobsSource
from discovery.sources.passive.paradigma_digital import ParadigmaDigitalSource
from discovery.sources.passive.smartrecruiters import SmartRecruitersSource


class Plain(BaseSource):
    def fetch(self, profile):
        return []

    def normalize(self, raw):
        return {}


class Page:
    status_code, headers, text = 200, {}, "<main>" + "job text " * 20 + "</main>"
    content, encoding = text.encode(), None

    def raise_for_status(self):
        pass

    def json(self):
        return {"jobAd": {"sections": {"jobDescription": {"text": "New text."}}}}


class Throttled(Page):
    status_code = 429


@pytest.fixture
def asked(monkeypatch):
    """The addresses requested; every page answers."""
    urls = []
    monkeypatch.setattr(requests, "get", lambda url, **kwargs: urls.append(url) or Page())
    monkeypatch.setattr(base.time, "sleep", lambda s: None)
    return urls


def make(cls, tmp_path, saved=(), **settings):
    master = tmp_path / "jobs_master.json"
    master.write_text(json.dumps(list(saved)), encoding="utf-8")
    return cls(with_settings({"cache_dir": str(tmp_path), "known_jobs_files": [str(master)], **settings}))


def counts(source):
    return source._detail_loaded, source._detail_reused


def test_a_saved_job_counts_as_reused_and_a_new_one_as_opened(tmp_path, asked):
    s = make(Plain, tmp_path, [{"url": "https://a/1", "description": "saved"}])
    for url in ("https://a/1", "https://a/2", "https://a/2"):
        s._fetch_description(url)
    assert asked == ["https://a/2"]
    assert counts(s) == (1, 1)


def test_a_page_skipped_after_too_many_429s_is_not_counted(tmp_path, monkeypatch):
    monkeypatch.setattr(requests, "get", lambda url, **kwargs: Throttled())
    monkeypatch.setattr(base.time, "sleep", lambda s: None)
    s = make(Plain, tmp_path, limits={"detail_429s_in_a_row": 1})
    s._fetch_description("https://a/1")   # asked, answers 429: no more pages this run
    s._fetch_description("https://a/2")   # not asked
    assert counts(s) == (1, 0)


def test_a_page_reused_by_both_passes_counts_once(tmp_path, asked):
    s = make(ParadigmaDigitalSource, tmp_path,
             [{"url": "https://p/1", "raw_data": {"detail": {"title": "T"}, "job_page": {}}}])
    s._detail("https://p/1")
    s._detail("https://p/1")
    assert asked == [] and counts(s) == (0, 1)


def test_landing_jobs_counts_its_pages(tmp_path, asked):
    s = make(LandingJobsSource, tmp_path, [{"url": "https://l/1", "raw_data": {"detail": {"countries": ["Spain"]}}}])
    s._place("https://l/1")
    s._place("https://l/2")
    assert asked == ["https://l/2"] and counts(s) == (1, 1)


def test_smartrecruiters_does_not_open_a_saved_job_s_page_again(tmp_path, asked):
    url = "https://jobs.smartrecruiters.com/acme/"
    saved = {"jobAd": {"sections": {"jobDescription": {"text": "Saved text."}}}, "applyUrl": "https://apply/1"}
    s = make(SmartRecruitersSource, tmp_path, [{"url": url + "1", "raw_data": {"detail": saved}},
                                               {"url": url + "2", "raw_data": {"detail": {}}}])
    jobs = [s.normalize({"id": n, "_token": "acme", "name": "Ops"}) for n in ("1", "2", "3")]
    assert [j["description"] for j in jobs] == ["Saved text.", "New text.", "New text."]
    assert jobs[0]["apply_url"] == "https://apply/1" and jobs[0]["raw_data"]["detail"] == saved
    assert len(asked) == 2 and counts(s) == (2, 1)


@pytest.mark.parametrize("opened, reused, said", [(3, 40, "; job pages: 3 opened, 40 reused"), (0, 0, "")])
def test_the_result_line_says_the_pages_opened_and_reused(tmp_path, monkeypatch, opened, reused, said):
    class Counted(Plain):
        def fetch(self, profile):
            self._detail_loaded, self._detail_reused = opened, reused
            return [{}]

    monkeypatch.setattr(rj, "_load_plugin", lambda name: (None, Counted))
    path = tmp_path / "plain.json"
    rj.run_worker("plain", with_settings({"cache_dir": str(tmp_path)}), {"_name": "p"}, None, False, path)
    note = rj.source_outcome(path, 0)["note"]
    assert note.startswith("1 received") and note.endswith(said)
    assert ("job pages" in note) == bool(said)
