"""V4.9, V10.1, V10.2, V10.3, V10.4, V10.5, V10.6, V10.7, V10.8, V10.9: passive sources stop at the profile's `max_jobs_per_source` kept jobs.
Fake site of 3 pages (an ATS: 3 companies), 3 kept jobs each; no network, no browser."""
import html
import json

import pytest
import requests

from conftest import with_settings
from discovery.sources.passive import (ageelink, arbeitnow, ashby, dailyremote, dynamite_jobs, findwork,
                                       france_travail, glassdoor, greenhouse, hellowork, himalayas, job_room_swiss,
                                       jobfluent, jobicy, jobs_ch, jobup_ch, landing_jobs, lever,
                                       pagepersonnel_fr, paradigma_digital, personio, recruitee, reed, remote_es_list,
                                       remotive, smartrecruiters, talent_com_fr, teamtailor, tecnoempleo, themuse,
                                       usajobs, wellfound, weworkremotely, workable)


class _Response:
    status_code = 200
    headers: dict = {}

    def __init__(self, data=None, content=b"", text=""):
        self._data, self.content, self.text = data, content, text

    def raise_for_status(self):
        pass

    def json(self):
        return self._data


def _himalayas_page(n):
    """A full page (100 jobs, so the plugin asks for the next one), 3 of them kept."""
    return _Response({"jobs": [{"guid": f"https://himalayas.app/{n}/{i}", "title": f"{'keep' if i < 3 else 'drop'} {n}.{i}"}
                               for i in range(100)]})


def _remotive_page(n):
    return _Response({"jobs": [{"id": f"{n}.{i}", "title": f"keep {n}.{i}"} for i in range(3)]})


def _weworkremotely_page(n):
    cards = "".join(f'<li class="new-listing-container"><a class="listing-link--unlocked" href="/remote-jobs/keep-{n}-{i}">'
                    f'<span class="new-listing__header__title__text">keep {n}.{i}</span></a></li>' for i in range(3))
    return _Response(text=f"<html><body><ul>{cards}</ul></body></html>")


def _ashby_greenhouse_page(n):
    return _Response({"jobs": [{"id": f"{n}.{i}", "title": f"keep {n}.{i}"} for i in range(3)]})


def _lever_page(n):
    return _Response([{"id": f"{n}.{i}", "text": f"keep {n}.{i}"} for i in range(3)])


def _personio_page(n):
    positions = "".join(f"<position><id>{n}.{i}</id><name>keep {n}.{i}</name></position>" for i in range(3))
    return _Response(content=f'<?xml version="1.0"?><workzag-jobs>{positions}</workzag-jobs>'.encode())


def _recruitee_page(n):
    offers = [{"externalId": f"{n}.{i}", "slug": f"{n}-{i}", "primaryLangCode": "en",
               "translations": {"en": {"title": f"keep {n}.{i}"}}} for i in range(3)]
    props = html.escape(json.dumps({"appConfig": {"site": {"host": "a.recruitee.com"}, "offers": offers}}))
    return _Response(text=f'<div data-component="PublicApp" data-props="{props}"></div>')


def _smartrecruiters_page(n):
    return _Response({"content": [{"id": f"{n}.{i}", "name": f"keep {n}.{i}"} for i in range(3)]})


def _teamtailor_page(n):
    return _Response({"items": [{"id": f"{n}.{i}", "title": f"keep {n}.{i}"} for i in range(3)]})


def _workable_page(n):
    return _Response({"jobs": [{"id": f"{n}.{i}", "title": f"keep {n}.{i}"} for i in range(3)],
                      "nextPageToken": f"t{n}"})


def _wellfound_page(n):
    data = {f"JobListingSearchResult:{n}{i}": {"id": f"{n}.{i}", "title": f"keep {n}.{i}"} for i in range(3)}
    next_data = {"query": {"role": "product-ops"}, "props": {"pageProps": {"apolloState": {"data": data}}}}
    return f'<script id="__NEXT_DATA__">{json.dumps(next_data)}</script>'


def _ageelink_page(n):
    links = "".join(f'<a href="https://www.ageelink.com/offres-emploi/job/{n}-{i}/job">x</a>' for i in range(3))
    return _Response(text=f"<html><body>{links}</body></html>")


def _ageelink_job(url):
    ref = url.split("/job/")[1].split("/")[0]
    return _Response(text=f'<html><head><meta property="og:title" content="keep {ref} - Ageelink"></head>'
                          f'<body><article>CDI Remote Paris Le Poste</article></body></html>')


