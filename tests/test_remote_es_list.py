"""P201: remote_es_list searches each profile keyword with the site's own search (/api/jobs?q=<keyword>).
Fake site, no network."""
import requests

from conftest import with_settings
from discovery.sources.passive import remote_es_list


class _Response:
    status_code = 200

    def __init__(self, data):
        self._data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self._data


class _Page:
    """A job page."""
    status_code = 200
    headers = {"Content-Type": "text/html; charset=utf-8"}

    def __init__(self, text):
        self.text = text
        self.content = text.encode("utf-8")

    def raise_for_status(self):
        pass


def _page(job_ids, has_more):
    cards = "".join(f'<article class="job-row" data-href="/job-{i}"><h3>Job {i}</h3></article>' for i in job_ids)
    return _Response({"html": cards, "hasMore": has_more})


# Each keyword: 2 pages, then hasMore false. Job 99 is found by both keywords. No title holds a keyword.
SITE = {
    ("administrativa", 1): _page([11, 99], True), ("administrativa", 2): _page([12], False),
    ("recursos humanos", 1): _page([21, 99], True), ("recursos humanos", 2): _page([22], False),
}


def test_remote_es_list_searches_each_profile_keyword(monkeypatch, tmp_path):
    searches = []

    def fake_get(url, params=None, **kwargs):
        assert url == remote_es_list._API_URL
        key = (params["q"], params["page"])
        searches.append(key)
        return SITE[key]

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(remote_es_list, "_spellings", lambda keyword: [keyword])   # spellings: the test below
    source = remote_es_list.RemoteEsListSource(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 5},
                                                              "waits": {"pause_between_requests_seconds": 0}}))
    records = source.fetch({"_name": "SG_test", "keywords": ["administrativa", "recursos humanos"]})

    assert searches == [("administrativa", 1), ("administrativa", 2), ("recursos humanos", 1), ("recursos humanos", 2)]
    assert sorted(r["external_id"] for r in records) == ["11", "12", "21", "22", "99"]


# P443: the site's search matches the exact capital letters. Job 99 is found by every spelling.
CASE_SITE = {
    ("project manager", 1): _page([31, 99], False), ("Project Manager", 1): _page([32, 99], False),
    ("SAFe", 1): _page([41], False), ("safe", 1): _page([42], False), ("Safe", 1): _page([43, 99], False),
}


def test_remote_es_list_also_searches_lower_case_and_capitalised(monkeypatch, tmp_path):
    searches = []

    def fake_get(url, params=None, **kwargs):
        key = (params["q"], params["page"])
        searches.append(key)
        return CASE_SITE[key]

    monkeypatch.setattr(requests, "get", fake_get)
    source = remote_es_list.RemoteEsListSource(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 5},
                                                              "waits": {"pause_between_requests_seconds": 0}}))
    records = source.fetch({"_name": "SG_test", "keywords": ["project manager", "SAFe"]})

    assert [q for q, _ in searches] == ["project manager", "Project Manager", "SAFe", "safe", "Safe"]
    assert sorted(r["external_id"] for r in records) == ["31", "32", "41", "42", "43", "99"]


def test_location_and_date_come_from_the_job_page(monkeypatch, tmp_path):
    """P434 (R9, §3): the list card names no place and says "1 month ago"; the job page's green chip
    ("Remote · United Kingdom") is the location and its JSON-LD datePosted the date. The shared keep filter
    drops the job for the UK only and keeps the one open worldwide, with the page's date."""
    def job_page(chip):
        return _Page('<html><script type="application/ld+json">{"@type": "JobPosting", "datePosted": "2026-09-06",'
                     ' "jobLocationType": "TELECOMMUTE", "description": "' + "An ad long enough to be read. " * 3 + '"}'
                     '</script><div class="chips"><span class="chip chip-green">' + chip + '</span></div>'
                     '<div class="chips"><span class="chip chip-green">Remote</span></div></html>')

    cards = "".join(f'<article class="job-row" data-href="/job-{i}"><h3>Product Manager</h3>'
                    f'<span class="chip chip-green">Remote</span><span class="posted">1 month ago</span></article>'
                    for i in (1, 2))
    pages = {"https://remote.es/job-1": job_page("Remote · United Kingdom"),
             "https://remote.es/job-2": job_page("Remote · Worldwide")}

    def fake_get(url, params=None, **kwargs):
        return _Response({"html": cards, "hasMore": False}) if url == remote_es_list._API_URL else pages[url]

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(remote_es_list, "_spellings", lambda keyword: [keyword])
    source = remote_es_list.RemoteEsListSource(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 5},
                                                              "waits": {"pause_between_requests_seconds": 0}}))
    jobs = source.run({"_name": "SG_test", "keywords": ["product"], "locations": ["Barcelona, Spain", "Remote"],
                       "languages": ["en"]})

    assert [(job["url"], job["location"], job["date_posted"]) for job in jobs] == [
        ("https://remote.es/job-2", "Worldwide", "2026-09-06")]
    assert jobs[0]["raw_data"]["detail"] == {"place": "Worldwide"}


