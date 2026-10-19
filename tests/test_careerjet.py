from datetime import date

import pytest
import requests

from conftest import with_settings
import discovery.base as base
import discovery.sources.passive.careerjet as cj
from discovery.places import DEFAULT_NEARBY_KM
from discovery.sources.passive.careerjet import CareerjetSource


class Resp:
    def __init__(self, status=200, body=None, text=""):
        self.status_code, self._body, self.text = status, body or {}, text

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


def make(tmp_path, **extra):
    return CareerjetSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                                          "careerjet": {"api_key": "k", "user_ip": "203.0.113.5", **extra}}))


def job(n):
    return {"title": f"Admin {n}", "url": f"https://x/{n}", "company": "C", "locations": "Barcelona"}


P = {"keywords": ["a"], "locations": ["Barcelona, Spain"]}                      # one city search, no remote
SG = {"keywords": ["administrativa", "secretaria"], "languages": ["es"], "locations": ["Barcelona, Spain", "Remote"],
      "nearby_km": 25}


def record(monkeypatch, per_call=None):
    """Every search parameters sent to the API, in order; each call answers `per_call(params)` or no job."""
    calls = []

    def fake_get(url, params=None, **kw):
        calls.append(params)
        return Resp(200, {"jobs": per_call(params) if per_call else [], "hits": 0})

    monkeypatch.setattr(requests, "get", fake_get)
    return calls


def test_each_city_is_searched_per_keyword_with_the_profile_radius(tmp_path, monkeypatch):
    calls = record(monkeypatch)
    make(tmp_path).fetch({**SG, "locations": ["Barcelona, Spain"]})
    assert [(c["keywords"], c["location"], c["radius"], c["locale_code"]) for c in calls] == [
        ("administrativa", "Barcelona", 25, "es_ES"), ("secretaria", "Barcelona", 25, "es_ES")]


def test_the_radius_is_the_default_nearby_km_when_the_profile_has_none(tmp_path, monkeypatch):
    calls = record(monkeypatch)
    make(tmp_path).fetch(P)
    assert calls[0]["radius"] == DEFAULT_NEARBY_KM


def test_every_city_is_searched_on_its_own_country_edition(tmp_path, monkeypatch):
    calls = record(monkeypatch)
    make(tmp_path, locales={"ES": ["es_ES"], "FR": ["fr_FR"]}).fetch({**P, "locations": ["Barcelona, Spain", "Paris, France"]})
    assert [(c["location"], c["locale_code"]) for c in calls] == [("Barcelona", "es_ES"), ("Paris", "fr_FR")]


def test_remote_is_searched_with_each_remote_word_and_no_place(tmp_path, monkeypatch):
    calls = record(monkeypatch)
    make(tmp_path, remote_words=["remoto", "remote"]).fetch({**SG, "keywords": ["administrativa"]})
    assert [c["keywords"] for c in calls] == ["administrativa", "administrativa remoto", "administrativa remote"]
    assert all("location" not in c and "radius" not in c for c in calls[1:])


def test_remote_is_searched_on_each_edition_of_the_profile_reach(tmp_path, monkeypatch):
    calls = record(monkeypatch)
    src = make(tmp_path, locales={"ES": ["es_ES"], "BE": ["fr_BE", "nl_BE"]}, remote_words=["remote"])
    src.config["remote_countries"] = {"en": ["Belgium"]}
    src.fetch({**P, "languages": ["en"], "locations": ["Barcelona, Spain", "Remote"]})
    assert [(c["locale_code"], c["keywords"], c.get("location")) for c in calls] == [
        ("es_ES", "a", "Barcelona"), ("es_ES", "a remote", None), ("fr_BE", "a remote", None), ("nl_BE", "a remote", None)]


def test_a_profile_without_remote_runs_no_remote_search(tmp_path, monkeypatch):
    calls = record(monkeypatch)
    make(tmp_path, remote_words=["remoto", "remote"]).fetch(P)
    assert [c["keywords"] for c in calls] == ["a"]


