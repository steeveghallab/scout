import pytest
import requests

import discovery.base as base
from discovery.dates import _job_postings, page_work_place
from conftest import with_settings
from discovery.base import BaseSource

CONFIG = with_settings({"cache_dir": "unused", "sources": {"listed": {"wait_seconds": 0}},
                        "waits": {"pause_between_requests_seconds": 0, "after_429_seconds": 7},
                        "limits": {"detail_429s_in_a_row": 3}})


class Listed(BaseSource):
    SOURCE_NAME = "listed"

    def fetch(self, profile):
        return []

    def normalize(self, raw):
        return {}


class Page:
    def __init__(self, status=200, headers=None, content=b"<html></html>"):
        self.status_code, self.headers, self.content = status, headers or {}, content
        self.text, self.encoding = content.decode("utf-8", "replace"), None

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


def test_load_job_page_retries_once_after_a_429(monkeypatch):
    answers = iter([Page(429, {"Retry-After": "4"}), Page(200)])
    slept = []
    monkeypatch.setattr(requests, "get", lambda url, **k: next(answers))
    monkeypatch.setattr(base.time, "sleep", slept.append)
    resp = Listed(CONFIG)._load_job_page("https://listed.com/job/1")
    assert resp.status_code == 200
    assert slept == [4]


def test_load_job_page_raises_on_an_error_answer(monkeypatch):
    monkeypatch.setattr(requests, "get", lambda url, **k: Page(403))
    with pytest.raises(requests.HTTPError):
        Listed(CONFIG)._load_job_page("https://listed.com/job/1")


def test_job_postings_with_raw_newlines_are_read():
    html = ('<script type="application/ld+json">{"@type": "JobPosting", "description": "line one\nline two"}'
            '</script>')
    assert [p["description"] for p in _job_postings(html)] == ["line one\nline two"]


def test_page_work_place_returns_the_region():
    html = ('<script type="application/ld+json">{"@type": "JobPosting", "jobLocation": {"address": '
            '{"addressLocality": "Pozuelo", "addressRegion": "Madrid", "addressCountry": "ES"}}}</script>')
    assert page_work_place(html)["region"] == "Madrid"
    assert page_work_place(html)["city"] == "Pozuelo"


class Opened(Listed):
    """A source whose two jobs each load their job page."""

    def fetch(self, profile):
        return [{"url": "https://listed.com/job/gone"}, {"url": "https://listed.com/job/broken"}]

    def normalize(self, raw):
        return {"source": "listed", "external_id": raw["url"], "title": "Job", "company_name": "C",
                "url": raw["url"], "location": None, "remote": True, "tags": [],
                "description": self._fetch_description(raw["url"])}


def test_a_job_whose_page_is_gone_is_dropped(monkeypatch, capsys):
    monkeypatch.setattr(requests, "get", lambda url, **k: Page(404 if url.endswith("gone") else 500))
    jobs = Opened(CONFIG).run({"locations": ["Barcelona, Spain", "Remote"]})
    assert [(j["url"], j["description"]) for j in jobs] == [("https://listed.com/job/broken", None)]
    assert "job page gone (404), job dropped: https://listed.com/job/gone" in capsys.readouterr().out
