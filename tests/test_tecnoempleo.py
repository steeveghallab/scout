"""P241: tecnoempleo searches each profile keyword with the site's own search (?te=<keyword>).
Fake site, no network."""
import json

import requests

from conftest import with_settings
from discovery.sources.passive import tecnoempleo


class _Response:
    status_code = 200

    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        pass


def _page(job_ids):
    cards = "".join(f'<div><h3><a href="https://www.tecnoempleo.com/job/rf-{i}">job {i}</a></h3></div>'
                    for i in job_ids)
    return _Response(f"<html><body>{cards}</body></html>")


# Each keyword: 2 pages of jobs, then an empty page. Job "ab" is found by both keywords.
SITE = {
    ("administrativa", 1): ["a1", "ab"], ("administrativa", 2): ["a2"],
    ("recursos humanos", 1): ["c1", "ab"], ("recursos humanos", 2): ["c2"],
}


def test_tecnoempleo_searches_each_profile_keyword(monkeypatch, tmp_path):
    searches = []

    def fake_get(url, params=None, **kwargs):
        assert url == tecnoempleo._SEARCH_URL
        params = params or {}
        key = (params.get("te"), params.get("pagina", 1))
        searches.append(key)
        return _page(SITE.get(key, []))

    monkeypatch.setattr(requests, "get", fake_get)
    source = tecnoempleo.TecnoempleoSource(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 5},
                                                          "waits": {"pause_between_requests_seconds": 0}}))
    records = source.fetch({"_name": "SG_test", "keywords": ["administrativa", "recursos humanos"]})

    assert searches == [("administrativa", 1), ("administrativa", 2), ("administrativa", 3),
                        ("recursos humanos", 1), ("recursos humanos", 2), ("recursos humanos", 3)]
    assert sorted(r["external_id"] for r in records) == ["a1", "a2", "ab", "c1", "c2"]


class _Answer(_Response):
    def __init__(self, status, text=""):
        super().__init__(text)
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} Client Error")


def _source(tmp_path):
    return tecnoempleo.TecnoempleoSource(with_settings({
        "cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 5, "stop_search_after_seconds": 300},
        "waits": {"pause_between_requests_seconds": 0}}))


def test_a_failed_tecnoempleo_search_is_listed_and_not_cached(monkeypatch, tmp_path, capsys):
    """P245 (R10): a 403 on page 2 and a 404 on page 1 are errors: the search is printed and listed as not
    fetched, the jobs of its pages read kept, nothing cached; a 404 past page 1 is the site's end of the list."""
    answers = {("a", 1): _page(["a1"]), ("a", 2): _Answer(403),
               ("b", 1): _Answer(404),
               ("c", 1): _page(["c1"]), ("c", 2): _Answer(404, "<html>no page</html>")}
    monkeypatch.setattr(requests, "get", lambda url, params=None, **kw: answers[(params["te"], params.get("pagina", 1))])
    source = _source(tmp_path)
    records = source.fetch({"_name": "SG_test", "keywords": ["a", "b", "c"]})

    assert sorted(r["external_id"] for r in records) == ["a1", "c1"]
    assert [s["search"] for s in source.searches_not_fetched] == ["'a'", "'b'"]
    assert not list(tmp_path.glob("tecnoempleo*.json"))
    out = capsys.readouterr().out
    assert "search 'a' failed, error: 403 Client Error" in out and "search 'b' failed, error: 404" in out


def test_a_tecnoempleo_search_over_its_time_limit_is_stopped_and_the_next_one_runs(monkeypatch, tmp_path, capsys):
    """P423 (R12): a keyword still being read after limits.stop_search_after_seconds stops at its next page,
    is printed and listed as not fetched, its jobs dropped; the next keyword runs."""
    from discovery import base
    now = [1000.0]
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])
    answers = {("slow", 1): _page(["5a1"]), ("b", 1): _page(["b1"]), ("b", 2): _page([])}

    def fake_get(url, params=None, **kw):
        now[0] += 400 if params["te"] == "slow" else 1
        return answers[(params["te"], params.get("pagina", 1))]

    monkeypatch.setattr(requests, "get", fake_get)
    source = _source(tmp_path)
    records = source.fetch({"_name": "SG_test", "keywords": ["slow", "b"]})

    assert [r["external_id"] for r in records] == ["b1"]
    assert [s["search"] for s in source.searches_not_fetched] == ["'slow'"]
    assert "search 'slow' stopped after 300s" in capsys.readouterr().out