def test_a_country_without_an_edition_is_printed_and_not_cached(tmp_path, monkeypatch, capsys):
    calls = record(monkeypatch)
    src = make(tmp_path, remote_words=["remote"])
    src.config["careerjet"]["locales"] = {"ES": ["es_ES"]}
    src.config["remote_countries"] = {"en": ["Belgium"]}
    src.fetch({**P, "languages": ["en"], "locations": ["Barcelona, Spain", "Remote"]})
    assert "no Careerjet edition listed for BE" in capsys.readouterr().out
    assert [c["locale_code"] for c in calls] == ["es_ES", "es_ES"]          # Spain still searched
    assert src._load_cache() is None


def test_the_ads_words_decide_the_work_mode(tmp_path):
    """P026: the shared work_mode reads the title, the place and the snippet."""
    s = CareerjetSource(with_settings({"cache_dir": str(tmp_path)}))
    remote = s.normalize({"title": "Administrador Sistemas | Linux | Remoto", "url": "u", "locations": "Madrid"})
    assert (remote["remote"], remote["location"], remote["tags"]) == (True, "Madrid", [])
    hybrid = s.normalize({"title": "HRBP con inglés", "url": "u", "locations": "Madrid",
                          "description": "de Recursos Humanos. Ofrece 2 días de teletrabajo."})
    assert (hybrid["remote"], hybrid["location"], hybrid["tags"]) == (False, "Madrid (hybrid)", ["hybrid"])
    on_site = s.normalize({"title": "Administrativa", "url": "u", "locations": "Madrid", "description": "Jornada completa."})
    assert (on_site["remote"], on_site["location"], on_site["tags"]) == (False, "Madrid", [])


def test_an_ad_found_by_a_city_and_a_remote_search_is_kept_once(tmp_path, monkeypatch):
    record_ = record(monkeypatch, lambda params: [{**AD_28, "date": "", "url": f"https://jobviewtrack.com/v2/{params['keywords']}"}])
    recs = make(tmp_path, remote_words=["remoto"]).fetch({**P, "locations": ["Barcelona, Spain", "Remote"]})
    assert len(record_) == 2 and len(recs) == 1


def test_an_ad_repeated_on_one_page_is_kept_once(tmp_path, monkeypatch):
    """P493: the same ad twice on one page, under two links (seen live: Gameloft's Senior Product Manager)."""
    record(monkeypatch, lambda params: [{**job(1), "url": "https://x/a"}, {**job(1), "url": "https://x/b"}, job(2)])
    recs = make(tmp_path).fetch(P)
    assert [r["url"] for r in recs] == ["https://x/a", "https://x/2"]


def test_the_list_is_walked_with_offset_past_200_jobs(tmp_path, monkeypatch):
    """299 hits at 20 per call: `page` would stop at 10 (200 jobs); offset reaches all of them."""
    offsets = []

    def fake_get(url, params=None, **kw):
        assert "page" not in params
        start = params.get("offset", 0)
        offsets.append(start)
        return Resp(200, {"jobs": [job(n) for n in range(start, min(start + 20, 299))], "hits": 299, "pages": 15})

    monkeypatch.setattr(requests, "get", fake_get)
    recs = make(tmp_path).fetch(P)
    assert len(recs) == 299
    assert offsets == list(range(0, 300, 20))          # the first call sends no offset, the last one 280


def test_pages_stop_when_no_new_job(tmp_path, monkeypatch):
    calls = []

    def fake_get(url, params=None, **kw):
        calls.append(params.get("offset", 0))
        return Resp(200, {"jobs": [job(1)], "hits": 500})   # a site repeating the same page

    monkeypatch.setattr(requests, "get", fake_get)
    assert len(make(tmp_path).fetch(P)) == 1
    assert len(calls) == 2