def _arbeitnow_page(n):
    return _Response({"data": [{"slug": f"{n}.{i}", "title": f"keep {n}.{i}"} for i in range(3)],
                      "links": {"next": "next"}})


def _dailyremote_page(n):
    cards = "".join(f'<article class="lst-card" data-id="{n}{i}"><h2 class="lst-card__title">'
                    f'<a href="/remote-job/keep-{n}-{i}">keep {n}.{i}</a></h2></article>' for i in range(3))
    return _Response(text=f"<html><body>{cards}</body></html>")


def _dynamite_jobs_page(n):
    hits = [{"objectID": f"{n}.{i}", "title": f"keep {n}.{i}", "status": "published", "description": "x" * 20}
            for i in range(3)]
    return _Response({"results": [{"hits": hits, "nbHits": 9, "nbPages": 3}]})


def _findwork_page(n):
    """A full page (10 cards, so the plugin asks for the next one), 3 of them kept."""
    cards = "".join(f'<div id="job-{n}x{i}"><a href="/abc{n}x{i}/job-{n}-{i}-at-acme">'
                    f'<h4>{'keep' if i < 3 else 'drop'} {n}.{i}, <span class="text-danger">Acme</span></h4></a></div>'
                    for i in range(10))
    return _Response(text=f"<html><body>{cards}</body></html>")


def _france_travail_page(n):
    cards = "".join(f'<li class="result" data-id-offre="{n}.{i}"><h2><span class="media-heading-title">'
                    f'keep {n}.{i}</span></h2></li>' for i in range(3))
    return _Response(text=f"<html><body><ul>{cards}</ul></body></html>")


def _glassdoor_page(n):
    cards = "".join(f'<li data-jobid="{n}{i}"><a data-test="job-title" href="/job-listing/x?jl={n}{i}">'
                    f'keep {n}.{i}</a></li>' for i in range(3))
    return _Response(text=f"<html><body><ul>{cards}</ul></body></html>")


def _hellowork_page(n):
    links = "".join(f'<a href="/fr-fr/emplois/{n}{i}.html" aria-label="Voir offre de keep {n}.{i} à Paris, chez Acme">'
                    f'x</a>' for i in range(3))
    return _Response(text=f"<html><body>{links}</body></html>")


def _job_room_swiss_page(n):
    """A full page (50 jobs, so the plugin asks for the next one), 3 of them kept."""
    return _Response([{"jobAdvertisement": {"id": f"{n}.{i}", "jobContent": {"jobDescriptions": [
        {"title": f"{'keep' if i < 3 else 'drop'} {n}.{i}"}]}}} for i in range(50)])


def _jobfluent_page(n):
    cards = "".join(f'<div><h3 class="offer-title"><a href="/jobs/keep-{n}-{i}-barcelona-abc{n}{i}0">'
                    f'keep {n}.{i} at Acme</a></h3></div>' for i in range(3))
    return _Response(text=f"<html><body><h1>Startup jobs in Barcelona</h1>{cards}</body></html>")


def _jobicy_page(n):
    return _Response({"jobs": [{"id": f"{n}.{i}", "jobTitle": f"keep {n}.{i}"} for i in range(3)],
                      "nextCursor": f"c{n}"})


def _jobup_ch_page(n):
    return _Response({"documents": [{"id": f"{n}.{i}", "title": f"keep {n}.{i}"} for i in range(3)],
                      "numPages": 3})


def _landing_jobs_page(n):
    """A full page (100 jobs, so the plugin asks for the next one), 3 of them kept."""
    return _Response([{"id": f"{n}.{i}", "title": f"{'keep' if i < 3 else 'drop'} {n}.{i}"} for i in range(100)])


def _pagepersonnel_fr_page(n):
    tiles = "".join(f'<div class="job-tile"><div class="view-job"><a class="view-job" href="/job-detail/x/ref/jn-{n}-{i}">'
                    f'</a></div><div class="job-title"><a>keep {n}.{i}</a></div></div>' for i in range(3))
    return _Response(text=f"<html><body>{tiles}</body></html>")


class _Browser:
    """Playwright faked: each goto is a list page; content() is the page of the last goto."""

    def __init__(self, goto):
        self._goto, self._html = goto, ""

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    @property
    def chromium(self):
        return self

    def launch(self, **kwargs):
        return self

    def new_context(self, **kwargs):
        return self

    def new_page(self):
        return self

    def goto(self, url, **kwargs):
        self._html = self._goto(url).text

    def wait_for_timeout(self, ms):
        pass

    def content(self):
        return self._html

    def close(self):
        pass


