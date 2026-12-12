import json
from datetime import date, timedelta

from bs4 import BeautifulSoup

from conftest import with_settings
import discovery.sources.passive.weworkremotely as wwr
from discovery.sources.passive.weworkremotely import WeworkremotelySource

KEYWORDS = ["Jira Administrator", "Product Ops", "Atlassian Consultant"]

AD_CARD = ('<li class="feature feature--ad new-listing-container listing-ad">'
           '<a class="listing-ad-url" href="/listing_ads/13/click">Ad</a></li>')


def card(slug, title="Job", company="Acme", age="17d", tags=("Full-Time", "Anywhere in the World")):
    cats = "".join(f'<p class="new-listing__categories__category"> {t} </p>' for t in tags)
    return (f'<li class=" new-listing-container feature " data-category="3">'
            f'<div class="tooltip--flag-logo"><a href="/company/{company.lower()}">logo</a></div>'
            f'<a class="listing-link--unlocked" href="/remote-jobs/{slug}"><div class=" new-listing ">'
            f'<div class="new-listing__header"><h3 class="new-listing__header__title">'
            f'<span class="new-listing__header__title__text">{title}</span></h3>'
            f'<div class=" new-listing__header__icons "><p class="new-listing__header__icons__date"> {age} </p></div></div>'
            f'<p class="new-listing__company-name"> {company} </p>'
            f'<p class="new-listing__company-headquarters"><span class="new-listing__company-headquarters__label">'
            f'HQ:</span> United States </p>'
            f'<div class="new-listing__categories">'
            f'<p class="new-listing__categories__category new-listing__categories__category--featured">Featured</p>'
            f'{cats}</div></div></a></li>')


class Resp:
    status_code = 200
    headers: dict = {}

    def __init__(self, html="", status_code=200):
        self.text, self.status_code = html, status_code
        self.content = html.encode()

    def raise_for_status(self):
        if self.status_code >= 400:
            raise wwr.requests.exceptions.HTTPError(f"{self.status_code} Client Error")


def page(*cards):
    return Resp(f'<html><body><section class="jobs"><ul>{AD_CARD}{"".join(cards)}</ul></section></body></html>')


def make(tmp_path, **limits):
    return WeworkremotelySource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                                               "limits": {"max_pages_per_source": 20, **limits}}))


def test_weworkremotely_searches_every_profile_keyword(tmp_path, monkeypatch):
    """P266 (R1): one search per profile keyword, sent as the site's search box sends it; no feed or category
    written in the code. A job found by two keywords is kept once; an ad card is not a job."""
    asked = []

    def fake_get(url, params=None, **kwargs):
        asked.append((url, dict(params or {})))
        slug = params["term"].lower().replace(" ", "-")
        return page(card("acme-shared"), card(f"acme-{slug}"))

    monkeypatch.setattr(wwr.requests, "get", fake_get)
    source = make(tmp_path)
    recs = source.fetch({"keywords": KEYWORDS})
    assert asked == [("https://weworkremotely.com/remote-jobs/search", {"term": k}) for k in KEYWORDS]
    assert not any(url.endswith(".rss") for url, _ in asked)
    assert [r["url"] for r in recs] == ["https://weworkremotely.com/remote-jobs/acme-shared",
                                        "https://weworkremotely.com/remote-jobs/acme-jira-administrator",
                                        "https://weworkremotely.com/remote-jobs/acme-product-ops",
                                        "https://weworkremotely.com/remote-jobs/acme-atlassian-consultant"]


def test_weworkremotely_reads_each_search_whole_in_one_request(tmp_path, monkeypatch, capsys):
    """P267 (R5): the site lists every match of a search on one page (its page=2 repeats page 1), so a search is
    one request with no page number; every card of it is kept, the fetch is complete and no page limit is
    reported."""
    asked = []

    def fake_get(url, params=None, **kwargs):
        asked.append(dict(params or {}))
        return page(*(card(f"acme-{i}") for i in range(60)))

    monkeypatch.setattr(wwr.requests, "get", fake_get)
    source = make(tmp_path, max_pages_per_source=1)
    recs = source.fetch({"keywords": ["Product Ops"]})
    assert asked == [{"term": "Product Ops"}]
    assert len(recs) == 60
    assert source.fetch_completed and not source.page_limit_reached
    assert "page limit" not in capsys.readouterr().out


