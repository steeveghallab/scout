import pytest
import requests

from conftest import with_settings
import discovery.sources.passive.careerjet as cj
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


def test_asks_for_spain_and_the_profile_location_per_keyword(tmp_path, monkeypatch):
    calls = []

    def fake_get(url, params=None, headers=None, timeout=None):
        calls.append(params)
        return Resp(200, {"jobs": [job(len(calls))], "pages": 1})

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(cj.time, "sleep", lambda s: None)
    recs = make(tmp_path).fetch({"keywords": ["administrativa", "secretaria"], "locations": ["Remote", "Barcelona"]})
    assert len(recs) == 2
    assert [c["keywords"] for c in calls] == ["administrativa", "secretaria"]   # one query per keyword
    assert all(c["locale_code"] == "es_ES" and c["location"] == "Barcelona" for c in calls)


def test_the_city_is_sent_without_its_country(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(requests, "get", lambda *a, **k: seen.append(k["params"]) or Resp(200, {"jobs": [], "pages": 1}))
    make(tmp_path).fetch({"keywords": ["a"], "locations": ["Remote", "Madrid, Spain"]})
    assert seen[0]["location"] == "Madrid"


def test_locale_can_be_changed_in_the_config(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(requests, "get", lambda *a, **k: seen.append(k["params"]) or Resp(200, {"jobs": [], "pages": 1}))
    make(tmp_path, search_country="en_GB").fetch({"keywords": ["a"], "locations": ["Remote"]})
    assert seen[0]["locale_code"] == "en_GB" and "location" not in seen[0]


def test_the_list_is_walked_with_offset_past_200_jobs(tmp_path, monkeypatch):
    """299 hits at 20 per call: `page` would stop at 10 (200 jobs); offset reaches all of them."""
    offsets = []

    def fake_get(url, params=None, **kw):
        assert "page" not in params
        start = params.get("offset", 0)
        offsets.append(start)
        return Resp(200, {"jobs": [job(n) for n in range(start, min(start + 20, 299))], "hits": 299, "pages": 15})

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(cj.time, "sleep", lambda s: None)
    recs = make(tmp_path).fetch({"keywords": ["a"]})
    assert len(recs) == 299
    assert offsets == list(range(0, 300, 20))          # the first call sends no offset, the last one 280


def test_pages_stop_when_no_new_job(tmp_path, monkeypatch):
    calls = []

    def fake_get(url, params=None, **kw):
        calls.append(params.get("offset", 0))
        return Resp(200, {"jobs": [job(1)], "hits": 500})   # a site repeating the same page

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(cj.time, "sleep", lambda s: None)
    assert len(make(tmp_path).fetch({"keywords": ["a"]})) == 1
    assert len(calls) == 2


def test_the_page_ceiling_is_reported_not_silent(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(requests, "get", lambda url, params=None, **kw: Resp(
        200, {"jobs": [job(n) for n in range(params.get("offset", 0), params.get("offset", 0) + 20)], "hits": 299}))
    monkeypatch.setattr(cj.time, "sleep", lambda s: None)
    s = CareerjetSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0}, "limits": {"max_pages_per_source": 3},
                                       "careerjet": {"api_key": "k", "user_ip": "203.0.113.5"}}))
    assert len(s.fetch({"keywords": ["a"]})) == 60
    assert "60 of 299 jobs fetched" in capsys.readouterr().out


def test_403_explains_the_ip_whitelist(tmp_path, monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: Resp(403, text='{"error":"Unauthorized access from IP 1.2.3.4"}'))
    with pytest.raises(RuntimeError, match="whitelist"):
        make(tmp_path).fetch({"keywords": ["a"]})


def test_no_api_key_runs_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: pytest.fail("no request expected"))
    assert CareerjetSource(with_settings({"cache_dir": str(tmp_path)})).fetch({"keywords": ["a"]}) == []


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
    s.fetch({"keywords": ["a"]})
    assert sent[0]["user_ip"] == "198.51.100.7"


def test_a_configured_ip_and_agent_win_and_no_lookup_happens(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(requests, "get", lambda url, params=None, **kw:
                        sent.append((url, params)) or Resp(200, {"jobs": [], "hits": 0}))
    make(tmp_path, identify_as="Mozilla/5.0 test").fetch({"keywords": ["a"]})
    assert [u for u, _ in sent] == [cj._API_URL]                      # only the search call
    assert sent[0][1]["user_ip"] == "203.0.113.5" and sent[0][1]["user_agent"] == "Mozilla/5.0 test"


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
        200, {"jobs": [{**AD_28, "url": f"https://jobviewtrack.com/v2/{params['keywords']}"}], "hits": 1}))
    monkeypatch.setattr(cj.time, "sleep", lambda s: None)
    assert len(make(tmp_path).fetch({"keywords": ["administrativa", "auxiliar administrativo"]})) == 1
