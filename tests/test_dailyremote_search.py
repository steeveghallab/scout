from datetime import date, timedelta
from pathlib import Path

from conftest import with_settings
import discovery.base as base
import discovery.sources.passive.dailyremote as dr
from discovery.sources.passive.dailyremote import DailyremoteSource


def make(tmp_path, max_pages=20):
    return DailyremoteSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                                            "limits": {"max_pages_per_source": max_pages}}))


class Resp:
    def __init__(self, ids=(), status_code=200, html=None):
        self.ids, self.status_code, self.html = ids, status_code, html

    @property
    def text(self):
        return self.html if self.html is not None else "".join(f'<article class="lst-card" data-id="{i}"><h2 class="lst-card__title">'
                       f'<a href="/remote-job/job-{i}">Job {i}</a></h2></article>' for i in self.ids)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise dr.requests.exceptions.HTTPError(f"{self.status_code} Server Error")


def test_dailyremote_searches_every_profile_keyword(tmp_path, monkeypatch):
    """One search per profile keyword, sent as the site's search box sends it, on the list of all remote
    jobs; no category list; a job found by two keywords is kept once."""
    asked = []

    def fake_get(url, params=None, **kwargs):
        asked.append((url, dict(params or {})))
        if params["page"] > 1:   # past the last page the site sends back to page 1
            return Resp(status_code=302)
        return Resp(["1", params["search"]])

    monkeypatch.setattr(dr.requests, "get", fake_get)
    recs = make(tmp_path).fetch({"keywords": ["Jira Administrator", "Product Ops", "Atlassian Consultant"]})
    first_pages = [(url, p["search"]) for url, p in asked if p["page"] == 1]
    assert first_pages == [("https://dailyremote.com/remote-jobs", "Jira Administrator"),
                           ("https://dailyremote.com/remote-jobs", "Product Ops"),
                           ("https://dailyremote.com/remote-jobs", "Atlassian Consultant")]
    assert not any("remote-product-jobs" in url for url, _ in asked)
    assert [r["external_id"] for r in recs] == ["1", "Jira Administrator", "Product Ops", "Atlassian Consultant"]


def paged_site(monkeypatch, pages):
    """A fake site serving `pages` (lists of ids) for any keyword; past the last page it redirects to page 1,
    as the site does. Returns the pages asked."""
    asked = []

    def fake_get(url, params=None, **kwargs):
        asked.append(params["page"])
        n = params["page"] - 1
        return Resp(pages[n]) if n < len(pages) else Resp(status_code=302)

    monkeypatch.setattr(dr.requests, "get", fake_get)
    return asked


def test_dailyremote_reads_every_page_until_the_site_sends_back_to_page_1(tmp_path, monkeypatch, capsys):
    """Each next page is asked until the site redirects; the jobs of every page are kept, and the page
    limit is not reported."""
    asked = paged_site(monkeypatch, [["1", "2"], ["3", "4"], ["5"]])
    source = make(tmp_path)
    recs = source.fetch({"keywords": ["Product Ops"]})
    assert asked == [1, 2, 3, 4]
    assert [r["external_id"] for r in recs] == ["1", "2", "3", "4", "5"]
    assert not source.page_limit_reached
    assert "page limit" not in capsys.readouterr().out


def test_dailyremote_says_so_when_the_page_limit_stops_a_search(tmp_path, monkeypatch, capsys):
    """A search still going at limits.max_pages_per_source stops there and the run says so."""
    asked = paged_site(monkeypatch, [["1"], ["2"], ["3"]])
    source = make(tmp_path, max_pages=2)
    recs = source.fetch({"keywords": ["Product Ops"]})
    assert asked == [1, 2]
    assert [r["external_id"] for r in recs] == ["1", "2"]
    assert source.page_limit_reached
    assert "page limit" in capsys.readouterr().out
    assert not source.fetch_completed   # may have more, older, jobs past the page limit


