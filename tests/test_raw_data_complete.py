"""requirements.md R13: each source of SOURCES keeps its full raw data in raw_data. Its saved
real answers (tests/data/raw_complete/<source>.json.gz: every request of one fetch() and of the normalize() of its
first jobs) are replayed, no network. The answers of a source with a key (KEYS) hold no private value: the key and
the account's own data are replaced or left out."""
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
SAVED = Path(__file__).parent / "data/raw_complete"
JOBS_CHECKED = 2   # the first jobs of fetch() normalized: their job pages are in the saved answers

# Each source: its class and the profile its answers were saved with.
SOURCES = {
    "adzuna": ("AdzunaSource", {"keywords": ["engineer"], "locations": ["Barcelona, Spain"]}),
    "arbeitnow": ("ArbeitnowSource", {"keywords": ["engineer"]}),
    "ashby": ("AshbySource", {"keywords": ["product manager"]}),
    "dailyremote": ("DailyremoteSource", {"keywords": ["engineer"]}),
    "dynamite_jobs": ("DynamiteJobsSource", {"keywords": ["engineer"]}),
    "findwork": ("FindworkSource", {"keywords": ["engineer"]}),
    "fourday_week": ("FourDayWeekSource", {"keywords": ["engineer"]}),
    "glassdoor": ("GlassdoorSource", {"keywords": ["product manager"]}),
    "greenhouse": ("GreenhouseSource", {"keywords": ["product manager"]}),
    "himalayas": ("HimalayasSource", {"keywords": ["engineer"]}),
    "indeed_es": ("IndeedEsSource", {"keywords": ["analista"], "locations": ["Barcelona, Spain"]}),
    "indeed_fr": ("IndeedFrSource", {"keywords": ["product owner"]}),
    "infojobs_api": ("InfoJobsApiSource", {"keywords": ["project manager"], "locations": ["Barcelona, Spain"],
                                           "use_apify": True, "apify_jobs_per_search": 2}),
    "job_room_swiss": ("JobRoomSwissSource", {"keywords": ["engineer"]}),
    "jobfluent": ("JobfluentSource", {"keywords": ["engineer"], "locations": ["Barcelona, Spain"]}),
    "jobgether": ("JobgetherSource", {"keywords": ["engineer"]}),
    "jobicy": ("JobicySource", {"keywords": ["engineer"]}),
    "jobs_ch": ("JobsChSource", {"keywords": ["scrum master"]}),
    "jobspresso": ("JobspressoSource", {}),
    "kairosds": ("KairosDsSource", {}),
    "landing_jobs": ("LandingJobsSource", {"keywords": ["engineer"]}),
    "lennys_jobs": ("LennysJobsSource", {}),
    "lever": ("LeverSource", {"keywords": ["product manager"]}),
    "linkedin": ("LinkedInSource", {"keywords": ["administrativo"], "locations": ["Barcelona, Spain"],
                                    "use_apify": True, "apify_jobs_per_search": 5}),
    "manfred": ("ManfredSource", {}),
    "nodesk": ("NodeskSource", {}),
    "paradigma_digital": ("ParadigmaDigitalSource", {}),
    "recruitee": ("RecruiteeSource", {}),
    "remote_es_list": ("RemoteEsListSource", {"keywords": ["engineer"]}),
    "remoteok": ("RemoteOKSource", {"keywords": ["engineer"]}),
    "remotive": ("RemotiveSource", {"keywords": ["engineer"]}),
    "smartrecruiters": ("SmartRecruitersSource", {"keywords": ["product manager"]}),
    "teamtailor": ("TeamtailorSource", {"keywords": ["product manager"]}),
    "tecnoempleo": ("TecnoempleoSource", {"keywords": ["jira"]}),
    "themuse": ("TheMuseSource", {"keywords": ["engineer"]}),
    "usajobs": ("UsaJobsSource", {"keywords": ["engineer"]}),
    "wellfound": ("WellfoundSource", {"keywords": ["product manager"], "locations": ["Remote"]}),
    "weworkremotely": ("WeworkremotelySource", {"keywords": ["engineer"]}),
    "workable": ("WorkableSource", {"keywords": ["product manager"], "locations": ["Barcelona, Spain"]}),
    "working_nomads": ("WorkingNomadsSource", {"keywords": ["engineer"]}),
}
# The settings of the sources that need a key: what stands for the key in their saved answers.
KEYS = {"adzuna": {"app_id": "app-id", "app_key": "app-key"}, "apify": {"api_key": "apify-key"}}
# A plugin's own limits made smaller for its saved answers: dynamite_jobs reads 1000 jobs per request, a company
# board source every job of each company of its list.
SMALLER = {
    "ashby": {"DEFAULT_TOKENS": {"sorare": "Sorare"}},
    "dynamite_jobs": {"_MAX_HITS": 20},
    "greenhouse": {"DEFAULT_TOKENS": {"typeform": "Typeform"}},
    "lever": {"DEFAULT_TOKENS": {"contentsquare": "Contentsquare"}},
}
# A job's card on the site's list pages, as the site writes it: kept whole in raw_data["card"].
CARDS = {
    "dailyremote": "article.lst-card",
    "findwork": "div[id^='job-']",
    "glassdoor": "li[data-jobid]",
    "jobfluent": "div.panel-offer",
    "jobgether": "div.group",
    "jobspresso": "li.job_listing",
    "kairosds": "div.kt-widget4__item",
    "lennys_jobs": "div.p-4",
    "nodesk": "li.bt",
    "remote_es_list": "article.job-row",
    "tecnoempleo": "div.p-3.border.rounded",
    "weworkremotely": "li.new-listing-container",
}
# Where each source's jobs are in its site's answers, as the site wrote them: the key that identifies a job (a path
# for a nested key), then each (path to a job list in a JSON answer, path in a list item to the job); a path to a
# dict gives each of its values. A JSON answer that is one job (its own address) is matched by that key too. A
# JobSpy source's jobs are JobSpy's rows.
SENT = {
    "adzuna": ("id", [(("results",), ())]),
    "arbeitnow": ("slug", [(("data",), ())]),
    "ashby": ("id", [(("jobs",), ())]),
    "dynamite_jobs": ("objectID", [(("results", 0, "hits"), ())]),
    "fourday_week": ("id", [(("jobs",), ())]),
    "greenhouse": ("id", [(("jobs",), ())]),
    "himalayas": ("guid", [(("jobs",), ())]),
    "indeed_es": ("job_url", []),
    "indeed_fr": ("job_url", []),
    "infojobs_api": ("offerCode", [((), ())]),
    "job_room_swiss": (("jobAdvertisement", "id"), [((), ())]),
    "jobicy": ("id", [(("jobs",), ())]),
    "jobs_ch": ("id", [(("documents",), ())]),
    "landing_jobs": ("id", [((), ())]),
    "lever": ("id", [((), ())]),
    "linkedin": ("id", [((), ())]),
    "manfred": ("id", [((), ())]),
    "recruitee": ("id", [(("appConfig", "offers"), ())]),
    "remoteok": ("id", [((), ())]),
    "remotive": ("id", [(("jobs",), ())]),
    "smartrecruiters": ("id", [(("content",), ())]),
    "teamtailor": ("id", [(("items",), ())]),
    "themuse": ("id", [(("results",), ())]),
    "usajobs": ("DocumentID", [(("Jobs",), ())]),
    "wellfound": ("id", [(("props", "pageProps", "apolloState", "data"), ())]),
    "workable": ("id", [(("jobs",), ()), (("results",), ())]),
    "working_nomads": ("id", [(("hits", "hits"), ("_source",))]),
}
# Sources that lose part of what their site sent today, each with its backlog item. Remove a source once fixed.
KNOWN_LOSSES = {"fourday_week": "P518"}
# A source whose own per-job detail answer (matched by SENT's key, as the whole answer rather than from a list)
# is kept nested in raw_data instead of flattened onto it: the raw_data key holding it.
NESTED_DETAIL = {"smartrecruiters": "detail"}
# Sources whose JSON is inside an HTML answer: (CSS selector of its element, its attribute holding the JSON, None
# for the element's text).
EMBEDDED = {
    "recruitee": ("[data-component=PublicApp][data-props]", "data-props"),
    "wellfound": ("script#__NEXT_DATA__", None),
}
JOBSPY = {"indeed_es", "indeed_fr"}
# Sources whose job page carries the job's own data (JSON-LD JobPosting, or schema.org microdata): kept whole in
# raw_data["job_page"].
JOB_PAGES = {"findwork", "glassdoor", "jobfluent", "jobgether", "jobspresso", "kairosds", "lennys_jobs", "nodesk",
             "paradigma_digital", "recruitee", "remote_es_list", "tecnoempleo", "wellfound", "weworkremotely"}