def test_the_page_ceiling_is_reported_not_silent(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(requests, "get", lambda url, params=None, **kw: Resp(
        200, {"jobs": [job(n) for n in range(params.get("offset", 0), params.get("offset", 0) + 20)], "hits": 299}))
    s = CareerjetSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0}, "limits": {"max_pages_per_source": 3},
                                       "careerjet": {"api_key": "k", "user_ip": "203.0.113.5"}}))
    assert len(s.fetch(P)) == 60
    assert "stopped at the page limit (limits.max_pages_per_source=3)" in capsys.readouterr().out
    assert s.page_limit_reached and not s.fetch_completed


def test_the_offset_limit_without_hits_is_a_warning_not_a_crash(tmp_path, monkeypatch, capsys):
    """P494: an answer without `hits`, past offset 999, ends the search with its warning."""
    monkeypatch.setattr(requests, "get", lambda url, params=None, **kw: Resp(
        200, {"jobs": [job(n) for n in range(params.get("offset", 0), params.get("offset", 0) + 20)], "pages": 100}))
    s = CareerjetSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                                       "limits": {"max_pages_per_source": 60},
                                       "careerjet": {"api_key": "k", "user_ip": "203.0.113.5"}}))
    assert len(s.fetch(P)) == 1000
    assert "the API's offset limit (999) is reached" in capsys.readouterr().out
    assert not s.fetch_completed


def test_403_explains_the_ip_whitelist(tmp_path, monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: Resp(403, text='{"error":"Unauthorized access from IP 1.2.3.4"}'))
    with pytest.raises(RuntimeError, match="whitelist"):
        make(tmp_path).fetch(P)


def test_no_api_key_runs_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: pytest.fail("no request expected"))
    assert CareerjetSource(with_settings({"cache_dir": str(tmp_path)})).fetch(P) == []


def test_the_date_becomes_a_day_and_the_snippet_is_the_description(tmp_path):
    s = CareerjetSource(with_settings({"cache_dir": str(tmp_path)}))
    job = s.normalize({"title": "Administrativo/a", "url": "https://jobviewtrack.com/v2/x", "company": "IMAN",
                       "locations": "Barcelona", "date": "Fri, 25 Sep 2026 01:51:39 GMT",
                       "description": " gestión <b>administrativa</b> y logística "})
    assert job["date_posted"] == "2026-09-25"
    assert job["description"] == "gestión administrativa y logística"


def test_a_missing_or_odd_date_is_none(tmp_path):
    s = CareerjetSource(with_settings({"cache_dir": str(tmp_path)}))
    assert s.normalize({"title": "x", "url": "u", "date": ""})["date_posted"] is None
    assert s.normalize({"title": "x", "url": "u", "date": "yesterday"})["date_posted"] is None


def test_the_users_public_ip_is_sent_when_none_is_configured(tmp_path, monkeypatch):
    sent = []

    def fake_get(url, params=None, **kw):
        if "ipify" in url:
            return Resp(200, text=" 198.51.100.7\n")
        sent.append(params)
        return Resp(200, {"jobs": [], "hits": 0})

    monkeypatch.setattr(requests, "get", fake_get)
    s = CareerjetSource(with_settings({"cache_dir": str(tmp_path), "careerjet": {"api_key": "k"}}))
    s.fetch(P)
    assert sent[0]["user_ip"] == "198.51.100.7"


