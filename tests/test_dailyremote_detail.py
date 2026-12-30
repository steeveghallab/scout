import json

import pytest

from conftest import with_settings
import discovery.base as base
import discovery.sources.passive.dailyremote as dr
from discovery.sources.passive.dailyremote import DailyremoteSource

PAGE = """
<div class="dj-tags"><a class="dj-tag" href="/x">medical</a><a class="dj-tag" href="/y">b2b</a></div>
<aside><div class="dj-company-card"><h2 class="dj-company-card__name">[Hidden Company]</h2>
<div class="dj-company-card__tags">
<span class="dj-company-card__tag"><svg></svg> Employees 501-1,000 employees</span>
<span class="dj-company-card__tag"><svg></svg> Industry Software Development</span></div></div></aside>
"""


def test_parse_detail_reads_skills_and_company_facts():
    d = DailyremoteSource._parse_detail(PAGE)
    assert d["skills"] == ["medical", "b2b"]
    assert d["facts"] == ["Employees 501-1,000 employees", "Industry Software Development"]
    assert "company" not in d  # hidden company name is not kept


def test_parse_detail_keeps_a_real_company_name():
    d = DailyremoteSource._parse_detail(PAGE.replace("[Hidden Company]", "Acme Corp"))
    assert d["company"] == "Acme Corp"


def test_parse_detail_of_an_empty_page_is_empty():
    assert DailyremoteSource._parse_detail("<html></html>") == {}


def test_saved_detail_is_reused_without_a_request(tmp_path):
    master = tmp_path / "jobs_master.json"
    master.write_text(json.dumps([{"url": "https://d/1", "description": "",
                                   "raw_data": {"detail": {"skills": ["ops"]}}}]), encoding="utf-8")
    s = DailyremoteSource(with_settings({"known_jobs_files": [str(master)], "cache_dir": str(tmp_path)}))
    assert s._detail("https://d/1") == {"skills": ["ops"]}
    assert s._detail_reused == 1 and s._detail_loaded == 0


def test_no_detail_page_while_deciding_keep_or_drop(tmp_path):
    s = DailyremoteSource(with_settings({"cache_dir": str(tmp_path)}))
    s._defer_details = True
    assert s._detail("https://d/2") == {}
    assert s._detail_loaded == 0


class Resp:
    def __init__(self, status_code=200, text=PAGE, headers=None):
        self.status_code, self.text = status_code, text
        self.headers = headers if headers is not None else {"Content-Type": "text/html; charset=utf-8"}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise dr.requests.exceptions.HTTPError(f"{self.status_code} Error")


def test_a_throttled_job_page_is_retried_once_through_the_shared_loader(tmp_path, monkeypatch):
    """P037: the job page is loaded through the shared `_load_job_page`, so a throttled (429) answer is
    retried once; before: `_detail`'s own `requests.get` had no retry and kept the job without its detail."""
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        return Resp(429, "", {}) if len(calls) == 1 else Resp()

    monkeypatch.setattr(dr.requests, "get", fake_get)
    monkeypatch.setattr(base.time, "sleep", lambda s: None)
    s = DailyremoteSource(with_settings({"cache_dir": str(tmp_path)}))
    assert s._detail("https://dailyremote.com/remote-job/x-1")["skills"] == ["medical", "b2b"]
    assert len(calls) == 2   # the throttled answer was retried once


def test_a_gone_job_page_drops_its_job(tmp_path, monkeypatch):
    """P037: a job page that answers 404 drops its job, as the shared `_load_job_page` does for every
    plugin; before: the job was kept with an empty detail."""
    def fake_get(url, params=None, **kwargs):
        if params is not None:   # the search page: one ad
            return Resp(text='<article class="lst-card" data-id="1"><h2 class="lst-card__title">'
                             '<a href="/remote-job/gone-1">Product Ops</a></h2></article>')
        return Resp(404, "")

    monkeypatch.setattr(dr.requests, "get", fake_get)
    monkeypatch.setattr(base.time, "sleep", lambda s: None)
    s = DailyremoteSource(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 1}}))
    assert s.run({"keywords": ["Product Ops"], "locations": ["Remote"], "languages": ["en"]}) == []


def test_the_search_and_job_page_requests_wait_between_them(tmp_path, monkeypatch):
    """P036 (R11, S8): the job page waits the site's pause after the search page, like every request to
    dailyremote.com; before: `_detail` sent its request with no wait."""
    now = [1000.0]
    slept = []
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])

    def sleep(seconds):
        slept.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(base.time, "sleep", sleep)

    def fake_get(url, params=None, **kwargs):
        if params is not None:
            if params["page"] > 1:
                return Resp(302, "")
            return Resp(text='<article class="lst-card" data-id="1"><h2 class="lst-card__title">'
                             '<a href="/remote-job/job-1">Product Ops</a></h2></article>')
        return Resp()

    monkeypatch.setattr(dr.requests, "get", fake_get)
    s = DailyremoteSource(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 1}}))
    records = s.fetch({"keywords": ["Product Ops"]})
    slept.clear()   # only the wait before the job page is checked
    s.normalize(records[0])
    assert slept == [2]   # waits.pause_between_requests_seconds, before the job page


def _pay(tmp_path, location):
    s = DailyremoteSource(with_settings({"cache_dir": str(tmp_path)}))
    s._defer_details = True
    job = s.normalize({"title": "Project Manager", "url": "https://d/3", "location": location})
    return job["location"], job["salary_min"], job["salary_max"], job["salary_currency"], job["tags"]


@pytest.mark.parametrize("pay, expected", [
    ("$15 - $18 per hour", (None, None, None, ["USD 15–18 per hour"])),
    ("$40 per hour", (None, None, None, ["USD 40 per hour"])),
    ("$1461 - $1730 per week", (None, None, None, ["USD 1461–1730 per week"])),
    ("$1920 - $2400 per month", (None, None, None, ["USD 1920–2400 per month"])),
    ("$60000 - $78000 per year", (60000, 78000, "USD", [])),
    ("$90000 - $112K per year", (90000, 112000, "USD", [])),
])
def test_only_a_yearly_pay_is_the_salary(tmp_path, pay, expected):
    """P666: a pay per hour, day, week or month is a tag, not a yearly salary."""
    assert _pay(tmp_path, f"Worldwide, {pay}") == ("Worldwide", *expected)


@pytest.mark.parametrize("location, place, tags", [
    ("Worldwide, 50000 - 55000 per month, 2-5 yrs exp", "Worldwide", ["50000 - 55000 per month", "2-5 yrs exp"]),
    ("India, 5000 per month", "India", ["5000 per month"]),
    ("United States, 145K - 217K per year", "United States", ["145K - 217K per year"]),
    ("United States, Georgia", "United States, Georgia", []),
])
def test_a_pay_with_no_currency_sign_is_not_in_the_location(tmp_path, location, place, tags):
    """P667: a pay with no currency sign is a tag as the site writes it, with no currency guessed."""
    assert _pay(tmp_path, location) == (place, None, None, None, tags)
