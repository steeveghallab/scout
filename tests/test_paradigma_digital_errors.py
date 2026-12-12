from conftest import with_settings
import discovery.base as base
import discovery.sources.passive.paradigma_digital as pd
from discovery.sources.passive.paradigma_digital import ParadigmaDigitalSource

_JOB = "https://www.paradigmadigital.com/empleo/ofertas/{}/"
_PAGE = ('<html><head><title>Job {0} - Paradigma</title></head><body><script type="application/ld+json">'
         '{{"@type": "JobPosting", "title": "x", "description": "d", "jobLocation": {{"address": {{}}}}}}</script></body></html>')

_SITEMAP = '<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{}</urlset>'
_EMPTY_LIST = '<html><body><article id="jobs-grid"><div class="grid pd-accordion"></div></article></body></html>'


class Resp:
    def __init__(self, text="", status_code=200):
        self.text, self.content, self.status_code, self.headers = text, text.encode(), status_code, {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise pd.requests.exceptions.HTTPError(f"{self.status_code} Client Error")


def make(tmp_path):
    return ParadigmaDigitalSource(with_settings({"cache_dir": str(tmp_path),
                                                 "waits": {"pause_between_requests_seconds": 0}}))


def site(monkeypatch, broken=()):
    """A fake site: sitemap with jobs a and b, listing page with an empty job grid; every url in `broken` answers 403."""
    def fake_get(url, **kwargs):
        if url in broken:
            return Resp(status_code=403)
        if url == pd._SITEMAP_URL:
            return Resp(_SITEMAP.format(_JOB.format("a") + " " + _JOB.format("b")))
        if url == pd._JOBS_URL:
            return Resp(_EMPTY_LIST)
        return Resp(_PAGE.format(url.rstrip("/").split("/")[-1]))

    monkeypatch.setattr(pd.requests, "get", fake_get)


def test_paradigma_digital_reports_a_failed_page(tmp_path, monkeypatch, capsys):
    """A refused job page and a refused list page are each printed and listed as not fetched; the other
    jobs are kept; the partial result is not saved as complete."""
    site(monkeypatch, broken={_JOB.format("b"), pd._JOBS_URL})
    source = make(tmp_path)
    recs = source.fetch({})
    assert [r["external_id"] for r in recs] == ["a"]
    assert sorted(s["search"] for s in source.searches_not_fetched) == [
        "job page " + _JOB.format("b"), "listing page"]
    assert all("403" in s["reason"] for s in source.searches_not_fetched)
    out = capsys.readouterr().out
    assert "listing page" in out and _JOB.format("b") in out
    assert make(tmp_path)._load_cache() is None


def test_paradigma_digital_reports_a_failed_sitemap(tmp_path, monkeypatch):
    """A refused sitemap is listed as not fetched, and the listing page is still read."""
    site(monkeypatch, broken={pd._SITEMAP_URL})
    source = make(tmp_path)
    source.fetch({})
    assert [s["search"] for s in source.searches_not_fetched] == ["sitemap"]


def test_paradigma_digital_saves_a_complete_fetch(tmp_path, monkeypatch):
    """With no error the fetch is saved."""
    site(monkeypatch)
    source = make(tmp_path)
    assert len(source.fetch({})) == 2
    assert source.searches_not_fetched == []
    assert len(make(tmp_path)._load_cache()) == 2


def test_paradigma_digital_spaces_its_requests_as_the_wait_list_says(tmp_path, monkeypatch):
    """The sitemap, the listing page, then each job page, on the same host: each request waits the source's
    wait_seconds."""
    now = [1000.0]
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(base.time, "sleep", lambda seconds: now.__setitem__(0, now[0] + seconds))
    asked = []
    site(monkeypatch)
    plain_get = pd.requests.get
    monkeypatch.setattr(pd.requests, "get", lambda url, **kw: (asked.append(now[0]), plain_get(url, **kw))[1])
    source = ParadigmaDigitalSource(with_settings({"cache_dir": str(tmp_path),
                                                   "sources": {"paradigma_digital": {"wait_seconds": 10}}}))
    source.fetch({})
    assert asked == [1000, 1010, 1020, 1030]


def test_paradigma_digital_stops_a_search_over_its_time_limit(tmp_path, monkeypatch, capsys):
    """A search past limits.stop_search_after_seconds before its request sends no request, is printed and
    listed as not fetched; the next search still runs and the fetch is not cached."""
    clock = iter(range(0, 10**6, 1000))
    monkeypatch.setattr(base.time, "monotonic", lambda: float(next(clock)))
    asked = []
    monkeypatch.setattr(pd.requests, "get", lambda url, **kw: asked.append(url))
    source = ParadigmaDigitalSource(with_settings({"cache_dir": str(tmp_path),
                                                   "limits": {"stop_search_after_seconds": 300}}))
    assert source.fetch({}) == []
    assert asked == []
    assert [s["search"] for s in source.searches_not_fetched] == ["sitemap", "listing page"]
    assert "search sitemap stopped after 300s" in capsys.readouterr().out
    assert make(tmp_path)._load_cache() is None


def test_a_fetch_that_read_every_page_is_marked_complete(tmp_path, monkeypatch):
    """Every page read: complete, so the profile's last-run day is saved. A page that failed, or the fetch
    stopped at max_jobs_per_source before the last job page: not complete."""
    site(monkeypatch)
    source = make(tmp_path)
    source.fetch({})
    assert source.fetch_completed is True

    site(monkeypatch, broken={_JOB.format("b")})
    failed = make(tmp_path / "failed")
    failed.fetch({})
    assert failed.fetch_completed is False

    site(monkeypatch)
    capped = make(tmp_path / "capped")
    capped._profile = {"max_jobs_per_source": 1}
    capped.enough_jobs = lambda records: len(records) >= 1
    assert len(capped.fetch({})) == 1
    assert capped.fetch_completed is False


def test_paradigma_digital_loads_job_pages_with_the_shared_loader(tmp_path, monkeypatch):
    """A job page answered with a 429 is retried once by the shared loader (base.py) and the job is kept with
    the title of the page's <title>, the city and region of its JSON-LD, and its date."""
    page = ('<html><head><title>Systems Cloud Engineer - Paradigma</title></head><body>'
            '<script type="application/ld+json">{"@type": "JobPosting", "title": "Systems Cloud", '
            '"description": "line one\nline two", "datePosted": "2026-05-01T10:00:00+02:00", "jobLocation": '
            '{"address": {"addressLocality": "Pozuelo", "addressRegion": "Madrid"}}}</script></body></html>')
    answers = {"n": 0}
    slept = []

    def fake_get(url, **kwargs):
        if url == pd._SITEMAP_URL:
            return Resp(_SITEMAP.format(_JOB.format("a")))
        if url == pd._JOBS_URL:
            return Resp(_EMPTY_LIST)
        answers["n"] += 1
        return Resp(status_code=429) if answers["n"] == 1 else Resp(page)

    monkeypatch.setattr(pd.requests, "get", fake_get)
    monkeypatch.setattr(base.time, "sleep", slept.append)
    recs = make(tmp_path).fetch({})
    assert answers["n"] == 2 and slept == [make(tmp_path).retry_wait_seconds()]
    assert [(d["title"], d["location"], d["remote"], d["date_posted"][:10]) for d in (r["detail"] for r in recs)] == [
        ("Systems Cloud Engineer", "Pozuelo, Madrid", False, "2026-05-01")]


def test_a_sitemap_or_listing_page_with_no_job_says_which_kind_of_answer_it_was(tmp_path, monkeypatch, capsys):
    """P590 (R10, S54): a sitemap with no <urlset> and a listing page with no job grid (id="jobs-grid") are each
    named a page with no job list and their search is not fetched; a sitemap with no job url and a job grid with
    no job are named nothing (the site has no "no results" text and no check page); the jobs of the other search
    are kept."""
    def fake_get(url, **kwargs):
        if url == pd._SITEMAP_URL:
            return Resp("<html><body>Mantenimiento</body></html>")
        if url == pd._JOBS_URL:
            return Resp('<html><body><p>Mantenimiento</p></body></html>')
        return Resp(_PAGE.format("a"))

    monkeypatch.setattr(pd.requests, "get", fake_get)
    no_list = make(tmp_path / "a")
    assert no_list.fetch({}) == []
    assert no_list.empty_answers == [{"search": "sitemap", "kind": base.NO_JOB_LIST},
                                     {"search": "listing page", "kind": base.NO_JOB_LIST}]
    assert [(s["search"], s["reason"]) for s in no_list.searches_not_fetched] == [
        ("sitemap", "error: " + base.NO_JOB_LIST), ("listing page", "error: " + base.NO_JOB_LIST)]
    assert no_list.fetch_completed is False
    assert "sitemap: no job, page with no job list" in capsys.readouterr().out

    def no_job(url, **kwargs):
        return Resp(_SITEMAP.format("") if url == pd._SITEMAP_URL else _EMPTY_LIST)

    monkeypatch.setattr(pd.requests, "get", no_job)
    empty = make(tmp_path / "b")
    assert empty.fetch({}) == []
    assert empty.empty_answers == [] and empty.searches_not_fetched == []

    site(monkeypatch)
    with_jobs = make(tmp_path / "c")
    assert len(with_jobs.fetch({})) == 2
    assert with_jobs.empty_answers == []
