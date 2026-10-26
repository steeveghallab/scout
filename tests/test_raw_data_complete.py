"""D81 (requirements.md R13): each Spanish source with no key or quota keeps its full raw data in raw_data. Its saved
real answers (tests/data/raw_complete/<source>.json.gz: every request of one fetch() and of the normalize() of its
first jobs) are replayed, no network."""
import base64
import gzip
import importlib
import json
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest
import requests
import yaml
from bs4 import BeautifulSoup
from requests.structures import CaseInsensitiveDict
from requests.utils import get_encoding_from_headers

from conftest import with_settings
from discovery.dates import page_job_data

ROOT = Path(__file__).parent.parent
SAVED = Path(__file__).parent / "data" / "raw_complete"
JOBS_CHECKED = 2   # the first jobs of fetch() normalized: their job pages are in the saved answers

# Each source: its class and the profile its answers were saved with.
SOURCES = {
    "indeed_es": ("IndeedEsSource", {"keywords": ["analista"], "locations": ["Barcelona, Spain"]}),
    "jobfluent": ("JobfluentSource", {"locations": ["Barcelona, Spain"]}),
    "kairosds": ("KairosDsSource", {}),
    "manfred": ("ManfredSource", {}),
    "paradigma_digital": ("ParadigmaDigitalSource", {}),
    "remote_es_list": ("RemoteEsListSource", {"keywords": ["engineer"]}),
    "tecnoempleo": ("TecnoempleoSource", {"keywords": ["jira"]}),
}
# A job's card on the site's list pages, as the site writes it: kept whole in raw_data["card"].
CARDS = {
    "jobfluent": "div.panel-offer",
    "kairosds": "div.kt-widget4__item",
    "remote_es_list": "article.job-row",
    "tecnoempleo": "div.p-3.border.rounded",
}
# Sources whose job page carries the job's own data (JSON-LD JobPosting, or schema.org microdata): kept whole in
# raw_data["job_page"].
JOB_PAGES = {"jobfluent", "kairosds", "paradigma_digital", "remote_es_list", "tecnoempleo"}


def _saved(name):
    return json.loads(gzip.decompress((SAVED / f"{name}.json.gz").read_bytes()))


def _key(url, params):
    return json.dumps([url, params or None], sort_keys=True)


def _response(answer):
    resp = requests.models.Response()
    resp.status_code = answer["status"]
    resp.headers = CaseInsensitiveDict(answer["headers"])
    resp._content = base64.b64decode(answer["body"])
    resp.encoding = get_encoding_from_headers(resp.headers)
    resp.url = answer["url"]
    return resp


class _Answer:
    def __init__(self, body):
        self._body = body

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _replay(monkeypatch, saved):
    """requests.get, urllib.request.urlopen and JobSpy's scrape_jobs answer from the saved answers; a request
    not saved fails."""
    answers = {_key(a["url"], a["params"]): a for a in saved["requests"]}

    def get(url, params=None, **kwargs):
        assert _key(url, params) in answers, f"not in the saved answers: {url} {params}"
        return _response(answers[_key(url, params)])

    def urlopen(req, *args, **kwargs):
        url = getattr(req, "full_url", req)
        assert _key(url, None) in answers, f"not in the saved answers: {url}"
        return _Answer(base64.b64decode(answers[_key(url, None)]["body"]))

    frames = iter(saved["jobspy"])
    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    jobspy = pytest.importorskip("jobspy")
    monkeypatch.setattr(jobspy, "scrape_jobs", lambda **kwargs: pd.DataFrame(next(frames)))


def _pages(saved):
    """The saved answers' pages: (url, html); a JSON answer holding the cards' HTML (remote.es) gives that HTML."""
    for answer in saved["requests"]:
        text = base64.b64decode(answer["body"]).decode("utf-8", "replace")
        try:
            data = json.loads(text)
        except ValueError:
            yield answer["url"], text
            continue
        if isinstance(data, dict) and isinstance(data.get("html"), str):
            yield answer["url"], data["html"]


def _run(name, monkeypatch, tmp_path):
    """fetch() and the normalize() of its first jobs, from the saved answers: (source, records, jobs)."""
    saved = _saved(name)
    _replay(monkeypatch, saved)
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    facts = yaml.safe_load((ROOT / "config" / "sources.yaml").read_text(encoding="utf-8"))["sources"]
    for entry in facts.values():
        entry["wait_seconds"] = 0
    class_name, profile = SOURCES[name]
    module = importlib.import_module(f"discovery.sources.passive.{name}")
    source = getattr(module, class_name)(with_settings({"cache_dir": str(tmp_path), "sources": facts,
                                                        "limits": {"max_pages_per_source": 1}}))
    source.since_date = date.today() - timedelta(days=1) if name == "indeed_es" else date(2000, 1, 1)
    records = source.fetch({"_name": "SG_test", **profile})
    jobs = [source.normalize(raw) for raw in records[:JOBS_CHECKED]]
    assert jobs, f"{name}: no job in the saved answers"
    assert not source.searches_not_fetched, f"{name}: {source.searches_not_fetched}"
    return saved, records, jobs


@pytest.mark.parametrize("name", sorted(SOURCES))
def test_raw_data_complete(name, monkeypatch, tmp_path):
    saved, records, jobs = _run(name, monkeypatch, tmp_path)
    pages = list(_pages(saved))
    cards = {str(card) for _, html in pages
             for card in BeautifulSoup(html, "lxml").select(CARDS[name])} if name in CARDS else set()
    lost = []
    for job in jobs:
        raw, url = job["raw_data"], job["url"]
        if name in CARDS:
            if raw.get("card") not in cards:
                lost.append(f"{url}: its card on the list page")
        if name in JOB_PAGES:
            page = next((html for page_url, html in pages if page_url == url), None)
            sent = page_job_data(page) if page else None
            if sent is None or raw.get("job_page") != sent:
                lost.append(f"{url}: its job page's own data")
        if name == "manfred":
            sent = next(o for o in json.loads(base64.b64decode(saved["requests"][0]["body"])) if o["id"] == raw["id"])
            lost += [f"{url}: {k}" for k, v in sent.items() if raw.get(k) != v]
        if name == "indeed_es":
            sent = next(r for frame in saved["jobspy"] for r in frame if r["job_url"] == url)
            lost += [f"{url}: {k}" for k, v in sent.items() if raw.get(k) != v]
    assert not lost, f"{name}: what the site sent, missing from raw_data (requirements.md R13):\n" + "\n".join(lost)