def _saved(name):
    return json.loads(gzip.decompress((SAVED / f"{name}.json.gz").read_bytes()))


def _key(url, params, body=None):
    """A request: its url, params and, for a POST, its JSON body."""
    return json.dumps([url, params or None] + ([body] if body is not None else []), sort_keys=True)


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
    """requests.get, requests.post, requests.Session.get, urllib.request.urlopen and JobSpy's scrape_jobs answer
    from the saved answers; a request not saved fails. A page read in a browser is answered in _run."""
    answers = {_key(a["url"], a["params"], a.get("json")): a for a in saved["requests"]}

    def get(url, params=None, **kwargs):
        assert _key(url, params) in answers, f"not in the saved answers: {url} {params}"
        return _response(answers[_key(url, params)])

    def post(url, data=None, json=None, **kwargs):
        key = _key(url, kwargs.get("params"), json)
        assert data is None and key in answers, f"not in the saved answers: POST {url} {json}"
        return _response(answers[key])

    def urlopen(req, *args, **kwargs):
        url = getattr(req, "full_url", req)
        assert _key(url, None) in answers, f"not in the saved answers: {url}"
        return _Answer(base64.b64decode(answers[_key(url, None)]["body"]))

    frames = iter(saved["jobspy"])
    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(requests, "post", post)
    monkeypatch.setattr(requests.Session, "get", lambda session, url, params=None, **kwargs: get(url, params))
    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    jobspy = pytest.importorskip("jobspy")
    monkeypatch.setattr(jobspy, "scrape_jobs", lambda **kwargs: pd.DataFrame(next(frames)))