def test_weworkremotely_runs_each_keyword_as_its_own_time_limited_search(tmp_path, monkeypatch, capsys):
    """P427 (R12): each keyword is one search through the shared time-limited step: a keyword still running past
    limits.stop_search_after_seconds is stopped and printed, the next keywords run, and the fetch is not complete."""
    clock = iter([0])   # the first search starts at 0; its request comes at 100, past its limit
    monkeypatch.setattr("discovery.base.time.monotonic", lambda: float(next(clock, 100)))
    monkeypatch.setattr(wwr.requests, "get", lambda url, params=None, **kwargs: page(card(params["term"].replace(" ", "-"))))
    whats = []
    original = WeworkremotelySource.run_search
    monkeypatch.setattr(WeworkremotelySource, "run_search",
                        lambda self, what, search, **kw: whats.append(what) or original(self, what, search, **kw))
    source = make(tmp_path, stop_search_after_seconds=50)
    recs = source.fetch({"keywords": KEYWORDS})
    assert whats == [f"'{k}'" for k in KEYWORDS]
    assert [s["search"] for s in source.searches_not_fetched] == ["'Jira Administrator'"]
    assert "search 'Jira Administrator' stopped after 50s" in capsys.readouterr().out
    assert [r["title"] for r in recs] == ["Job", "Job"]
    assert not source.fetch_completed


def test_weworkremotely_reports_a_failed_keyword_and_runs_the_next(tmp_path, monkeypatch, capsys):
    """R10: a keyword whose search answers an error is printed and listed not fetched; the other keywords still run,
    and the partial result is neither complete nor cached."""
    def fake_get(url, params=None, **kwargs):
        if params["term"] == "Product Ops":
            return Resp(status_code=403)
        return page(card(params["term"].replace(" ", "-")))

    monkeypatch.setattr(wwr.requests, "get", fake_get)
    source = make(tmp_path)
    recs = source.fetch({"keywords": KEYWORDS})
    assert [r["url"].rsplit("/", 1)[1] for r in recs] == ["Jira-Administrator", "Atlassian-Consultant"]
    assert [s["search"] for s in source.searches_not_fetched] == ["'Product Ops'"]
    assert "search 'Product Ops' failed" in capsys.readouterr().out
    assert not source.fetch_completed
    assert not list(tmp_path.glob("weworkremotely*.json"))


def test_weworkremotely_reads_a_job_card(tmp_path):
    """A card gives its title, company, places (flag left out, several joined by ";"), salary band ("or more": no
    maximum), contract type and badges as tags, and its age as a date through the shared reader (P326); the card is
    kept whole and the job keeps its full address as its id."""
    html = card("airbnb-senior-manager", title="Senior Manager, Quality", company="Airbnb", age="17d",
                tags=("Top 100", "Full-Time", "$100,000 or more USD", "🇨🇦 Canada", "🇺🇸 United States of America"))
    source = make(tmp_path)
    raw = source._read_cards(html)[0]
    source._defer_details = True   # the list's own data only: no job page
    job = source.normalize(raw)
    url = "https://weworkremotely.com/remote-jobs/airbnb-senior-manager"
    assert (job["external_id"], job["url"], job["title"], job["company_name"]) == (
        url, url, "Senior Manager, Quality", "Airbnb")
    assert job["location"] == "Canada; United States of America"
    assert (job["salary_min"], job["salary_max"], job["salary_currency"]) == (100000, None, "USD")
    assert job["tags"] == ["Featured", "Top 100", "Full-Time"]
    assert job["date_posted"] == (date.today() - timedelta(days=17)).isoformat()
    assert job["remote"] is True
    assert job["raw_data"]["card"] == str(BeautifulSoup(html, "lxml").select_one("li"))
    assert job["raw_data"]["headquarters"] == "United States"