def test_dailyremote_reports_an_error_without_caching_the_partial_result(tmp_path, monkeypatch, capsys):
    """P035 (R10): a keyword that gets a 403, 404 or 429 is printed and listed as not fetched; the jobs
    already found by the other keywords are kept, the next keyword still runs, and the partial
    result is not cached."""
    def fake_get(url, params=None, **kwargs):
        if params["search"] == "Product Ops":
            return Resp(status_code=403)
        if params["page"] > 1:
            return Resp(status_code=302)
        return Resp([params["search"]])

    monkeypatch.setattr(dr.requests, "get", fake_get)
    source = make(tmp_path)
    recs = source.fetch({"keywords": ["Jira Administrator", "Product Ops", "Atlassian Consultant"]})
    assert [r["external_id"] for r in recs] == ["Jira Administrator", "Atlassian Consultant"]
    assert [(s["search"], s["reason"]) for s in source.searches_not_fetched] == [
        ("'Product Ops'", "error: HTTP 403 on page 1")]
    assert "search 'Product Ops' failed" in capsys.readouterr().out
    assert not list(tmp_path.glob("dailyremote*.json"))
    assert source.fetch_completed is False


def test_dailyremote_stops_paging_at_the_first_ad_older_than_the_last_run(tmp_path, monkeypatch, capsys):
    """P283 (R7): the list is asked sorted newest first (`sort_by=time`) and paging stops at the first
    ad older than the profile's last-run date; the ads kept are the ones since that date."""
    card = ('<article class="lst-card" data-id="{id}"><h2 class="lst-card__title">'
            '<a href="/remote-job/job-{id}">Job {id}</a></h2>'
            '<div class="lst-card__byline"><span>Acme</span><span class="lst-card__dot">&middot;</span>'
            '<span>{when}</span></div></article>')
    pages = [[card.format(id=1, when="1 hour ago"), card.format(id=2, when="3 days ago")],
             [card.format(id=3, when="10 days ago"), card.format(id=4, when="20 days ago")]]
    asked = []

    def fake_get(url, params=None, **kwargs):
        asked.append(params["page"])
        n = params["page"] - 1
        return Resp(status_code=302) if n >= len(pages) else Resp(html="".join(pages[n]))

    monkeypatch.setattr(dr.requests, "get", fake_get)
    source = make(tmp_path)
    source.since_date = date.today() - timedelta(days=7)
    recs = source.fetch({"keywords": ["Product Ops"]})
    assert [r["external_id"] for r in recs] == ["1", "2"]
    assert asked == [1, 2]           # paging stops once an older ad is met, no third page
    assert source.fetch_completed
    assert f"jobs from {source.since_date.isoformat()} (last complete run)" in capsys.readouterr().out


def test_dailyremote_asks_the_site_sorted_newest_first(tmp_path, monkeypatch):
    """The "Latest jobs" sort (`sort_by=time`) is sent on every request, so the list is read newest
    first and paging can stop at the last-run date."""
    asked = []

    def fake_get(url, params=None, **kwargs):
        asked.append(dict(params or {}))
        return Resp(status_code=302) if params["page"] > 1 else Resp(["1"])

    monkeypatch.setattr(dr.requests, "get", fake_get)
    make(tmp_path).fetch({"keywords": ["Product Ops"]})
    assert asked[0]["sort_by"] == "time"


def test_dailyremote_keeps_or_drops_by_country_and_distance(tmp_path):
    """P034 (R9): every job is remote (the board's own hybrid filter lists 0 jobs), and the country
    or place pill the card shows (e.g. "United States") is kept in the job's location, so the shared
    keep filter (S1/S3) already drops a job restricted to another country or too far from the
    profile's cities, and keeps a Spain or Barcelona job — with no word test of its own in the plugin."""
    source = make(tmp_path)
    source._defer_details = True
    profile = {"locations": ["Barcelona, Spain", "Remote"], "languages": ["en"]}
    cases = {
        "us_only": {"external_id": "1", "title": "A", "company_name": "ACME", "url": "u1",
                    "location": "United States", "date_text": "1 day ago", "summary": ""},
        "spain": {"external_id": "2", "title": "B", "company_name": "ACME", "url": "u2",
                  "location": "Spain", "date_text": "1 day ago", "summary": ""},
        "barcelona": {"external_id": "3", "title": "C", "company_name": "ACME", "url": "u3",
                      "location": "Barcelona", "date_text": "1 day ago", "summary": ""},
        "too_far": {"external_id": "4", "title": "D", "company_name": "ACME", "url": "u4",
                    "location": "Berlin, Germany", "date_text": "1 day ago", "summary": ""},
    }
    jobs = {name: source.normalize(raw) for name, raw in cases.items()}
    assert all(job["remote"] for job in jobs.values())
    assert {name: source._matches_profile(job, profile) for name, job in jobs.items()} == {
        "us_only": False, "spain": True, "barcelona": True, "too_far": False}