def _at(data, path):
    """The value at path (keys and list indexes) in data; None when it is not there."""
    for step in path if isinstance(path, tuple) else (path,):
        try:
            data = data[step]
        except (KeyError, IndexError, TypeError):
            return None
    return data


def _json(name, body):
    """The JSON of an answer: the answer itself, else the JSON inside its HTML (EMBEDDED); None when it has none."""
    try:
        return json.loads(body)
    except ValueError:
        if name not in EMBEDDED:
            return None
    selector, attribute = EMBEDDED[name]
    element = BeautifulSoup(body, "html.parser").select_one(selector)
    return json.loads(element.get(attribute) if attribute else element.string) if element else None


def _site_jobs(name, saved):
    """Each job the site sent in the saved answers, as the site wrote it: (job, from_detail) — from_detail is
    True only for a job matched as the whole answer (its own per-job detail answer; NESTED_DETAIL sources keep
    it nested in raw_data instead of flattened onto it), False for one read from a list."""
    if name in JOBSPY:
        yield from ((row, False) for frame in saved["jobspy"] for row in frame)
    key, lists = SENT[name]
    for answer in saved["requests"]:
        body = base64.b64decode(answer["body"])
        data = _json(name, body)
        if data is None:
            continue
        if lists and isinstance(data, dict) and _at(data, key) is not None:
            yield data, True
        for list_path, job_path in lists:
            items = _at(data, list_path)
            for item in items.values() if isinstance(items, dict) else items if isinstance(items, list) else []:
                if isinstance(_at(item, job_path), dict):
                    yield _at(item, job_path), False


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
    facts = yaml.safe_load((ROOT / "config/sources.yaml").read_text(encoding="utf-8"))["sources"]
    for entry in facts.values():
        entry["wait_seconds"] = 0
    class_name, profile = SOURCES[name]
    module = importlib.import_module(f"discovery.sources.passive.{name}")
    for attr, value in SMALLER.get(name, {}).items():
        monkeypatch.setattr(module, attr, value)
    if hasattr(module, "fetch_rendered"):   # a page read in a browser: its saved HTML
        monkeypatch.setattr(module, "fetch_rendered", lambda url, *args, **kwargs: requests.get(url).text)
    if name == "dynamite_jobs":   # its search key: not in the saved answers
        monkeypatch.setattr(module.DynamiteJobsSource, "_search_key", lambda self: ("", "prod_jobs"))
    if name == "linkedin":   # the seconds back from now, sent in the request: the ones of its saved answers
        monkeypatch.setattr(module.LinkedInSource, "seconds_since", lambda self: 30 * 24 * 3600)
    source = getattr(module, class_name)(with_settings({**KEYS, "cache_dir": str(tmp_path), "sources": facts,
                                                        "limits": {"max_pages_per_source": 1}}))
    if name == "adzuna":   # its keywords of the day, never searched: a fixed number of days back
        source.keywords_today = dict.fromkeys(profile["keywords"])
    if name == "indeed_es":
        source.since_date = date.today() - timedelta(days=1)
    elif name == "workable":   # a fixed days-back date, so day_range (sent in the request) stays constant
        source.since_date = date.today() - timedelta(days=9)
    else:
        source.since_date = date(2000, 1, 1)
    records = source.fetch({"_name": "SG_test", **profile})
    jobs = [source.normalize(raw) for raw in records[:JOBS_CHECKED]]
    assert jobs, f"{name}: no job in the saved answers"
    assert not source.searches_not_fetched, f"{name}: {source.searches_not_fetched}"
    return saved, records, jobs


@pytest.mark.parametrize("name", [
    pytest.param(name, marks=pytest.mark.xfail(strict=True, reason=KNOWN_LOSSES[name])) if name in KNOWN_LOSSES
    else name for name in sorted(SOURCES)])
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
        if name in SENT:
            key = SENT[name][0]
            sent = [(site_job, from_detail) for site_job, from_detail in _site_jobs(name, saved)
                    if _at(raw, key) is not None and _at(site_job, key) == _at(raw, key)]
            if not sent:
                lost.append(f"{url}: no job of the site's answers has its {key}")
            for site_job, from_detail in sent:
                target = raw.get(NESTED_DETAIL[name], {}) if from_detail and name in NESTED_DETAIL else raw
                lost += [f"{url}: {k}" for k, v in site_job.items() if target.get(k) != v]
    assert not lost, f"{name}: what the site sent, missing from raw_data (requirements.md R13):\n" + "\n".join(lost)