def test_weworkremotely_takes_the_description_and_date_from_the_job_page(tmp_path, monkeypatch):
    """The card has no description: a kept job's page is loaded once through the shared loader, its JSON-LD
    description is the description, its JobPosting is kept in raw_data["job_page"], and a card that says "New" gets
    the page's date."""
    posting = {"@type": "JobPosting", "title": "Product Ops Lead", "datePosted": "2026-10-29 17:03:22 UTC",
               "description": "&lt;p&gt;" + "Run product operations for a remote team. " * 3 + "&lt;/p&gt;"}
    job_html = f'<html><script type="application/ld+json">{json.dumps(posting)}</script></html>'

    def fake_get(url, params=None, **kwargs):
        return Resp(job_html) if "/remote-jobs/acme-" in url else page(card("acme-product-ops", title="Product Ops Lead",
                                                                            age="New"))

    monkeypatch.setattr(wwr.requests, "get", fake_get)
    monkeypatch.setattr(WeworkremotelySource, "_matches_profile", lambda self, job, profile: True)
    [job] = make(tmp_path).run({"keywords": ["Product Ops"], "languages": ["en"]})
    assert job["description"].startswith("Run product operations for a remote team.")
    assert job["raw_data"]["job_page"] == posting
    assert job["date_posted"] == "2026-10-29"


def test_weworkremotely_asks_only_for_jobs_since_the_last_run(tmp_path, monkeypatch):
    """P268 (R7): each search sends the site's smallest "posted in the past" choice that reaches the last complete
    run's day; a first run (one month back) or a day older than two weeks sends no date filter."""
    asked = []
    monkeypatch.setattr(wwr.requests, "get",
                        lambda url, params=None, **kwargs: asked.append(dict(params or {})) or page(card("acme-1")))
    for since, sort in [(date.today(), "Past 24 Hours"), (date.today() - timedelta(days=1), "Past Week"),
                        (date.today() - timedelta(days=10), "Past 2 Weeks"), (None, None),
                        (date.today() - timedelta(days=20), None)]:
        asked.clear()
        source = make(tmp_path / str(since))   # its own cache folder: no case reads another's saved results
        source.since_date = since
        source.fetch({"keywords": ["Product Ops", "Jira Administrator"]})
        expected = {"sort": sort} if sort else {}
        assert asked == [{"term": "Product Ops", **expected}, {"term": "Jira Administrator", **expected}], since


def test_a_weworkremotely_search_with_no_job_says_why(tmp_path, monkeypatch):
    """P606 (R10): an answer with no job card is named from the site's own marks: its "no results" text, a page
    with no job card, or Cloudflare's check page (header cf-mitigated: challenge, sent with a 403); the last two
    are listed not fetched. A search with jobs is named nothing."""
    from discovery import base
    no_results = Resp('<html><p>There aren&rsquo;t any jobs that match your search.</p></html>')
    check_page = Resp("<html><title>Just a moment...</title></html>", status_code=403)
    check_page.headers = {"cf-mitigated": "challenge"}
    answers = {"zqxwvjkp": no_results, "Jira": Resp("<html>another page</html>"), "Atlassian": check_page,
               "Product Ops": page(card("a1"))}
    monkeypatch.setattr(wwr.requests, "get", lambda url, params=None, **kw: answers[params["term"]])
    source = make(tmp_path)
    recs = source.fetch({"keywords": ["zqxwvjkp", "Jira", "Atlassian", "Product Ops"]})

    assert [r["url"].rsplit("/", 1)[1] for r in recs] == ["a1"]
    assert source.empty_answers == [{"search": "'zqxwvjkp'", "kind": base.SITE_NO_RESULTS},
                                    {"search": "'Jira'", "kind": base.NO_JOB_LIST},
                                    {"search": "'Atlassian'", "kind": base.REFUSAL_PAGE}]
    assert [s["search"] for s in source.searches_not_fetched] == ["'Jira'", "'Atlassian'"]