def test_dailyremote_stops_a_search_over_its_time_limit(tmp_path, monkeypatch, capsys):
    """P384 (R12, S18): a search still paging after limits.stop_search_after_seconds stops at its next
    page request; the jobs of the pages already read are kept, and the next keyword still runs."""
    clock = iter([0, 100, 100, 100, 1000] + [1100] * 20)
    monkeypatch.setattr(base.time, "monotonic", lambda: float(next(clock)))
    asked = []

    def fake_get(url, params=None, **kwargs):
        asked.append((params["search"], params["page"]))
        if params["page"] > 1:
            return Resp(status_code=302)
        return Resp([f"{params['search']}-1"])

    monkeypatch.setattr(dr.requests, "get", fake_get)
    source = DailyremoteSource(with_settings({"cache_dir": str(tmp_path),
                                              "waits": {"pause_between_requests_seconds": 0},
                                              "limits": {"stop_search_after_seconds": 300}}))
    recs = source.fetch({"keywords": ["Product Ops", "Scrum Master"]})
    assert asked == [("Product Ops", 1), ("Scrum Master", 1), ("Scrum Master", 2)]   # Product Ops page 2 never asked
    assert [r["external_id"] for r in recs] == ["Product Ops-1", "Scrum Master-1"]
    assert [s["search"] for s in source.searches_not_fetched] == ["'Product Ops'"]
    assert "search 'Product Ops' stopped after 300s" in capsys.readouterr().out
    assert source.fetch_completed is False


def test_dailyremote_saves_the_card_summary_as_the_description(tmp_path, monkeypatch):
    """The summary a job card shows is kept in the raw record and saved as the job's description; a card
    with no summary gives no description."""
    card = ('<article class="lst-card" data-id="{id}"><h2 class="lst-card__title"><a href="/remote-job/job-{id}">'
            'Job {id}</a></h2>{summary}</article>')
    page = (card.format(id="1", summary='<p class="lst-card__summary"> Facilitate Agile ceremonies\n and coach teams. </p>')
            + card.format(id="2", summary=""))

    def fake_get(url, params=None, **kwargs):
        return Resp(status_code=302) if params["page"] > 1 else Resp(html=page)

    monkeypatch.setattr(dr.requests, "get", fake_get)
    source = make(tmp_path)
    source._defer_details = True   # no job page loaded
    one, two = source.fetch({"keywords": ["Scrum Master"]})
    assert one["summary"] == "Facilitate Agile ceremonies and coach teams."
    assert source.normalize(one)["description"] == "Facilitate Agile ceremonies and coach teams."
    assert source.normalize(two)["description"] is None


