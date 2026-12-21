"""P449: manfred asks for its list once (every language gives the same jobs); a job's language is
the one Manfred gives for its ad, Spanish for an ad in both (its page shows the Spanish version);
an English ad on the job page is dropped for a Spanish-only profile.
P171: a list not read (HTTP error, network error, an answer that is not a list) ends manfred in error
with its cause, and nothing is cached.
P587 (R10, S54): an answer with no job says which kind it was: an empty list (an empty data list) is read
and nothing is cached; an answer that is not a list (a page with no job list) is not fetched.
P612: a job's date is the publication date of its job page (JSON-LD datePosted), the list's updatedAt (the
offer's last change) only when the page has none. P613: a job's link is the site's own address
/ofertas-empleo/<id>/<slug>, which answers with no redirect.
P297: a list read marks the fetch complete; an error leaves it not complete.
P173: the list is asked for with the API wait of config/settings.yaml.
P172: the list and the job pages are spaced as the source's wait says. Fake site, no network."""
import json
import urllib.error

import pytest
import requests

from conftest import with_settings
from discovery import base
from discovery.sources.passive import manfred

ENGLISH_AD = ("Oferta sólo disponible en Inglés. We are looking for a Product Manager to join our team. "
              "You will work with the developers and you are responsible for the roadmap of our product.")


class _Urlopen:
    def __init__(self, data):
        self._data = data

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return json.dumps(self._data).encode()


class _Page:
    status_code = 200
    headers = {"Content-Type": "text/html; charset=utf-8"}

    def __init__(self, ad):
        self.text = f"<html><body><main>{ad}</main></body></html>" if ad else "<html><body></body></html>"
        self.content = self.text.encode()

    def raise_for_status(self):
        pass


def run(offers, ads, languages, monkeypatch, tmp_path):
    """Manfred's list = `offers`; the job page of offer <id> holds ads[id] (None: no ad text).
    Returns (list requests made, {title: posting_language} of the jobs kept)."""
    lists = []

    def urlopen(req, **kwargs):
        lists.append(req.full_url)
        return _Urlopen(offers)

    monkeypatch.setattr(manfred.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(requests, "get", lambda url, **kwargs: _Page(ads[int(url.split("/")[-2])]))
    monkeypatch.setattr(manfred.ManfredSource, "_matches_profile", lambda self, job, profile: True)
    source = manfred.ManfredSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0}}))
    jobs = source.run({"_name": "SG_test", "languages": languages})
    return lists, {job["title"]: job["posting_language"] for job in jobs}


def test_a_read_list_marks_the_fetch_complete(monkeypatch, tmp_path):
    monkeypatch.setattr(manfred.urllib.request, "urlopen", lambda req, **kwargs: _Urlopen([offer(1, "PM", ["ES"])]))
    source = manfred.ManfredSource(with_settings({"cache_dir": str(tmp_path)}))
    assert [r["position"] for r in source.fetch({})] == ["PM"]
    assert source.fetch_completed is True


def test_the_list_is_asked_for_with_the_api_wait_of_the_settings(monkeypatch, tmp_path):
    timeouts = []

    def urlopen(req, timeout):
        timeouts.append(timeout)
        return _Urlopen([offer(1, "PM", ["ES"])])

    monkeypatch.setattr(manfred.urllib.request, "urlopen", urlopen)
    manfred.ManfredSource(with_settings({"cache_dir": str(tmp_path), "waits": {"api_seconds": 7}})).fetch({})
    assert timeouts == [7]


def offer(offer_id, title, languages):
    return {"id": offer_id, "slug": f"acme-{offer_id}", "position": title, "offerLanguages": languages}


def test_the_list_is_asked_for_once(monkeypatch, tmp_path):
    lists, _ = run([offer(1, "Product Manager", ["ES"])], {1: None}, ["es"], monkeypatch, tmp_path)
    assert len(lists) == 1


