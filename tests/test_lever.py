"""P160 (R10): a token that answers an error (404, 403, 429, 5xx) is printed and listed as not fetched, the
other tokens are read, nothing is cached. Fake answer, no network.
P354 (R9, S41): a remote job's location names no country but Lever's own country code, so it is appended
to it when the location does not already name one; a bare place then means where the person must live
(REMOTE_PLACE_IS_RESIDENCE). Jobs from the live boards (2026-10-28). Fake answer, no network.
P522: a company that left Lever is not in DEFAULT_TOKENS. Fake answer, no network.
P525: a job offered in several places gets no appended country (the company's own country is
right for only one of them and would make another unresolvable); each bare place then resolves
on its own name. Fake answer, no network.
P407 (R12, S18): each token is one search; past limits.stop_search_after_seconds before its
request, no request is sent, the token is printed and listed as not fetched, and the next token
is tried.
P161 (R11, S8): each token's request is on the same host; each one after the first waits
waits.pause_between_requests_seconds.
P585 (R10, S54): a token's answer with no job says which kind it was. Fake answer, no network."""
import json
from pathlib import Path

from conftest import with_settings
from storage import db
import fetch.base as base
from discovery.sources.passive import lever

TOKENS = {"a": "A", "b": "B", "c": "C"}
PROFILE = {"locations": ["Barcelona, Spain", "Remote"], "languages": ["en"]}


class Resp:
    def __init__(self, status_code=200, jobs=()):
        self.status_code, self._jobs = status_code, list(jobs)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise lever.requests.exceptions.HTTPError(f"{self.status_code} Client Error")

    def json(self):
        return self._jobs


def _site(monkeypatch, codes=None):
    """Tokens a, b, c: each answers its code in `codes` (default 200) with one job; every url asked is recorded."""
    asked = []

    def get(url, **kwargs):
        asked.append(url)
        token = url.rsplit("/", 1)[-1].split("?")[0]
        return Resp((codes or {}).get(token, 200), [{"id": token, "text": "Product Ops"}])

    monkeypatch.setattr(lever, "DEFAULT_TOKENS", TOKENS)
    monkeypatch.setattr(lever.requests, "get", get)
    return asked


def _make(tmp_path, **config):
    return lever.LeverSource(with_settings({"cache_dir": str(tmp_path),
                                             "waits": {"pause_between_requests_seconds": 0}, **config}))


def test_ledger_is_not_a_default_token():
    """P522: Ledger left Lever (own site at careers.ledger.com); its token is no longer checked."""
    assert "ledger" not in lever.DEFAULT_TOKENS


def test_a_token_that_fails_is_reported(monkeypatch, tmp_path, capsys):
    """P160 (R10): a token that answers 404 or 500 is printed and listed as not fetched; the other tokens are
    read; the partial result is not cached."""
    _site(monkeypatch, {"b": 404, "c": 500})
    source = _make(tmp_path)
    records = source.fetch({})
    assert [r["_token"] for r in records] == ["a"]
    assert [(s["search"], s["reason"]) for s in source.searches_not_fetched] == [
        ("token b", "error: 404 Client Error"), ("token c", "error: 500 Client Error")]
    out = capsys.readouterr().out
    assert "search token b failed" in out and "search token c failed" in out
    assert not list(tmp_path.glob("lever*.json"))


def test_the_fetch_is_complete_only_when_every_token_was_read(monkeypatch, tmp_path):
    """P160 (R10): every token read: the fetch is complete; a token failed: not complete."""
    _site(monkeypatch)
    source = _make(tmp_path)
    source.fetch({})
    assert source.fetch_completed is True

    _site(monkeypatch, {"c": 429})
    source = _make(tmp_path / "failed")
    source.fetch({})
    assert source.fetch_completed is False


def test_each_token_waits_the_pause_between_requests(monkeypatch, tmp_path):
    """P161 (R11): the tokens are on one host: each request after the first waits
    waits.pause_between_requests_seconds."""
    now, slept = [1000.0], []
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])

    def sleep(seconds):
        slept.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(base.time, "sleep", sleep)
    _site(monkeypatch)
    _make(tmp_path, waits={"pause_between_requests_seconds": 2}).fetch({})
    assert slept == [2, 2]