def test_dailyremote_says_which_kind_of_answer_held_no_job(tmp_path, monkeypatch, capsys):
    """P562 (R10, S54): a search whose first page holds no job card says which kind of answer it was: the
    site's own "no results" box (the live page for "zqxwvjkp") is named so; a page with no job list and the
    site's check page ("Just a moment...", sent with a 403) are named so and listed as not fetched; a search
    with jobs is named nothing."""
    no_results = (Path(__file__).parent / "data" / "dailyremote" / "search_with_no_job.html").read_text("utf-8")
    check = '<!DOCTYPE html><html lang="en-US"><head><title>Just a moment...</title></head><body></body></html>'
    answers = {"Product Ops": Resp(["1"]), "zqxwvjkp": Resp(html=no_results),
               "Scrum Master": Resp(html="<html><body><h1>Down for maintenance</h1></body></html>"),
               "Jira Administrator": Resp(status_code=403, html=check)}

    def fake_get(url, params=None, **kwargs):
        return Resp(status_code=302) if params["page"] > 1 else answers[params["search"]]

    monkeypatch.setattr(dr.requests, "get", fake_get)
    source = make(tmp_path)
    recs = source.fetch({"keywords": list(answers)})
    assert [r["external_id"] for r in recs] == ["1"]
    assert source.empty_answers == [{"search": "'zqxwvjkp'", "kind": base.SITE_NO_RESULTS},
                                    {"search": "'Scrum Master'", "kind": base.NO_JOB_LIST},
                                    {"search": "'Jira Administrator'", "kind": base.REFUSAL_PAGE}]
    assert [(s["search"], s["reason"]) for s in source.searches_not_fetched] == [
        ("'Scrum Master'", f"error: {base.NO_JOB_LIST}"),
        ("'Jira Administrator'", f"error: HTTP 403 on page 1, {base.REFUSAL_PAGE}")]
    assert f"'zqxwvjkp': no job, {base.SITE_NO_RESULTS}" in capsys.readouterr().out


def test_a_job_type_in_the_byline_is_not_the_company(tmp_path, monkeypatch):
    """P638 (R13): the card's byline holds the job type and the date only (live: `<span>Full Time</span>`,
    `lst-card__posted`); the company is the job page's `.dj-company-card__name`, empty when it says hidden;
    a record saved by an earlier run with the job type as company gets the job page's company too."""
    card = ('<article class="lst-card" data-id="1"><h2 class="lst-card__title"><a href="/remote-job/job-1">Job 1</a>'
            '</h2><div class="lst-card__byline"><span>Full Time</span><span class="lst-card__dot">·</span>'
            '<span class="lst-card__posted" data-posted="53 mins ago"></span></div></article>')
    job_page = ['<aside><h2 class="dj-company-card__name">[Hidden Company]</h2></aside>']

    def fake_get(url, params=None, **kwargs):
        return Resp(status_code=302) if params["page"] > 1 else Resp(html=card)

    monkeypatch.setattr(dr.requests, "get", fake_get)
    monkeypatch.setattr(dr.DailyremoteSource, "_load_job_page", lambda self, url: Resp(html=job_page[0]))
    source = make(tmp_path)
    (raw,) = source.fetch({"keywords": ["Project Manager"]})
    assert source.normalize(raw)["company_name"] == ""
    job_page[0] = '<aside><h2 class="dj-company-card__name">Acme Corp</h2></aside>'
    assert make(tmp_path).normalize(raw)["company_name"] == "Acme Corp"
    assert make(tmp_path).normalize({**raw, "company_name": "Full Time"})["company_name"] == "Acme Corp"


def test_a_cards_date_is_read_from_its_data_posted(tmp_path, monkeypatch):
    """P623 (R7): the card's byline holds its date only in `data-posted` of `lst-card__posted` (live:
    `<span class="lst-card__posted" data-posted="4 hours ago"></span>`); the job gets that date, and paging
    stops at the first card older than `since`."""
    card = ('<article class="lst-card" data-id="{id}"><h2 class="lst-card__title"><a href="/remote-job/job-{id}">'
            'Job {id}</a></h2><div class="lst-card__byline"><span>Full Time</span><span class="lst-card__dot">·</span>'
            '<span class="lst-card__posted" data-posted="{when}"></span></div></article>')
    pages = [card.format(id=1, when="4 hours ago") + card.format(id=2, when="10 days ago"), card.format(id=3, when="1 hour ago")]
    asked = []

    def fake_get(url, params=None, **kwargs):
        asked.append(params["page"])
        n = params["page"] - 1
        return Resp(status_code=302) if n >= len(pages) else Resp(html=pages[n])

    monkeypatch.setattr(dr.requests, "get", fake_get)
    source = make(tmp_path)
    source.since_date = date.today() - timedelta(days=7)
    recs = source.fetch({"keywords": ["Project Manager"]})
    assert [r["external_id"] for r in recs] == ["1"]
    assert asked == [1]
    assert source.normalize(recs[0])["date_posted"] == date.today().isoformat()