_JOB_PAGE = ('<html><script type="application/ld+json">{"@type": "JobPosting", "title": "job",'
             ' "description": "<p>The full ad</p>", "jobLocationType": "TELECOMMUTE", "jobLocation": {"@type": "Place",'
             ' "address": {"addressLocality": "Madrid", "addressCountry": "ES"}}}</script></html>')


def test_a_remote_tecnoempleo_job_gets_the_city_of_its_job_page(monkeypatch, tmp_path):
    """P490 (R13): the list shows "100% remoto" with no city; the job page loaded for the description gives it (no
    extra request), kept in raw_data["detail"]. A job saved by an earlier run without that detail has its page
    loaded again; one saved with it is not. A hybrid job keeps its list place."""
    new, old, known, hybrid = (f"https://www.tecnoempleo.com/job/rf-{i}" for i in ("a1", "b2", "c3", "d4"))
    saved = tmp_path / "jobs_master.json"
    saved.write_text(json.dumps([{"url": old, "description": "saved ad", "raw_data": {}},
                                 {"url": known, "description": "saved ad", "raw_data": {"detail": {"city": "Sevilla"}}}]))
    loaded = []

    def fake_get(url, **kwargs):
        loaded.append(url)
        return _Response(_JOB_PAGE)

    monkeypatch.setattr(requests, "get", fake_get)
    source = tecnoempleo.TecnoempleoSource(with_settings({"cache_dir": str(tmp_path), "known_jobs_files": [str(saved)]}))
    remote = {"title": "job", "location": "100% remoto", "remote": True}
    jobs = {url: source.normalize({**remote, "url": url}) for url in (new, old, known)}
    jobs[hybrid] = source.normalize({"title": "job", "location": "Barcelona (Híbrido)", "remote": False, "url": hybrid})

    assert loaded == [new, old, hybrid]
    assert [jobs[u]["location"] for u in (new, old, known, hybrid)] == [
        "Madrid (remote)", "Madrid (remote)", "Sevilla (remote)", "Barcelona (hybrid)"]
    assert jobs[new]["raw_data"]["detail"]["city"] == "Madrid"
    assert jobs[new]["description"] == "The full ad"


def test_a_tecnoempleo_search_stopped_by_the_page_limit_says_so(monkeypatch, tmp_path, capsys):
    """P242 (R5): a search whose last page read is limits.max_pages_per_source, still full, marks the page limit
    reached and prints it; a search that ends on an empty page before the limit does not."""
    full = {("many", 1): _page(["e1"]), ("many", 2): _page(["e2"])}
    monkeypatch.setattr(requests, "get", lambda url, params=None, **kw: full.get((params["te"], params.get("pagina", 1)),
                                                                                  _page(["e3"])))
    source = tecnoempleo.TecnoempleoSource(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 2},
                                                          "waits": {"pause_between_requests_seconds": 0}}))
    records = source.fetch({"_name": "SG_test", "keywords": ["many"]})

    assert [r["external_id"] for r in records] == ["e1", "e2"]
    assert source.page_limit_reached
    assert "stopped at the page limit (limits.max_pages_per_source=2)" in capsys.readouterr().out

    few = {("few", 1): _page(["f1"])}
    monkeypatch.setattr(requests, "get", lambda url, params=None, **kw: few.get((params["te"], params.get("pagina", 1)),
                                                                                 _page([])))
    source = tecnoempleo.TecnoempleoSource(with_settings({"cache_dir": str(tmp_path / "few"),
                                                          "limits": {"max_pages_per_source": 2},
                                                          "waits": {"pause_between_requests_seconds": 0}}))
    assert [r["external_id"] for r in source.fetch({"_name": "SG_test", "keywords": ["few"]})] == ["f1"]
    assert not source.page_limit_reached
    assert "page limit" not in capsys.readouterr().out


