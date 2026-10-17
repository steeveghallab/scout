from pathlib import Path

import requests

from conftest import with_settings
import discovery.sources.passive.jobfluent as jf
from discovery.dates import relative_date
from discovery.sources.passive.jobfluent import JobfluentSource

# The lists the fake site has; any other place shows the Barcelona list, as Jobfluent does.
SITE_LISTS = {"/jobs-barcelona": "Barcelona", "/jobs-madrid": "Madrid", "/jobs-remote": "Remote"}


class Resp:
    def __init__(self, text):
        self.status_code, self.text = 200, text

    def raise_for_status(self):
        pass


def site(monkeypatch):
    """Fake Jobfluent: two jobs on page 1 of each list, page 2 empty. Returns the requested paths."""
    calls = []

    def fake_get(url, params=None, headers=None, timeout=None):
        path = url.split("jobfluent.com")[-1]
        calls.append(path)
        place = SITE_LISTS.get(path, "Barcelona")
        cards = "" if params["page"] > 1 else "".join(
            f'<div><h3 class="offer-title"><a href="/jobs/{place.lower()}-{n}">Job {n} at Co</a></h3></div>'
            for n in (1, 2))
        return Resp(f"<h1>Startup jobs in {place}</h1>{cards}")

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(jf.time, "sleep", lambda s: None)
    return calls


def make(tmp_path):
    return JobfluentSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0}}))


def lists(calls):
    return list(dict.fromkeys(calls))


def ids(records):
    return {r["external_id"] for r in records}


def test_reads_each_profile_city_and_the_remote_list(tmp_path, monkeypatch):
    calls = site(monkeypatch)
    recs = make(tmp_path).fetch({"locations": ["Barcelona", "Remote"]})
    assert lists(calls) == ["/jobs-barcelona", "/jobs-remote"]
    assert ids(recs) == {"barcelona-1", "barcelona-2", "remote-1", "remote-2"}


def test_the_remote_list_is_read_only_when_the_profile_has_remote(tmp_path, monkeypatch):
    calls = site(monkeypatch)
    make(tmp_path).fetch({"locations": ["Madrid"]})
    assert lists(calls) == ["/jobs-madrid"]


def test_a_place_the_site_does_not_have_is_skipped_and_said(tmp_path, monkeypatch, capsys):
    site(monkeypatch)
    recs = make(tmp_path).fetch({"locations": ["Lyon", "Remote"]})
    assert ids(recs) == {"remote-1", "remote-2"}
    assert "Lyon" in capsys.readouterr().out


def test_no_place_is_written_in_the_code():
    assert "jobs-barcelona" not in Path(jf.__file__).read_text(encoding="utf-8")


def test_a_job_in_both_lists_names_both(tmp_path, monkeypatch):
    calls = site(monkeypatch)
    real_get = requests.get

    def get(url, params=None, **kw):   # the Remote list also shows barcelona-1 ("Barcelona or Remote")
        resp = real_get(url, params=params, **kw)
        if url.endswith("/jobs-remote") and params["page"] == 1:
            resp.text += '<div><h3 class="offer-title"><a href="/jobs/barcelona-1">Job 1 at Co</a></h3></div>'
        return resp

    monkeypatch.setattr(requests, "get", get)
    recs = make(tmp_path).fetch({"locations": ["Barcelona", "Remote"]})
    assert [r["lists"] for r in recs if r["external_id"] == "barcelona-1"] == [["Barcelona", "Remote"]]


def labelled(tmp_path, monkeypatch, slug, in_lists):
    src = make(tmp_path)
    monkeypatch.setattr(src, "_fetch_description", lambda url: None)
    job = src.normalize({"external_id": slug, "title": "Product Owner UX", "url": "https://www.jobfluent.com/jobs/" + slug,
                         "lists": in_lists})
    return job["remote"], job["location"]


def test_a_job_of_the_remote_list_is_remote_in_its_own_city(tmp_path, monkeypatch):
    assert labelled(tmp_path, monkeypatch, "product-owner-ux-madrid-2694a2", ["Remote"]) == (True, "Madrid")


def test_a_job_in_a_city_list_and_the_remote_list_is_remote(tmp_path, monkeypatch):
    assert labelled(tmp_path, monkeypatch, "sr-engineer-barcelona-1a2b3c", ["Barcelona", "Remote"]) == (True, "Barcelona")


def test_a_job_only_in_a_city_list_is_on_site_there(tmp_path, monkeypatch):
    assert labelled(tmp_path, monkeypatch, "kotlin-developer-barcelona-1faa19", ["Barcelona"]) == (False, "Barcelona")


def test_the_city_is_asked_for_without_its_country(tmp_path, monkeypatch):
    calls = site(monkeypatch)
    recs = make(tmp_path).fetch({"locations": ["Madrid, Spain", "Remote"]})
    assert lists(calls) == ["/jobs-madrid", "/jobs-remote"]
    assert {r["external_id"] for r in recs if r["lists"] == ["Madrid"]} == {"madrid-1", "madrid-2"}


def dated(tmp_path, monkeypatch, page_date=None, saved_date=None):
    """date_posted of a job whose card says "added 8 days ago"."""
    src = make(tmp_path)
    url = "https://www.jobfluent.com/jobs/kotlin-developer-barcelona-1faa19"
    monkeypatch.setattr(src, "_fetch_description", lambda u: src._detail_dates.update({u: page_date} if page_date else {}))
    monkeypatch.setattr(src, "_known_job", lambda u: {"date_posted": saved_date})
    job = src.normalize({"external_id": "kotlin-developer-barcelona-1faa19", "title": "Kotlin Developer", "url": url,
                         "lists": ["Barcelona"], "date_raw": "added 8 days ago"})
    return job["date_posted"]


def test_the_date_is_the_job_pages_not_the_cards_count(tmp_path, monkeypatch):
    assert dated(tmp_path, monkeypatch, page_date="2026-10-09") == "2026-10-09"


def test_a_saved_date_is_kept_when_the_page_is_not_loaded(tmp_path, monkeypatch):
    assert dated(tmp_path, monkeypatch, saved_date="2026-10-09") == "2026-10-09"


def test_the_cards_count_is_the_date_when_there_is_no_other(tmp_path, monkeypatch):
    assert dated(tmp_path, monkeypatch) == relative_date("added 8 days ago")