def test_the_salary_comes_from_the_job_page_else_the_card(monkeypatch, tmp_path):
    """P444 (R13): the card's span.salary is the pay converted to euros; the job page's JSON-LD baseSalary is the
    employer's own. The page's pay is saved, the card's when the page has none: a yearly pay in the salary fields,
    any other period as a tag. The card's pay stays in raw_data, the page's in raw_data["detail"]."""
    def job_page(salary):
        base = f', "baseSalary": {salary}' if salary else ""
        return _Page('<html><script type="application/ld+json">{"@type": "JobPosting", "datePosted": "2026-09-06",'
                     ' "description": "' + "An ad long enough to be read. " * 3 + '"' + base + '}</script>'
                     '<span class="chip chip-green">Remote · Worldwide</span></html>')

    def card(i, minimum=None, maximum=None, period=None):
        pay = (f'<span class="salary" data-currency="EUR" data-max="{maximum}" data-min="{minimum}" '
               f'data-period="{period}" data-period-label="/ {period}" data-salary="">{minimum} € / {period}</span>'
               if minimum else "")
        return (f'<article class="job-row" data-href="/job-{i}"><h3>Product Manager</h3>'
                f'<span class="chip chip-green">Remote</span>{pay}<span class="posted">1 month ago</span></article>')

    hourly = '{"@type": "MonetaryAmount", "currency": "GBP", "value": {"minValue": 14, "maxValue": 14, "unitText": "HOUR"}}'
    yearly = '{"currency": "GBP", "value": {"minValue": 35714, "maxValue": 35714, "unitText": "YEAR"}}'
    cards = card(1, 17, 17, "hour") + card(2, 42157, 42157, "year") + card(3, 78593, 91325, "year") + card(4)
    pages = {"https://remote.es/job-1": job_page(hourly), "https://remote.es/job-2": job_page(yearly),
             "https://remote.es/job-3": job_page(None), "https://remote.es/job-4": job_page(None)}

    def fake_get(url, params=None, **kwargs):
        return _Response({"html": cards, "hasMore": False}) if url == remote_es_list._API_URL else pages[url]

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(remote_es_list, "_spellings", lambda keyword: [keyword])
    source = remote_es_list.RemoteEsListSource(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 5},
                                                              "waits": {"pause_between_requests_seconds": 0}}))
    jobs = source.run({"_name": "SG_test", "keywords": ["product"], "locations": ["Barcelona, Spain", "Remote"],
                       "languages": ["en"]})

    assert [(job["external_id"], job["salary_min"], job["salary_max"], job["salary_currency"], job["tags"])
            for job in sorted(jobs, key=lambda job: job["external_id"])] == [
        ("1", None, None, None, ["GBP 14 per hour"]),
        ("2", 35714, 35714, "GBP", []),
        ("3", 78593, 91325, "EUR", []),
        ("4", None, None, None, []),
    ]
    first = next(job for job in jobs if job["external_id"] == "1")
    assert first["raw_data"]["salary"] == {"min": 17, "max": 17, "currency": "EUR", "unit": "hour"}
    assert first["raw_data"]["detail"] == {"place": "Worldwide",
                                           "salary": {"min": 14, "max": 14, "currency": "GBP", "unit": "HOUR"}}