def test_a_tecnoempleo_fetch_is_complete_only_when_every_page_was_read(monkeypatch, tmp_path):
    """P243 (R7): the site has no usable "published since" filter, so every page is read; the fetch is marked
    complete only when every search ended on its last page, not at the page limit, at max_jobs_per_source or
    after a failed search."""
    def fetched(site, keywords, max_pages=5, enough=None):
        monkeypatch.setattr(requests, "get", lambda url, params=None, **kw: site.get((params["te"], params.get("pagina", 1)),
                                                                                      _page([])))
        source = tecnoempleo.TecnoempleoSource(with_settings({
            "cache_dir": str(tmp_path / "_".join(keywords)), "limits": {"max_pages_per_source": max_pages},
            "waits": {"pause_between_requests_seconds": 0}}))
        if enough:
            source.enough_jobs = enough
        source.fetch({"_name": "SG_test", "keywords": keywords})
        return source.fetch_completed

    site = {key: _page(ids) for key, ids in SITE.items()}
    assert fetched(site, ["administrativa", "recursos humanos"])
    assert not fetched({("many", 1): _page(["e1"]), ("many", 2): _page(["e2"])}, ["many"], max_pages=2)
    assert not fetched(site, ["administrativa", "recursos humanos"], enough=lambda records: bool(records))
    assert not fetched({("a", 1): _page(["a1"]), ("a", 2): _Answer(403)}, ["a", "b"])


def test_the_work_mode_is_read_by_the_shared_reader(monkeypatch, tmp_path):
    """P244 (R9): the card's work mode ("100% remoto", "(Híbrido)", "(Presencial)") and the title are read by the shared
    work_mode(), and the shared keep filter decides: a hybrid or on-site job far from the profile's cities is dropped,
    a remote job is kept. A title saying remote makes the job remote, its list place then its city."""
    page = _Response('<html><script type="application/ld+json">{"@type": "JobPosting", "description": "ad"}</script></html>')
    monkeypatch.setattr(requests, "get", lambda url, **kwargs: page)
    source = _source(tmp_path)
    profile = {"locations": ["Barcelona, Spain", "Remote"], "languages": ["es"]}
    cards = {"bcn": ("job", "Barcelona (Híbrido)"), "mad": ("job", "Madrid (Híbrido)"), "remote": ("job", "100% remoto"),
             "onsite": ("job", "Madrid (Presencial)"), "title": ("Full Stack Developer (Remoto)", "Madrid (Híbrido)")}
    jobs = {key: source.normalize({"title": title, "location": location, "url": f"https://www.tecnoempleo.com/job/rf-{key}"})
            for key, (title, location) in cards.items()}

    assert {key: (job["remote"], job["tags"], job["location"]) for key, job in jobs.items()} == {
        "bcn": (False, ["hybrid"], "Barcelona (hybrid)"), "mad": (False, ["hybrid"], "Madrid (hybrid)"),
        "remote": (True, ["remote"], "100% remoto"), "onsite": (False, [], "Madrid (Presencial)"),
        "title": (True, ["remote"], "Madrid (remote)")}
    assert {key for key, job in jobs.items() if source._matches_profile(job, profile)} == {"bcn", "remote", "title"}


def test_a_remote_job_is_kept_or_dropped_by_the_countries_its_job_page_requires(monkeypatch, tmp_path):
    """P244 (R9, §3): the job page names the countries applicants must live in (applicantLocationRequirements); they
    follow the remote job's place, so the shared keep filter keeps a job open to Spain and drops one for Portugal only."""
    def page(countries):
        need = ", ".join(f'{{"@type": "Country", "name": "{c}"}}' for c in countries)
        return _Response('<html><script type="application/ld+json">{"@type": "JobPosting", "description": "ad",'
                         ' "jobLocationType": "TELECOMMUTE", "applicantLocationRequirements": [' + need + '],'
                         ' "jobLocation": {"@type": "Place", "address": {"addressLocality": "Madrid"}}}</script></html>')
    pages = {"https://www.tecnoempleo.com/job/rf-es": page(["Spain"]), "https://www.tecnoempleo.com/job/rf-pt": page(["Portugal"]),
             "https://www.tecnoempleo.com/job/rf-none": page([])}
    monkeypatch.setattr(requests, "get", lambda url, **kwargs: pages[url])
    source = _source(tmp_path)
    profile = {"locations": ["Barcelona, Spain", "Remote"], "languages": ["es"]}
    jobs = {url: source.normalize({"title": "job", "location": "100% remoto", "url": url}) for url in pages}

    assert [job["location"] for job in jobs.values()] == ["Madrid (remote), Spain", "Madrid (remote), Portugal", "Madrid (remote)"]
    assert [source._matches_profile(job, profile) for job in jobs.values()] == [True, False, True]
