"""P241: tecnoempleo searches each profile keyword with the site's own search (?te=<keyword>).
Fake site, no network."""
import json

import requests

from conftest import with_settings
from discovery.sources.passive import tecnoempleo


class _Response:
    status_code = 200
    headers = {"Content-Type": "text/html; charset=utf-8"}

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


_AD = "The full ad: the tasks, the team, the salary and how to apply."
_JOB_PAGE = ('<html><script type="application/ld+json">{"@type": "JobPosting", "title": "job",'
             f' "description": "<p>{_AD}</p>",'
             ' "jobLocationType": "TELECOMMUTE", "jobLocation": {"@type": "Place",'
             ' "address": {"addressLocality": "Madrid", "addressCountry": "ES"}}}</script></html>')


def test_a_remote_tecnoempleo_job_gets_the_city_of_its_job_page(monkeypatch, tmp_path):
    """P490 (R13): the list shows "100% remoto" with no city; the job page loaded for the description gives it (no
    extra request), kept in raw_data["detail"]. The page is loaded on every run (P497), so a job saved by an earlier
    run, with or without that detail, gets it from the page again. A hybrid job keeps its list place."""
    new, old, known, hybrid = (f"https://www.tecnoempleo.com/job/rf-{i}" for i in ("a1", "b2", "c3", "d4"))
    saved = tmp_path / "jobs_master.json"
    saved.write_text(json.dumps([{"url": old, "description": "saved ad", "raw_data": {}},
                                 {"url": known, "description": "saved ad", "raw_data": {"detail": {"city": "Sevilla"}}}]))
    loaded = []

    def fake_get(url, **kwargs):
        loaded.append(url)
        return _Response(_JOB_PAGE)

    monkeypatch.setattr(requests, "get", fake_get)
    source = tecnoempleo.TecnoempleoSource(with_settings({"cache_dir": str(tmp_path), "known_jobs_files": [str(saved)],
                                                          "waits": {"pause_between_requests_seconds": 0}}))
    remote = {"title": "job", "location": "100% remoto", "remote": True}
    jobs = {url: source.normalize({**remote, "url": url}) for url in (new, old, known)}
    jobs[hybrid] = source.normalize({"title": "job", "location": "Barcelona (Híbrido)", "remote": False, "url": hybrid})

    assert loaded == [new, old, known, hybrid]
    assert [jobs[u]["location"] for u in (new, old, known, hybrid)] == [
        "Madrid (remote)", "Madrid (remote)", "Madrid (remote)", "Barcelona (hybrid)"]
    assert jobs[new]["raw_data"]["detail"]["city"] == "Madrid"
    assert jobs[new]["description"] == _AD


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
    a remote job is kept. A card saying hybrid makes the job hybrid, even when its title says remote (V41)."""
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
        "title": (False, ["hybrid"], "Madrid (hybrid)")}
    assert {key for key, job in jobs.items() if source._matches_profile(job, profile)} == {"bcn", "remote"}


def test_a_job_listed_as_remote_whose_ad_names_a_set_place_all_week_is_on_site(monkeypatch, tmp_path):
    """P642 (R9): a "100% remoto" card whose ad says the job is at a set place all week is on-site, in its job page's
    town ("España" without one), so it is dropped when far. Nothing else of the ad changes a remote card (P244)."""
    def page(ad, town="Madrid"):
        return _Response('<html><script type="application/ld+json">' + json.dumps({
            "@type": "JobPosting", "description": ad,
            "jobLocation": {"@type": "Place", "address": {"addressLocality": town}}}) + "</script></html>")
    week = "El trabajo es en las instalaciones del cliente cinco días a la semana."
    pages = {"madrid": page(week), "no_town": page(week, ""), "remote": page("Buscamos un perfil para el equipo."),
             "hybrid_word": page("Trabajo con modelo híbrido de datos.")}
    monkeypatch.setattr(requests, "get", lambda url, **kwargs: pages[url.rsplit("rf-", 1)[1]])
    source = _source(tmp_path)
    jobs = {key: source.normalize({"title": "job", "location": "100% remoto", "url": f"https://www.tecnoempleo.com/job/rf-{key}"})
            for key in pages}

    assert {key: (job["remote"], job["tags"], job["location"]) for key, job in jobs.items()} == {
        "madrid": (False, [], "Madrid"), "no_town": (False, [], "España"),
        "remote": (True, ["remote"], "Madrid (remote)"), "hybrid_word": (True, ["remote"], "Madrid (remote)")}
    profile = {"locations": ["Barcelona, Spain", "Remote"], "languages": ["es"]}
    assert not source._matches_profile(jobs["madrid"], profile)


def test_a_tecnoempleo_job_titled_remote_stays_remote_when_its_ad_says_trabajo_presencial(monkeypatch, tmp_path):
    """P660 (R9): the ad's "trabajo presencial" wins over a "100% remoto" card, not over a title saying remote."""
    page = _Response('<html><script type="application/ld+json">' + json.dumps({
        "@type": "JobPosting", "description": "Trabajo presencial en las oficinas de Madrid.",
        "jobLocation": {"@type": "Place", "address": {"addressLocality": "Madrid"}}}) + "</script></html>")
    monkeypatch.setattr(requests, "get", lambda url, **kwargs: page)
    source = _source(tmp_path)
    jobs = [source.normalize({"title": title, "location": "100% remoto", "url": f"https://www.tecnoempleo.com/job/rf-{i}"})
            for i, title in enumerate(("Gestor", "Gestor (Remoto)"))]

    assert [(job["remote"], job["location"]) for job in jobs] == [(False, "Madrid"), (True, "Madrid (remote)")]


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