def test_a_token_over_its_time_limit_is_not_asked_for(monkeypatch, tmp_path, capsys):
    """P407 (R12, S18): each token is one search; past limits.stop_search_after_seconds before its
    request, no request is sent, the token is printed and listed as not fetched, and the next token
    is tried."""
    clock = iter(range(0, 10**6, 1000))
    monkeypatch.setattr(base.time, "monotonic", lambda: float(next(clock)))
    asked = _site(monkeypatch)
    source = _make(tmp_path, limits={"stop_search_after_seconds": 300})
    assert source.fetch({}) == []
    assert asked == []
    assert [s["search"] for s in source.searches_not_fetched] == ["token a", "token b", "token c"]
    assert "search token a stopped after 300s" in capsys.readouterr().out
    assert source.fetch_completed is False


def _raw(title, location, country, workplace="remote", all_locations=None, **extra):
    return {"id": title, "text": title, "country": country, "workplaceType": workplace,
            "categories": {"location": location, "allLocations": all_locations or ([location] if location else [])},
            **extra}


def test_the_jobs_own_country_code_is_appended_when_its_location_names_none(tmp_path):
    """P354 (R9): Lever's country code (categories has no per-city country) is attached to a bare place
    ("Madrid" + "ES" → "Madrid, ES"); a location that already names a country is unchanged ("France Remote")."""
    source = lever.LeverSource(with_settings({"cache_dir": str(tmp_path)}))
    jobs = [source.normalize(_raw("Account Executive, Iberia", "Madrid", "ES")),       # Contentsquare
            source.normalize(_raw("Senior Data Engineer", "France Remote", "FR")),      # Aircall
            source.normalize(_raw("EPM Consultant - DACH", "Remote", "DE")),            # Pigment
            source.normalize(_raw("No location", "", "US"))]

    assert [job["location"] for job in jobs] == ["Madrid, ES", "France Remote", "Remote, DE", ""]


def test_a_remote_job_listed_only_in_a_town_of_another_country_is_dropped(tmp_path):
    """P354 (R9, S41): a lever remote job's location is where the applicant must live; a town only in
    other countries drops it, one in the profile's country keeps it."""
    source = lever.LeverSource(with_settings({"cache_dir": str(tmp_path)}))
    jobs = [source.normalize(_raw("AMER Solutions Consultant", "Austin, Texas", "US")),          # Pigment
            source.normalize(_raw("Enterprise Account Executive, Iberia", "Madrid", "ES")),      # Pigment
            source.normalize(_raw("Senior Data Engineer", "Lyon", "FR")),                        # Agicap
            source.normalize(_raw("Backend Engineer, Hybrid", "Munich", "DE", workplace="hybrid")),
            source.normalize(_raw("Remote Engineer", "Lyon", None))]                             # no country given

    assert [source._matches_profile(job, PROFILE) for job in jobs] == [False, True, False, False, False]


def test_a_hybrid_job_offered_in_several_places_none_near_the_profile_is_dropped(tmp_path):
    """P524: `allLocations` joined with "; " (not ", ") so the shared place reader sees several places,
    not one city narrowed by a region or US state; a job far from the profile in all of them is dropped,
    one offered in Barcelona among several places is kept."""
    source = lever.LeverSource(with_settings({"cache_dir": str(tmp_path)}))
    far = source.normalize(_raw("Spontaneous application", "Lyon", None, workplace="on-site",
                                 all_locations=["Lyon", "Munich"]))
    near = source.normalize(_raw("Account Executive", "Lyon", None, workplace="on-site",
                                  all_locations=["Barcelona", "Lyon"]))

    assert far["location"] == "Lyon; Munich"
    assert source._matches_profile(far, PROFILE) is False
    assert source._matches_profile(near, PROFILE) is True


def test_a_job_offered_in_several_places_keeps_no_appended_country(tmp_path):
    """P525: the company's own country (FR for Pigment) named only once is right for only one of
    several places; attached to "London" too it would make "London, FR" unresolvable (no such
    place) instead of far, so the whole job stayed kept. No country is appended when there are
    several places; each bare place then resolves on its own name and the job is dropped."""
    source = lever.LeverSource(with_settings({"cache_dir": str(tmp_path)}))
    far = source.normalize(_raw("Senior Platform Engineer", "Paris", "FR", workplace="on-site",
                                 all_locations=["Paris", "London"]))

    assert far["location"] == "Paris; London"
    assert source._matches_profile(far, PROFILE) is False