def test_with_no_ad_text_a_job_has_the_language_manfred_gives_for_its_ad(monkeypatch, tmp_path):
    offers = [offer(1, "Offer EN", ["EN"]), offer(2, "Offer EN ES", ["EN", "ES"]), offer(3, "Offer ES", ["ES"]),
              offer(4, "Offer none", None)]
    _, kept = run(offers, dict.fromkeys(range(1, 5)), ["es"], monkeypatch, tmp_path)
    assert kept == {"Offer EN": "en", "Offer EN ES": "es", "Offer ES": "es", "Offer none": None}


@pytest.mark.parametrize("languages, kept", [(["es"], {}), (["en", "es"], {"Product Manager": "en"})])
def test_an_english_ad_on_the_job_page_is_dropped_for_a_spanish_only_profile(languages, kept, monkeypatch,
                                                                               tmp_path):
    offers = [offer(1, "Product Manager", ["ES"])]   # Manfred's value is not what decides
    assert run(offers, {1: ENGLISH_AD}, languages, monkeypatch, tmp_path)[1] == kept


def _http_error(code):
    def fail(req, **kwargs):
        raise urllib.error.HTTPError(req.full_url, code, "error", {}, None)
    return fail


def _network_error(req, **kwargs):
    raise urllib.error.URLError("connection refused")


@pytest.mark.parametrize("urlopen, cause", [
    (_http_error(403), "HTTP Error 403"),
    (_http_error(404), "HTTP Error 404"),
    (_http_error(429), "HTTP Error 429"),
    (_network_error, "connection refused"),
    (lambda req, **kwargs: _Urlopen({"error": "Bad request"}), base.NO_JOB_LIST),
])
def test_an_error_ends_manfred_in_error_and_saves_nothing(urlopen, cause, monkeypatch, tmp_path):
    monkeypatch.setattr(manfred.urllib.request, "urlopen", urlopen)
    source = manfred.ManfredSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0}}))
    with pytest.raises(RuntimeError, match=cause):
        source.run({"_name": "SG_test", "languages": ["es"]})
    assert not list(tmp_path.glob("manfred*.json"))
    assert source.fetch_completed is False


def test_a_list_over_its_time_limit_is_not_asked_for_and_ends_manfred_in_error(monkeypatch, tmp_path, capsys):
    """A search past limits.stop_search_after_seconds before its request sends no request, is printed and
    listed as not fetched; manfred, with no other search, ends in error and caches nothing."""
    clock = iter(range(0, 10**6, 1000))
    monkeypatch.setattr(base.time, "monotonic", lambda: float(next(clock)))
    asked = []

    def urlopen(req, **kwargs):
        asked.append(req.full_url)
        return _Urlopen([offer(1, "PM", ["ES"])])

    monkeypatch.setattr(manfred.urllib.request, "urlopen", urlopen)
    source = manfred.ManfredSource(with_settings({"cache_dir": str(tmp_path),
                                                  "limits": {"stop_search_after_seconds": 300}}))
    with pytest.raises(RuntimeError, match=r"stopped: time limit 300s"):
        source.run({"_name": "SG_test", "languages": ["es"]})
    assert asked == []
    assert [s["search"] for s in source.searches_not_fetched] == ["list of offers"]
    assert "search list of offers stopped after 300s" in capsys.readouterr().out
    assert not list(tmp_path.glob("manfred*.json"))
    assert source.fetch_completed is False