def test_a_configured_ip_wins_and_no_lookup_happens(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(requests, "get", lambda url, params=None, **kw:
                        sent.append((url, params)) or Resp(200, {"jobs": [], "hits": 0}))
    make(tmp_path).fetch(P)
    assert [u for u, _ in sent] == [cj._API_URL]                      # only the search call
    assert sent[0][1]["user_ip"] == "203.0.113.5"


def test_the_user_agent_header_is_identify_as(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(requests, "get", lambda url, params=None, headers=None, **kw:
                        sent.append((params, headers)) or Resp(200, {"jobs": [], "hits": 0}))
    CareerjetSource(with_settings({"cache_dir": str(tmp_path), "identify_as": "Mozilla/5.0 test",
                                   "waits": {"pause_between_requests_seconds": 0},
                                   "careerjet": {"api_key": "k", "user_ip": "203.0.113.5"}})).fetch(P)
    assert sent[0][0]["user_agent"] == sent[0][1]["User-Agent"] == "Mozilla/5.0 test"


# The same ad as the API sent it on 28 and 29 Sept 2026: new tracking link, new date, other snippet
AD_28 = {"title": "Administrativo/a con Inglés- Zona Franca", "company": "Adecco", "locations": "Barcelona",
         "url": "https://jobviewtrack.com/v2/Mou7N8x8WwnP", "date": "Thu, 10 Sep 2026 22:49:25 GMT",
         "description": "…apoyo al <b>administrativo</b>…"}
AD_29 = {**AD_28, "url": "https://jobviewtrack.com/v2/-uO-LDpVe0Ms", "date": "Mon, 28 Sep 2026 05:04:09 GMT",
         "description": "…gestión <b>administrativa</b>…"}


def test_same_ad_same_id_across_days():
    assert cj._ad_id(AD_28) == cj._ad_id(AD_29)


def test_spacing_and_case_do_not_matter():
    assert cj._ad_id({**AD_28, "title": "  administrativo/a con inglés-  Zona Franca "}) == cj._ad_id(AD_28)


def test_other_ad_other_id():
    assert cj._ad_id({**AD_28, "locations": "Madrid"}) != cj._ad_id(AD_28)
    assert cj._ad_id({**AD_28, "company": "Randstad"}) != cj._ad_id(AD_28)


def test_an_ad_found_by_two_keywords_is_kept_once(tmp_path, monkeypatch):
    # each keyword's search returns the same ad under a new tracking link
    monkeypatch.setattr(requests, "get", lambda url, params=None, **kw: Resp(
        200, {"jobs": [{**AD_28, "date": "", "url": f"https://jobviewtrack.com/v2/{params['keywords']}"}], "hits": 1}))
    assert len(make(tmp_path).fetch({**P, "keywords": ["administrativa", "auxiliar administrativo"]})) == 1


# P025 errors, P382 time limit, P337 wait, P281 last-run date, P472 no fallback

def test_a_failed_search_is_printed_listed_and_the_others_still_run(tmp_path, monkeypatch, capsys):
    def fake_get(url, params=None, **kw):
        return Resp(500) if params["keywords"] == "secretaria" else Resp(200, {"jobs": [job(1)], "hits": 1})

    monkeypatch.setattr(requests, "get", fake_get)
    src = make(tmp_path)
    recs = src.fetch({**P, "keywords": ["secretaria", "administrativa"]})
    assert len(recs) == 1                                              # the second search ran
    assert "search 'secretaria' in Barcelona (es_ES) failed, error: HTTP 500" in capsys.readouterr().out
    assert [s["search"] for s in src.searches_not_fetched] == ["'secretaria' in Barcelona (es_ES)"]
    assert not src.fetch_completed and src._load_cache() is None


def test_a_403_stops_the_source_after_one_request(tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(requests, "get", lambda *a, **k: asked.append(1) or Resp(403, text="Unauthorized access from IP 1.2.3.4"))
    with pytest.raises(RuntimeError, match="whitelist"):
        make(tmp_path).fetch({**P, "keywords": ["a", "b", "c"]})
    assert len(asked) == 1


def test_a_complete_fetch_is_marked_complete_and_cached(tmp_path, monkeypatch):
    record(monkeypatch, lambda params: [job(1)])
    src = make(tmp_path)
    src.fetch(P)
    assert src.fetch_completed and src._load_cache() is not None


def test_a_search_over_its_time_limit_is_stopped_and_the_next_one_runs(tmp_path, monkeypatch, capsys):
    clock = iter(range(0, 10**6, 1000))
    monkeypatch.setattr(base.time, "monotonic", lambda: float(next(clock)))
    asked = []
    monkeypatch.setattr(requests, "get", lambda *a, **k: asked.append(1))
    src = CareerjetSource(with_settings({"cache_dir": str(tmp_path), "limits": {"stop_search_after_seconds": 300},
                                         "careerjet": {"api_key": "k", "user_ip": "203.0.113.5"}}))
    assert src.fetch({**P, "keywords": ["a", "b"]}) == []
    assert asked == []
    assert [s["search"] for s in src.searches_not_fetched] == ["'a' in Barcelona (es_ES)", "'b' in Barcelona (es_ES)"]
    assert "search 'a' in Barcelona (es_ES) stopped after 300s" in capsys.readouterr().out
    assert not src.fetch_completed and src._load_cache() is None


def test_requests_are_spaced_as_the_wait_list_says(tmp_path, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(base.time, "sleep", lambda seconds: now.__setitem__(0, now[0] + seconds))
    asked = []
    monkeypatch.setattr(requests, "get", lambda *a, **k: asked.append(now[0]) or Resp(200, {"jobs": [job(len(asked))], "hits": 99}))
    src = CareerjetSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 7},
                                         "limits": {"max_pages_per_source": 3}, "careerjet": {"api_key": "k", "user_ip": "203.0.113.5"}}))
    src.fetch({**P, "keywords": ["a", "b"]})
    assert asked == [1000, 1007, 1014, 1021, 1028, 1035]               # 3 pages of each of the 2 searches