def _reed_page(n):
    jobs = [{"jobDetail": {"jobId": f"{n}{i}", "jobTitle": f"keep {n}.{i}"}, "url": f"/jobs/keep/{n}{i}"} for i in range(3)]
    data = {"props": {"pageProps": {"searchResults": {"jobs": jobs, "count": 1000}}}}
    return _Response(text=f'<script id="__NEXT_DATA__">{json.dumps(data)}</script>')


def _remote_es_list_page(n):
    cards = "".join(f'<article class="job-row" data-href="/keep-{n}{i}"><h3>keep {n}.{i}</h3></article>'
                    for i in range(3))
    return _Response({"html": cards, "hasMore": True})


def _talent_com_fr_page(n):
    cards = "".join(f'<div data-job-id="{n}{i}"><span class="JobCard_title">keep {n}.{i}</span>'
                    f'<a href="/view?id={n}{i}">x</a></div>' for i in range(3))
    return _Response(content=f"<html><body>{cards}</body></html>".encode())


def _tecnoempleo_page(n):
    cards = "".join(f'<div><h3><a href="https://www.tecnoempleo.com/keep/rf-{n}{i}">keep {n}.{i}</a></h3></div>'
                    for i in range(3))
    return _Response(text=f"<html><body>{cards}</body></html>")


def _themuse_page(n):
    return _Response({"results": [{"id": f"{n}.{i}", "name": f"keep {n}.{i}"} for i in range(3)], "page_count": 100})


def _usajobs_page(n):
    return _Response({"Jobs": [{"DocumentID": f"{n}.{i}", "Title": f"keep {n}.{i}"} for i in range(3)],
                      "Pager": {"HasNextPage": True}})


URLS = ["https://site.com/1", "https://site.com/2", "https://site.com/3"]
COMPANIES = {"a": "A", "b": "B", "c": "C"}

SOURCES = {
    # module, source class, its page list to fake (3 values), the fake page of request n
    "himalayas": (himalayas, himalayas.HimalayasSource, None, None, _himalayas_page),
    "remotive": (remotive, remotive.RemotiveSource, "_CATEGORIES", URLS, _remotive_page),
    "ashby": (ashby, ashby.AshbySource, "DEFAULT_TOKENS", COMPANIES, _ashby_greenhouse_page),
    "greenhouse": (greenhouse, greenhouse.GreenhouseSource, "DEFAULT_TOKENS", COMPANIES, _ashby_greenhouse_page),
    "lever": (lever, lever.LeverSource, "DEFAULT_TOKENS", COMPANIES, _lever_page),
    "personio": (personio, personio.PersonioSource, "DEFAULT_TOKENS", COMPANIES, _personio_page),
    "recruitee": (recruitee, recruitee.RecruiteeSource, "DEFAULT_TOKENS", COMPANIES, _recruitee_page),
    "smartrecruiters": (smartrecruiters, smartrecruiters.SmartRecruitersSource, "DEFAULT_TOKENS", COMPANIES,
                        _smartrecruiters_page),
    "teamtailor": (teamtailor, teamtailor.TeamtailorSource, "DEFAULT_SLUGS", list(COMPANIES), _teamtailor_page),
    # 1 search of 3 pages, no company board
    "workable": (workable, workable.WorkableSource, None, None, _workable_page),
    # a browser source: 1 listing of 3 pages
    "wellfound": (wellfound, wellfound.WellfoundSource, None, None, _wellfound_page),
    # each list page, then its job pages
    "ageelink": (ageelink, ageelink.AgeelinkSource, None, None, _ageelink_page),
    "arbeitnow": (arbeitnow, arbeitnow.ArbeitnowSource, None, None, _arbeitnow_page),
    "dailyremote": (dailyremote, dailyremote.DailyremoteSource, None, None, _dailyremote_page),
    # 1 search of 3 pages; the browser step that reads the search key is faked
    "dynamite_jobs": (dynamite_jobs, dynamite_jobs.DynamiteJobsSource, "_SPLITS", [["locationSlugs:US"]],
                      _dynamite_jobs_page),
    "findwork": (findwork, findwork.FindworkSource, None, None, _findwork_page),
    # 1 request per keyword: 3 keywords (KEYWORDS)
    "france_travail": (france_travail, france_travail.FranceTravailSource, None, None, _france_travail_page),
    "glassdoor": (glassdoor, glassdoor.GlassdoorSource, None, None, _glassdoor_page),
    "hellowork": (hellowork, hellowork.HelloWorkSource, None, None, _hellowork_page),
    "job_room_swiss": (job_room_swiss, job_room_swiss.JobRoomSwissSource, None, None, _job_room_swiss_page),
    # 1 list (Barcelona) of 3 pages
    "jobfluent": (jobfluent, jobfluent.JobfluentSource, None, None, _jobfluent_page),
    "jobicy": (jobicy, jobicy.JobicySource, None, None, _jobicy_page),
    "jobup_ch": (jobup_ch, jobup_ch.JobupChSource, None, None, _jobup_ch_page),
    # jobs_ch is jobup_ch's class: jobup_ch's requests are faked
    "jobs_ch": (jobup_ch, jobs_ch.JobsChSource, None, None, _jobup_ch_page),
    "landing_jobs": (landing_jobs, landing_jobs.LandingJobsSource, None, None, _landing_jobs_page),
    # a browser source: 1 profession of 3 pages
    "pagepersonnel_fr": (pagepersonnel_fr, pagepersonnel_fr.PagepersonnelFrSource, "_PROFESSIONS", ["chef-de-produit"],
                         _pagepersonnel_fr_page),
    "reed": (reed, reed.ReedSource, None, None, _reed_page),
    "remote_es_list": (remote_es_list, remote_es_list.RemoteEsListSource, None, None, _remote_es_list_page),
    # 1 list page per keyword: 3 keywords (KEYWORDS)
    "talent_com_fr": (talent_com_fr, talent_com_fr.TalentComFrSource, None, None, _talent_com_fr_page),
    "weworkremotely": (weworkremotely, weworkremotely.WeworkremotelySource, None, None, _weworkremotely_page),
    "tecnoempleo": (tecnoempleo, tecnoempleo.TecnoempleoSource, None, None, _tecnoempleo_page),
    # 1 category of 3 pages
    "themuse": (themuse, themuse.TheMuseSource, "_CATEGORIES", ["Product Management"], _themuse_page),
    "usajobs": (usajobs, usajobs.UsaJobsSource, None, None, _usajobs_page),
}

