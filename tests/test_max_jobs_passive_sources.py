"""V4.9, V10.1, V10.2, V10.3: passive sources stop at the profile's `max_jobs_per_source` kept jobs.
Fake site of 3 pages (an ATS: 3 companies), 3 kept jobs each; no network, no browser."""
import json

import pytest

from discovery.sources.passive import (ashby, greenhouse, himalayas, lever, personio, recruitee, remotive,
                                       smartrecruiters, teamtailor, wellfound, weworkremotely, workable)


class _Response:
    status_code = 200

    def __init__(self, data=None, content=b""):
        self._data, self.content = data, content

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
    items = "".join(f"<item><title>Acme: keep {n}.{i}</title><link>https://weworkremotely.com/{n}/{i}</link></item>"
                    for i in range(3))
    return _Response(content=f'<?xml version="1.0"?><rss version="2.0"><channel>{items}</channel></rss>'.encode())


def _ashby_greenhouse_page(n):
    return _Response({"jobs": [{"id": f"{n}.{i}", "title": f"keep {n}.{i}"} for i in range(3)]})


def _lever_page(n):
    return _Response([{"id": f"{n}.{i}", "text": f"keep {n}.{i}"} for i in range(3)])


def _personio_page(n):
    positions = "".join(f"<position><id>{n}.{i}</id><name>keep {n}.{i}</name></position>" for i in range(3))
    return _Response(content=f'<?xml version="1.0"?><workzag-jobs>{positions}</workzag-jobs>'.encode())


def _recruitee_page(n):
    return _Response({"offers": [{"id": f"{n}.{i}", "title": f"keep {n}.{i}"} for i in range(3)]})


def _smartrecruiters_page(n):
    return _Response({"content": [{"id": f"{n}.{i}", "name": f"keep {n}.{i}"} for i in range(3)]})


def _teamtailor_page(n):
    return _Response({"items": [{"id": f"{n}.{i}", "title": f"keep {n}.{i}"} for i in range(3)]})


def _workable_page(n):
    return _Response({"jobs": [{"id": f"{n}.{i}", "title": f"keep {n}.{i}"} for i in range(3)],
                      "nextPageToken": f"t{n}"})


def _wellfound_page(n):
    data = {f"JobListingSearchResult:{n}{i}": {"id": f"{n}.{i}", "title": f"keep {n}.{i}"} for i in range(3)}
    return f'<script id="__NEXT_DATA__">{json.dumps({"props": {"pageProps": {"apolloState": {"data": data}}}})}</script>'


URLS = ["https://site.com/1", "https://site.com/2", "https://site.com/3"]
COMPANIES = {"a": "A", "b": "B", "c": "C"}

SOURCES = {
    # module, source class, its page list to fake (3 values), the fake page of request n
    "himalayas": (himalayas, himalayas.HimalayasSource, None, None, _himalayas_page),
    "remotive": (remotive, remotive.RemotiveSource, "_CATEGORIES", URLS, _remotive_page),
    "weworkremotely": (weworkremotely, weworkremotely.WeworkremotelySource, "_FEEDS", URLS, _weworkremotely_page),
    "ashby": (ashby, ashby.AshbySource, "DEFAULT_TOKENS", COMPANIES, _ashby_greenhouse_page),
    "greenhouse": (greenhouse, greenhouse.GreenhouseSource, "DEFAULT_TOKENS", COMPANIES, _ashby_greenhouse_page),
    "lever": (lever, lever.LeverSource, "DEFAULT_TOKENS", COMPANIES, _lever_page),
    "personio": (personio, personio.PersonioSource, "DEFAULT_TOKENS", COMPANIES, _personio_page),
    "recruitee": (recruitee, recruitee.RecruiteeSource, "DEFAULT_TOKENS", COMPANIES, _recruitee_page),
    "smartrecruiters": (smartrecruiters, smartrecruiters.SmartRecruitersSource, "DEFAULT_TOKENS", COMPANIES,
                        _smartrecruiters_page),
    "teamtailor": (teamtailor, teamtailor.TeamtailorSource, "DEFAULT_SLUGS", list(COMPANIES), _teamtailor_page),
    # 1 search of 3 pages, no company board
    "workable": (workable, workable.WorkableSource, "DEFAULT_TOKENS", {}, _workable_page),
    # a browser source: 1 listing of 3 pages
    "wellfound": (wellfound, wellfound.WellfoundSource, None, None, _wellfound_page),
}


def run(name, profile, monkeypatch, tmp_path):
    module, cls, pages_attr, pages, page = SOURCES[name]
    requests_made = []

    def fake_get(url, params=None, **kwargs):
        if "smartrecruiters" in url and not url.endswith("/postings"):  # a job detail, not a list page
            return _Response({})
        requests_made.append(url)
        return page(len(requests_made))

    if getattr(module, "NEEDS_BROWSER", False):
        monkeypatch.setattr(module, "fetch_rendered", lambda url, **kwargs: fake_get(url))
    else:
        monkeypatch.setattr(module.requests, "get", fake_get)
    if pages_attr:
        monkeypatch.setattr(module, pages_attr, pages)
    monkeypatch.setattr(cls, "_matches_profile", lambda self, job, profile: "keep" in job["title"])
    source = cls({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 3}})
    return requests_made, source.run(profile)


# himalayas, workable, wellfound: 1 keyword of 3 pages; remotive: 3 categories; weworkremotely: 3 feeds; an ATS: 3 companies.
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