def test_a_job_page_is_loaded_by_the_shared_loader(monkeypatch, tmp_path):
    """P247 (shared code): the job page is loaded by the shared loader: a 429 is waited for and the page loaded once
    more, its description and place read; a page with no JSON-LD block is loaded once, its text read from the site's
    container."""
    from discovery import base
    monkeypatch.setattr(base.time, "sleep", lambda seconds: None)
    throttled, plain = "https://www.tecnoempleo.com/job/rf-a1", "https://www.tecnoempleo.com/job/rf-b2"
    text = "Texto completo de la oferta, con las tareas y el salario."
    answers = {throttled: [_Answer(429), _Response(_JOB_PAGE)],
               plain: [_Response(f'<html><div class="fs--16 text-gray-800"><p>{text}</p></div></html>')]}
    loaded = []

    def fake_get(url, **kwargs):
        loaded.append(url)
        return answers[url].pop(0)

    monkeypatch.setattr(requests, "get", fake_get)
    source = _source(tmp_path)
    jobs = [source.normalize({"title": "job", "location": "100% remoto", "url": url}) for url in (throttled, plain)]

    assert loaded == [throttled, throttled, plain]
    assert (jobs[0]["description"], jobs[0]["location"]) == (_AD, "Madrid (remote)")
    assert jobs[1]["description"] == text


def _card(job_id, when):
    return (f'<div><h3><a href="https://www.tecnoempleo.com/job/rf-{job_id}">job {job_id}</a></h3>'
            f'<span class="d-block d-lg-none"><b>Barcelona</b> (Híbrido) - {when}<br/>48.000€ - 60.000€ b/a</span></div>')


def test_the_card_date_is_read_by_the_shared_date_reader(monkeypatch, tmp_path):
    """P247 (shared code): the card's dd/mm/yyyy is read by the shared date_value; an impossible date gives none."""
    site = {("a", 1): _Response(f"<html><body>{_card('d1', '15/10/2026')}{_card('d2', '31/02/2026')}</body></html>")}
    monkeypatch.setattr(requests, "get", lambda url, params=None, **kw: site.get((params["te"], params.get("pagina", 1)),
                                                                                  _page([])))
    records = _source(tmp_path).fetch({"_name": "SG_test", "keywords": ["a"]})

    assert {r["external_id"]: r["date_str"] for r in records} == {"d1": "2026-10-15", "d2": None}