# A source with one request per keyword: 3 keywords stand for its 3 pages; a source with one list per place: 1 place.
KEYWORDS = {"keywords": ["Product Ops", "Agile Coach", "Scrum Master"]}
PROFILE_OF = {"france_travail": KEYWORDS, "talent_com_fr": KEYWORDS, "weworkremotely": KEYWORDS,
              "jobfluent": {"keywords": ["Product Ops"], "locations": ["Barcelona, Spain"]}, "wellfound": {"locations": ["Remote"]}}

# A job page the source opens: answered, not counted as a list page.
JOB_PAGES = {
    "smartrecruiters": (lambda url: not url.endswith("/postings"), lambda url: _Response({})),
    "ageelink": (lambda url: "/job/" in url, _ageelink_job),
    "dailyremote": (lambda url: "/remote-job/" in url, lambda url: _Response()),
    "findwork": (lambda url: "-at-" in url, lambda url: _Response()),
    "france_travail": (lambda url: "/detail/" in url, lambda url: _Response()),
    "glassdoor": (lambda url: "/job-listing/" in url, lambda url: _Response()),
    "hellowork": (lambda url: "/emplois/" in url, lambda url: _Response()),
    "jobfluent": (lambda url: "/jobs/" in url, lambda url: _Response()),
    "jobup_ch": (lambda url: "/detail/" in url, lambda url: _Response()),
    "jobs_ch": (lambda url: "/detail/" in url, lambda url: _Response()),
    "pagepersonnel_fr": (lambda url: "/ref/" in url, lambda url: _Response()),
    "recruitee": (lambda url: "/o/" in url, lambda url: _Response()),
    "reed": (lambda url: "/jobs/keep/" in url, lambda url: _Response()),
    "remote_es_list": (lambda url: "/api/jobs" not in url, lambda url: _Response()),
    "talent_com_fr": (lambda url: "/view?id=" in url, lambda url: _Response()),
    "tecnoempleo": (lambda url: "/rf-" in url, lambda url: _Response()),
    "wellfound": (lambda url: "/jobs/" in url, lambda url: _Response()),
    "weworkremotely": (lambda url: "/remote-jobs/keep-" in url, lambda url: _Response()),
}