def test_paging_stops_at_the_first_ad_older_than_the_last_run(tmp_path, monkeypatch, capsys):
    pages = []

    def fake_get(url, params=None, **kw):
        pages.append(params.get("offset", 0))
        return Resp(200, {"jobs": [{**job(1), "date": "Fri, 25 Sep 2026 01:51:39 GMT"},
                                   {**job(2), "date": "Tue, 22 Sep 2026 01:51:39 GMT"},
                                   {**job(3), "date": "Tue, 15 Sep 2026 01:51:39 GMT"},
                                   {**job(4), "date": "Mon, 14 Sep 2026 01:51:39 GMT"}], "hits": 400})

    monkeypatch.setattr(requests, "get", fake_get)
    src = make(tmp_path)
    src.since_date = date(2026, 9, 20)
    recs = src.fetch(P)
    assert [r["title"] for r in recs] == ["Admin 1", "Admin 2"]        # the two ads since the 20th
    assert pages == [0]                                               # no second page
    assert "jobs from 2026-09-20 (last complete run)" in capsys.readouterr().out
    assert src.fetch_completed


def test_an_ad_without_a_date_is_kept_and_paging_goes_on(tmp_path, monkeypatch):
    record(monkeypatch, lambda params: [job(1)])
    src = make(tmp_path)
    src.since_date = date(2026, 9, 20)
    assert len(src.fetch(P)) == 1


def test_a_missing_identify_as_stops_the_run_with_its_name(tmp_path):
    config = with_settings({"cache_dir": str(tmp_path), "careerjet": {"api_key": "k", "user_ip": "203.0.113.5"}})
    del config["identify_as"]
    with pytest.raises(ValueError, match="config/settings.yaml has no identify_as"):
        CareerjetSource(config)


def test_the_page_after_a_page_of_known_ads_is_still_read(tmp_path, monkeypatch):
    """The first page of the second search holds only ads the first search found: the next page is read."""
    def fake_get(url, params=None, **kw):
        offset = params.get("offset", 0)
        if params["keywords"] == "a":
            return Resp(200, {"jobs": [job(1), job(2)], "hits": 2})
        return Resp(200, {"jobs": [job(1), job(2)] if offset == 0 else [job(3)], "hits": 3})

    monkeypatch.setattr(requests, "get", fake_get)
    recs = make(tmp_path).fetch({**P, "keywords": ["a", "b"]})
    assert [r["title"] for r in recs] == ["Admin 1", "Admin 2", "Admin 3"]