def test_the_list_and_job_pages_are_spaced_as_the_wait_list_says(monkeypatch, tmp_path):
    """The list, then each job page, on the same host: each request waits the source's wait_seconds."""
    now = [1000.0]
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(base.time, "sleep", lambda seconds: now.__setitem__(0, now[0] + seconds))
    asked = []

    def urlopen(req, **kwargs):
        asked.append(now[0])
        return _Urlopen([offer(1, "Product Manager", ["ES"]), offer(2, "Product Owner", ["ES"])])

    def get(url, **kwargs):
        asked.append(now[0])
        return _Page(None)

    monkeypatch.setattr(manfred.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(manfred.ManfredSource, "_matches_profile", lambda self, job, profile: True)
    source = manfred.ManfredSource(with_settings({"cache_dir": str(tmp_path),
                                                  "sources": {"manfred": {"wait_seconds": 3}}}))
    source.run({"_name": "SG_test", "languages": ["es"]})
    assert asked == [1000, 1003, 1006]


@pytest.mark.parametrize("answer, kind, kept", [
    ([offer(1, "PM", ["ES"])], None, ["PM"]),
    ([], base.EMPTY_DATA_LIST, []),
    ({"error": "Bad request"}, base.NO_JOB_LIST, None),
])
def test_an_answer_with_no_job_says_which_kind_it_was(answer, kind, kept, monkeypatch, tmp_path, capsys):
    """P587 (R10, S54): Manfred's answer is a plain list of every active offer (checked live: a JSON list, no
    check page, no keyword search). An empty list is read and named an empty data list, nothing cached; an
    answer that is not a list is named a page with no job list and its search not fetched; a list with jobs is
    named nothing."""
    monkeypatch.setattr(manfred.urllib.request, "urlopen", lambda req, **kwargs: _Urlopen(answer))
    source = manfred.ManfredSource(with_settings({"cache_dir": str(tmp_path)}))
    if kept is None:
        with pytest.raises(RuntimeError, match=base.NO_JOB_LIST):
            source.fetch({})
        assert [s["search"] for s in source.searches_not_fetched] == ["list of offers"]
    else:
        assert [r["position"] for r in source.fetch({})] == kept
        assert source.searches_not_fetched == []
    assert source.empty_answers == ([{"search": "list of offers", "kind": kind}] if kind else [])
    assert ("list of offers: no job" in capsys.readouterr().out) is bool(kind)
    assert not list(tmp_path.glob("manfred*.json")) or kept


def test_a_job_has_its_page_publication_date_and_the_site_own_address(monkeypatch, tmp_path):
    """P612, P613: offer 8457 (live 2026-12-12) changed on 2026-12-11 (updatedAt) and published on 2026-11-09 (its
    page's datePosted) is saved 2026-11-09; a page with no date keeps updatedAt. Its link is /ofertas-empleo/."""
    posted = '<script type="application/ld+json">{"@type":"JobPosting","datePosted":"2026-11-09T10:00:00.000Z"}</script>'
    offers = [dict(offer(1, "PM", ["ES"]), updatedAt="2026-12-11T10:00:00.000Z"),
              dict(offer(2, "PO", ["ES"]), updatedAt="2026-12-10T10:00:00.000Z")]
    pages = {1: f"<html><head>{posted}</head><body><main>{'Producto ' * 20}</main></body></html>",
             2: f"<html><body><main>{'Producto ' * 20}</main></body></html>"}
    asked = []

    class Page(_Page):
        def __init__(self, url):
            asked.append(url)
            self.text = pages[int(url.split("/")[-2])]
            self.content = self.text.encode()

    monkeypatch.setattr(manfred.urllib.request, "urlopen", lambda req, **kwargs: _Urlopen(offers))
    monkeypatch.setattr(requests, "get", lambda url, **kwargs: Page(url))
    monkeypatch.setattr(manfred.ManfredSource, "_matches_profile", lambda self, job, profile: True)
    source = manfred.ManfredSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0}}))
    jobs = source.run({"_name": "SG_test", "languages": ["es"]})
    assert {job["title"]: (job["date_posted"], job["url"]) for job in jobs} == {
        "PM": ("2026-11-09", "https://www.getmanfred.com/ofertas-empleo/1/acme-1"),
        "PO": ("2026-12-10", "https://www.getmanfred.com/ofertas-empleo/2/acme-2")}
    assert all("/ofertas-empleo/" in url for url in asked)