def test_a_job_page_with_a_later_date_than_its_card_gives_the_job_its_date(monkeypatch, tmp_path):
    """P497 (Dates): date_posted is the later of the card's date and the job page's datePosted. The page is loaded on
    every run, also for a job saved by an earlier run with its description and detail."""
    def page(posted):
        return _Response('<html><script type="application/ld+json">{"@type": "JobPosting",'
                         f' "description": "<p>{_AD}</p>", "datePosted": "{posted}"}}</script></html>')
    later, earlier = "https://www.tecnoempleo.com/job/rf-e1", "https://www.tecnoempleo.com/job/rf-e2"
    pages = {later: page("2026-10-19T08:00:00+02:00"), earlier: page("2026-10-10")}
    saved = tmp_path / "jobs_master.json"
    saved.write_text(json.dumps([{"url": later, "description": "saved ad", "raw_data": {"detail": {}}}]))
    loaded = []

    def fake_get(url, **kwargs):
        loaded.append(url)
        return pages[url]

    monkeypatch.setattr(requests, "get", fake_get)
    source = tecnoempleo.TecnoempleoSource(with_settings({"cache_dir": str(tmp_path), "known_jobs_files": [str(saved)],
                                                          "waits": {"pause_between_requests_seconds": 0}}))
    jobs = [source.normalize({"title": "job", "location": "Barcelona (Híbrido)", "url": url, "date_str": card})
            for url, card in ((later, "2026-10-16"), (earlier, "2026-10-15"))]

    assert loaded == [later, earlier]
    assert [job["date_posted"] for job in jobs] == ["2026-10-19", "2026-10-15"]


def test_a_card_listed_under_the_country_alone_keeps_its_place_date_and_salary(monkeypatch, tmp_path):
    """P500 (R9): a card whose line names the country alone, with no bold place ("España - 19/10/2026"), keeps its place,
    date and salary; no place is written in the code. A card with a bold place is read as before."""
    country = ('<div><h3><a href="https://www.tecnoempleo.com/job/rf-e5">job e5</a></h3><span class="d-block d-lg-none">'
               ' España - 19/10/2026 <span class="badge">Actualizada</span> <br/>40.000€ - 50.000€ b/a </span></div>')
    site = {("a", 1): _Response(f"<html><body>{country}{_card('b6', '15/10/2026')}</body></html>")}

    def fake_get(url, params=None, **kwargs):
        if url != tecnoempleo._SEARCH_URL:
            return _Response("<html></html>")   # a job page without JSON-LD
        return site.get((params["te"], params.get("pagina", 1)), _page([]))

    monkeypatch.setattr(requests, "get", fake_get)
    source = _source(tmp_path)
    jobs = {job["external_id"]: job for job in map(source.normalize, source.fetch({"_name": "SG_test", "keywords": ["a"]}))}

    assert {key: (job["location"], job["date_posted"], job["salary_min"], job["salary_max"]) for key, job in jobs.items()} == {
        "e5": ("España", "2026-10-19", 40000, 50000), "b6": ("Barcelona (hybrid)", "2026-10-15", 48000, 60000)}
    assert source._matches_profile(jobs["e5"], {"locations": ["Barcelona, Spain", "Remote"], "languages": ["es"]})


def test_the_list_and_job_pages_are_spaced_as_the_wait_list_says(monkeypatch, tmp_path):
    """P246 (R11): the list pages, then each job page, on the same host: each request waits the source's
    wait_seconds."""
    from discovery import base
    now = [1000.0]
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(base.time, "sleep", lambda seconds: now.__setitem__(0, now[0] + seconds))
    asked = []

    def fake_get(url, params=None, **kwargs):
        asked.append(now[0])
        if url != tecnoempleo._SEARCH_URL:
            return _Response(_JOB_PAGE)
        return _page(["a1", "b2"] if params.get("pagina", 1) == 1 else [])

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(tecnoempleo.TecnoempleoSource, "_matches_profile", lambda self, job, profile: True)
    source = tecnoempleo.TecnoempleoSource(with_settings({
        "cache_dir": str(tmp_path), "sources": {"tecnoempleo": {"countries": {"value": ["ES"]}, "wait_seconds": 3}}}))
    source.run({"_name": "SG_test", "keywords": ["a"], "languages": ["es"], "locations": ["Barcelona, Spain"]})

    assert asked == [1000, 1003, 1006, 1009]