def test_remote_and_hybrid_come_from_the_ads_own_words(tmp_path):
    """P162: remote / hybrid comes from the ad's own words (work_mode.py), not the plugin's own
    "remote" word test; a hybrid job is tagged "(hybrid)", even when its site flag or location
    says "Remote"."""
    source = lever.LeverSource(with_settings({"cache_dir": str(tmp_path)}))
    raw_hybrid = _raw("Platform Engineer", "Remote", "DE", workplace="remote")
    raw_hybrid["description"] = "This hybrid role requires 2 days per week in our Berlin office."
    raw_onsite = _raw("Support Engineer", "Berlin", "DE", workplace="on-site")

    hybrid = source.normalize(raw_hybrid)
    onsite = source.normalize(raw_onsite)

    assert (hybrid["remote"], "hybrid" in hybrid["tags"], hybrid["location"]) == (False, True, "Remote, DE (hybrid)")
    assert (onsite["remote"], "hybrid" in onsite["tags"]) == (False, False)


def test_the_date_comes_from_the_shared_date_value(tmp_path, monkeypatch):
    """P162: date_posted is dates.date_value of the board's own createdAt, not the plugin's own
    copy (Unix milliseconds in local time)."""
    seen = []
    monkeypatch.setattr(lever, "date_value", lambda v: seen.append(v) or "2026-10-20")
    source = lever.LeverSource(with_settings({"cache_dir": str(tmp_path)}))
    job = source.normalize(_raw("Support Engineer", "Berlin", "DE", createdAt=1759312275000))

    assert seen == [1759312275000]
    assert job["date_posted"] == "2026-10-20"


def test_a_loose_remote_flag_is_tagged(tmp_path):
    """V37.3: "remote" in the location is loose; the work type (workplaceType remote) is clear."""
    source = lever.LeverSource(with_settings({"cache_dir": str(tmp_path)}))
    loose = source.normalize(_raw("Senior Data Engineer", "France Remote", "FR", workplace="unspecified"))
    clear = source.normalize(_raw("Senior Data Engineer", "France Remote", "FR"))
    assert (loose["remote"], "loose_remote" in loose["tags"], db.listing_values(loose)[1]) == (True, True, '["unknown"]')
    assert (clear["remote"], "loose_remote" in clear["tags"], db.listing_values(clear)[1]) == (True, False, '["remote"]')


def test_the_sites_work_type_decides_when_the_ad_says_nothing(tmp_path):
    """V37.6: when the ad's words say nothing, the work type decides (remote, hybrid, on-site); "remote" in the
    location counts only when the work type is unspecified. Pigment, "Remote, DE", workplaceType hybrid (2026-12-04)."""
    source = lever.LeverSource(with_settings({"cache_dir": str(tmp_path)}))
    hybrid = source.normalize(_raw("Solution Consultant - Germany", "Remote", "DE", workplace="hybrid"))
    on_site = source.normalize(_raw("Solution Consultant - Germany", "Remote", "DE", workplace="on-site"))
    worded = source.normalize(_raw("Solution Consultant - Germany", "Remote", "DE", workplace="hybrid",
                                   description="This is a fully remote role."))
    assert (hybrid["remote"], hybrid["location"], "hybrid" in hybrid["tags"], "loose_remote" in hybrid["tags"]) == (
        False, "Remote, DE (hybrid)", True, False)
    assert (on_site["remote"], "hybrid" in on_site["tags"], "loose_remote" in on_site["tags"]) == (False, False, False)
    assert worded["remote"] is True
    assert source._matches_profile(hybrid, {"locations": ["Remote"], "languages": ["en"]}) is False


def test_a_token_with_no_job_says_which_kind_of_answer_it_was(monkeypatch, tmp_path, capsys):
    """P585 (R10, S54): a token's answer with an empty job list (the live token lever) is read and named an
    empty data list; an answer with no job list is named so and listed as not fetched; a token with jobs is
    named nothing."""
    empty = json.loads((Path(__file__).parent / "data" / "lever" / "board_with_no_job.json").read_text("utf-8"))
    answers = {"a": [{"id": "a", "text": "Product Ops"}], "b": empty, "c": {"ok": True}}

    def get(url, **kwargs):
        resp = Resp()
        resp._jobs = answers[url.rsplit("/", 1)[-1].split("?")[0]]
        return resp

    monkeypatch.setattr(lever, "DEFAULT_TOKENS", TOKENS)
    monkeypatch.setattr(lever.requests, "get", get)
    source = _make(tmp_path)
    assert [r["_token"] for r in source.fetch({})] == ["a"]
    assert source.empty_answers == [{"search": "token b", "kind": base.EMPTY_DATA_LIST},
                                    {"search": "token c", "kind": base.NO_JOB_LIST}]
    assert [(s["search"], s["reason"]) for s in source.searches_not_fetched] == [
        ("token c", f"error: {base.NO_JOB_LIST}")]
    assert "token b: no job, empty data list" in capsys.readouterr().out