def run(name, profile, monkeypatch, tmp_path):
    module, cls, pages_attr, pages, page = SOURCES[name]
    requests_made = []

    def fake_request(url, params=None, **kwargs):
        if name in JOB_PAGES and JOB_PAGES[name][0](url):
            return JOB_PAGES[name][1](url)
        requests_made.append(url)
        return page(len(requests_made))

    if hasattr(module, "fetch_rendered"):
        monkeypatch.setattr(module, "fetch_rendered", lambda url, **kwargs: fake_request(url))
    elif name == "pagepersonnel_fr":
        import playwright.sync_api
        monkeypatch.setattr(playwright.sync_api, "sync_playwright", lambda: _Browser(fake_request))
    else:
        monkeypatch.setattr(requests, "get", fake_request)
        monkeypatch.setattr(requests, "post", fake_request)
        monkeypatch.setattr(requests.Session, "get", lambda self, url, **kwargs: fake_request(url, **kwargs))
    if name in ("pagepersonnel_fr", "wellfound"):
        monkeypatch.setattr(requests, "get", fake_request)   # their job pages
    if hasattr(cls, "_search_key"):
        monkeypatch.setattr(cls, "_search_key", lambda self: ("key", "prod_jobs"))
    if pages_attr:
        monkeypatch.setattr(module, pages_attr, pages)
    if name == "remote_es_list":   # its spellings of a keyword: test_remote_es_list.py
        monkeypatch.setattr(module, "_spellings", lambda keyword: [keyword])
    monkeypatch.setattr(cls, "_matches_profile", lambda self, job, profile: "keep" in job["title"])
    # teamtailor.companies of config/settings.yaml: real companies, not this test's pages;
    # jobfluent's countries and dated_cards_days: config/sources.yaml
    source = cls(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 3},
                                "waits": {"pause_between_requests_seconds": 0}, "teamtailor": {"companies": []},
                                "sources": {"jobfluent": {"countries": {"value": ["ES"]}, "dated_cards_days": {"value": 14}}}}))
    return requests_made, source.run({**profile, **PROFILE_OF.get(name, {})})


# himalayas, workable, wellfound, findwork, glassdoor, job_room_swiss, jobicy, jobup_ch, jobs_ch, reed,
# remote_es_list, tecnoempleo, usajobs: 1 keyword of 3 pages; remotive: 3 categories;
# an ATS: 3 companies.
PROFILE = {"_name": "SG_test", "keywords": ["Product Ops"]}


@pytest.mark.parametrize("name", SOURCES)
def test_a_source_stops_after_the_page_that_reaches_max_jobs_per_source(name, monkeypatch, tmp_path):
    requests_made, jobs = run(name, {**PROFILE, "max_jobs_per_source": 5}, monkeypatch, tmp_path)
    assert len(requests_made) == 2
    assert len(jobs) == 5


@pytest.mark.parametrize("name", SOURCES)
def test_without_the_key_a_source_reads_every_page(name, monkeypatch, tmp_path):
    requests_made, jobs = run(name, PROFILE, monkeypatch, tmp_path)
    assert len(requests_made) == 3
    assert len(jobs) == 9


def _paradigma_digital_job(url):
    ld = json.dumps({"@type": "JobPosting", "title": "x", "description": "x"})
    page = (f'<html><head><title>keep {url} - Paradigma</title>'
            f'<script type="application/ld+json">{ld}</script></head></html>')
    return _Response(content=page.encode(), text=page)


def run_paradigma_digital(profile, monkeypatch, tmp_path):
    """paradigma_digital: no list pages to stop; each job is its own detail page, opened in fetch()."""
    sitemap = "".join(f"<loc>https://www.paradigmadigital.com/empleo/ofertas/job-{i}/</loc>" for i in range(9))
    details_opened = []

    def fake_get(url, **kwargs):
        if url == paradigma_digital._SITEMAP_URL:
            return _Response(text=sitemap)
        if url == paradigma_digital._JOBS_URL:
            return _Response(content=b"<html></html>")
        details_opened.append(url)
        return _paradigma_digital_job(url)

    monkeypatch.setattr(requests, "get", fake_get)
    cls = paradigma_digital.ParadigmaDigitalSource
    monkeypatch.setattr(cls, "_matches_profile", lambda self, job, profile: "keep" in job["title"])
    source = cls(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 3},
                                "waits": {"pause_between_requests_seconds": 0}}))
    return details_opened, source.run(profile)


def test_paradigma_digital_stops_after_the_detail_page_that_reaches_max_jobs_per_source(monkeypatch, tmp_path):
    details_opened, jobs = run_paradigma_digital({**PROFILE, "max_jobs_per_source": 5}, monkeypatch, tmp_path)
    assert len(details_opened) == 5
    assert len(jobs) == 5


def test_without_the_key_paradigma_digital_opens_every_detail_page(monkeypatch, tmp_path):
    details_opened, jobs = run_paradigma_digital(PROFILE, monkeypatch, tmp_path)
    assert len(details_opened) == 9
    assert len(jobs) == 9