def test_a_job_listed_under_several_places_keeps_every_one(monkeypatch, tmp_path):
    """P491 (R13, §3): a card "<b>Madrid</b> (Híbrido) y otras" keeps "y otras" in its raw record; the list does not
    drop it by its first place, its job page is loaded and its "Otras Provincias" row gives the other places; the job
    is kept when one of them is within reach. A card with one far place is dropped without loading its page."""
    def card(job_id, place):
        return (f'<div><h3><a href="https://www.tecnoempleo.com/job/rf-{job_id}">job {job_id}</a></h3>'
                f'<span class="d-block d-lg-none"><b>Madrid</b> (Híbrido){place} - 12/10/2026</span></div>')
    others = ('<html><script type="application/ld+json">{"@type": "JobPosting", "description": "ad"}</script>'
              '<ul><li><span class="float-end"> Sevilla, Girona y Sabadell </span><div class="badge"></div>'
              '<span class="d-inline-block px-2">Otras Provincias</span></li></ul></html>')
    loaded = []

    def fake_get(url, params=None, **kwargs):
        if url != tecnoempleo._SEARCH_URL:
            loaded.append(url)
            return _Response(others)
        return _Response(f"<html><body>{card('a1', ' y otras')}{card('b2', '')}</body></html>")\
            if params.get("pagina", 1) == 1 else _page([])

    monkeypatch.setattr(requests, "get", fake_get)
    source = tecnoempleo.TecnoempleoSource(with_settings({
        "cache_dir": str(tmp_path), "sources": {"tecnoempleo": {"countries": {"value": ["ES"]}}},
        "waits": {"pause_between_requests_seconds": 0}}))
    jobs = source.run({"_name": "SG_test", "keywords": ["a"], "languages": ["es"], "locations": ["Barcelona, Spain"],
                       "nearby_km": 30})

    assert loaded == ["https://www.tecnoempleo.com/job/rf-a1"]
    assert [(job["external_id"], job["location"], job["tags"]) for job in jobs] == [
        ("a1", "Madrid (hybrid) - Sevilla - Girona - Sabadell", ["hybrid"])]
    assert jobs[0]["raw_data"]["location"] == "Madrid (Híbrido) y otras"
    assert jobs[0]["raw_data"]["detail"]["other_places"] == ["Sevilla", "Girona", "Sabadell"]


def test_a_tecnoempleo_search_with_no_job_says_why(monkeypatch, tmp_path):
    """P602 (R10): a first page with no job card is named from the site's own marks: its "no results" text,
    or a page with no job card box (its search listed as not fetched); a search with jobs is named nothing."""
    from discovery import base
    no_results = ('<html><h3 class="h4">No hemos encontrado ofertas de empleo para '
                  '<span class="text-danger">zqxwvjkp</span></h3></html>')
    with_jobs = ('<html><div class="p-3 border rounded mb-3 bg-white">'
                 '<h3><a href="https://www.tecnoempleo.com/job/rf-a1">job a1</a></h3></div></html>')
    answers = {("zqxwvjkp", 1): _Response(no_results), ("Jira", 1): _Response("<html>another page</html>"),
               ("Product Ops", 1): _Response(with_jobs), ("Product Ops", 2): _page([])}
    monkeypatch.setattr(requests, "get", lambda url, params=None, **kw: answers[(params["te"], params.get("pagina", 1))])
    source = _source(tmp_path)
    records = source.fetch({"_name": "SG_test", "keywords": ["zqxwvjkp", "Jira", "Product Ops"]})

    assert [r["external_id"] for r in records] == ["a1"]
    assert source.empty_answers == [{"search": "'zqxwvjkp'", "kind": base.SITE_NO_RESULTS},
                                    {"search": "'Jira'", "kind": base.NO_JOB_LIST}]
    assert source.searches_not_fetched == [{"search": "'Jira'", "reason": f"error: {base.NO_JOB_LIST}"}]
