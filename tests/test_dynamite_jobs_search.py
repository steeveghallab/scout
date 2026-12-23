from datetime import date, datetime, timedelta, timezone

from conftest import with_settings
import discovery.base as base
import discovery.sources.passive.dynamite_jobs as dj
from discovery.sources.passive.dynamite_jobs import DynamiteJobsSource


def _hit(id_, text="A real job description, long enough to pass the minimum length check."):
    return {"objectID": id_, "status": "published", "description": text, "locationSlugs": []}


def _response(hits, nb_pages=1, nb_hits=None):
    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"results": [{"hits": hits, "nbHits": len(hits) if nb_hits is None else nb_hits,
                                 "nbPages": nb_pages}]}
    return FakeResponse()


def test_dynamite_jobs_error_keeps_pages_read_and_is_not_cached(tmp_path, monkeypatch, capsys):
    """P039 (R10): a request that fails is an error of its keyword's search only: it is printed and
    listed as not fetched, the jobs of the pages read before it are kept, the other keyword's search
    still runs, and nothing is cached."""
    monkeypatch.setattr(DynamiteJobsSource, "_search_key", lambda self: ("KEY", "prod_jobs"))
    calls = []

    def fake_post(url, headers, json, timeout):
        keyword = json["requests"][0]["query"]
        calls.append(keyword)
        if keyword == "Product Ops":
            if json["requests"][0]["page"] == 0:
                return _response([_hit("1"), _hit("2")], nb_pages=2)
            raise RuntimeError("503 Service Unavailable")
        return _response([_hit("3")])

    monkeypatch.setattr(dj.requests, "post", fake_post)
    source = DynamiteJobsSource(with_settings({"cache_dir": str(tmp_path),
                                               "waits": {"pause_between_requests_seconds": 0},
                                               "limits": {"max_pages_per_source": 20}}))
    recs = source.fetch({"keywords": ["Product Ops", "Agile Coach"], "locations": ["Remote"]})
    assert [r["objectID"] for r in recs] == ["1", "2", "3"]
    assert [s["search"] for s in source.searches_not_fetched] == ["'Product Ops'"]
    assert "search 'Product Ops' failed" in capsys.readouterr().out
    assert not list(tmp_path.glob("dynamite_jobs*.json"))


def test_dynamite_jobs_asks_only_since_the_last_run_and_marks_fetch_complete(tmp_path, monkeypatch, capsys):
    """P284 (R7): each keyword's search asks the index for jobs since the profile's last complete run
    (first run: one month back) with a `publishedAt` numeric filter, and the fetch is marked complete
    once every keyword is read."""
    monkeypatch.setattr(DynamiteJobsSource, "_search_key", lambda self: ("KEY", "prod_jobs"))
    filters_asked = []

    def fake_post(url, headers, json, timeout):
        req = json["requests"][0]
        filters_asked.append(req["numericFilters"])
        assert headers["Referer"] == "https://dynamitejobs.com/"
        return _response([_hit(req["query"])])

    monkeypatch.setattr(dj.requests, "post", fake_post)
    source = DynamiteJobsSource(with_settings({"cache_dir": str(tmp_path),
                                               "waits": {"pause_between_requests_seconds": 0},
                                               "limits": {"max_pages_per_source": 20}}))
    since_date = date.today() - timedelta(days=7)
    source.since_date = since_date
    source.fetch({"keywords": ["Product Ops", "Agile Coach"], "locations": ["Remote"]})

    since_ms = int(datetime.combine(since_date, datetime.min.time(), tzinfo=timezone.utc).timestamp() * 1000)
    assert filters_asked == [[f"publishedAt>={since_ms}"]] * 2
    assert source.fetch_completed
    assert f"jobs from {since_date.isoformat()} (last complete run)" in capsys.readouterr().out


def _source(tmp_path, max_pages=20):
    return DynamiteJobsSource(with_settings({"cache_dir": str(tmp_path),
                                             "waits": {"pause_between_requests_seconds": 0},
                                             "limits": {"max_pages_per_source": max_pages}}))


def test_dynamite_jobs_searches_with_the_key_the_site_gives(tmp_path, monkeypatch):
    """P542 (R10): the search key is asked from the address the listing page asks it from (a POST with an
    empty body); the search sends that key in its headers, to the site's Algolia application, on the index
    the key's answer names."""
    calls = []

    def fake_post(url, headers, json, timeout):
        calls.append((url, json, headers))
        if url == "https://dynamitejobs.com/api/jobs-search-key":
            class KeyAnswer:
                def raise_for_status(self):
                    pass

                def json(self):
                    return {"success": True, "key": "SECURED", "indexName": "prod_jobs", "expiresAt": 1}
            return KeyAnswer()
        return _response([_hit(json["requests"][0]["query"])])

    monkeypatch.setattr(dj.requests, "post", fake_post)
    recs = _source(tmp_path).fetch({"keywords": ["Product Ops", "Agile Coach"], "locations": ["Remote"]})
    assert calls[0][:2] == ("https://dynamitejobs.com/api/jobs-search-key", {})
    for url, body, headers in calls[1:]:
        assert url == "https://49hkl9g3sb-dsn.algolia.net/1/indexes/*/queries"
        assert headers["X-Algolia-Application-Id"] == "49HKL9G3SB"
        assert headers["X-Algolia-API-Key"] == "SECURED"
        assert body["requests"][0]["indexName"] == "prod_jobs"
    assert len(recs) == 2


def test_dynamite_jobs_search_key_not_given_ends_the_source_err(tmp_path, monkeypatch, capsys):
    """P542 (R10): a search key the site does not give is printed with its reason and listed as a search
    not fetched, so the source ends ERR (no job kept), not EMPTY; nothing is searched or cached."""
    calls = []

    def fake_post(url, headers, json, timeout):
        calls.append(url)

        class Refused:
            def raise_for_status(self):
                pass

            def json(self):
                return {"reason": "blocked-user-agent", "success": False}
        return Refused()

    monkeypatch.setattr(dj.requests, "post", fake_post)
    source = _source(tmp_path)
    assert source.fetch({"keywords": ["Product Ops"], "locations": ["Remote"]}) == []
    assert calls == ["https://dynamitejobs.com/api/jobs-search-key"]
    assert [s["search"] for s in source.searches_not_fetched] == ["search key"]
    assert "blocked-user-agent" in source.searches_not_fetched[0]["reason"]
    assert "blocked-user-agent" in capsys.readouterr().out
    assert not list(tmp_path.glob("dynamite_jobs*.json"))


def test_dynamite_jobs_search_stopped_at_the_page_limit_is_reported(tmp_path, monkeypatch, capsys):
    """P542 (R5): a keyword's search with more pages than limits.max_pages_per_source stops there and says
    so (page limit reached), now that the site answers 40 jobs per page."""
    monkeypatch.setattr(DynamiteJobsSource, "_search_key", lambda self: ("KEY", "prod_jobs"))
    pages = iter(range(100))
    monkeypatch.setattr(dj.requests, "post",
                        lambda url, headers, json, timeout: _response([_hit(str(next(pages)))], nb_pages=5))
    source = _source(tmp_path, max_pages=2)
    source.fetch({"keywords": ["Product Ops"], "locations": ["Remote"]})
    assert source.page_limit_reached
    assert "'Product Ops': stopped at the page limit" in capsys.readouterr().out


def test_dynamite_jobs_normalize_detects_language_from_title_and_description(tmp_path):
    """P466 (R3): a title alone is rarely long enough to detect a language from; `normalize` detects
    it from the title and the ad's own description text instead, so an English job is not kept as
    "language cannot be detected" for a profile without English."""
    source = DynamiteJobsSource(with_settings({"cache_dir": str(tmp_path)}))
    job = source.normalize(_hit("1", text="<p>We are looking for an experienced engineer to join "
                                           "our growing remote team and help build our product.</p>")
                            | {"title": "Senior Engineer"})
    assert job["posting_language"] == "en"


def test_dynamite_jobs_normalize_with_no_description_text(tmp_path):
    """P466: a hit with no description text still normalizes (title alone, language likely
    undetected) instead of raising when there is no ad text to add to the title."""
    source = DynamiteJobsSource(with_settings({"cache_dir": str(tmp_path)}))
    job = source.normalize({"slug": "pm", "title": "PM"})
    assert job["posting_language"] is None


def test_dynamite_jobs_location_names_every_region_code(tmp_path):
    """P545 (R13): each region code of `locationSlugs` is saved by the name the site's location filter gives
    it ("western-asia" → "Middle East", "apac" → "APAC"), any other one by its words ("north-africa" →
    "North Africa"); a country code stays as it is."""
    source = DynamiteJobsSource(with_settings({"cache_dir": str(tmp_path)}))
    job = source.normalize(_hit("1") | {"locationSlugs": ["eastern-europe", "apac", "western-asia",
                                                          "european-union", "north-africa", "US"]})
    assert job["location"] == "Remote: Eastern Europe, APAC, Middle East, European Union, North Africa, US"


def test_dynamite_jobs_normalize_drops_an_unusable_published_value(tmp_path):
    """P321: `normalize` reads the publish date with the shared date helper (`dates.date_value`)
    instead of its own copy, so a value that is not an actual date (e.g. 0, Unix-epoch) is left
    blank instead of being read as a real date."""
    source = DynamiteJobsSource(with_settings({"cache_dir": str(tmp_path)}))
    job = source.normalize(_hit("1") | {"publishedAt": 0, "title": "Product Ops"})
    assert job["date_posted"] is None


def test_dynamite_jobs_stopped_by_time_limit_keeps_pages_read_and_runs_the_other_keyword(
        tmp_path, monkeypatch, capsys):
    """P385 (R12, S18): a keyword's search still paging after limits.stop_search_after_seconds stops at
    its next page request; the jobs of the pages already read are kept, and the other keyword still
    runs."""
    monkeypatch.setattr(DynamiteJobsSource, "_search_key", lambda self: ("KEY", "prod_jobs"))
    clock = iter([0, 50, 50, 50, 1000] + [1100] * 20)
    monkeypatch.setattr(base.time, "monotonic", lambda: float(next(clock)))
    calls = []

    def fake_post(url, headers, json, timeout):
        req = json["requests"][0]
        calls.append((req["query"], req["page"]))
        if req["query"] == "Product Ops":
            return _response([_hit("1"), _hit("2")], nb_pages=2)
        return _response([_hit("3")], nb_pages=1)

    monkeypatch.setattr(dj.requests, "post", fake_post)
    source = DynamiteJobsSource(with_settings({"cache_dir": str(tmp_path),
                                               "waits": {"pause_between_requests_seconds": 0},
                                               "limits": {"max_pages_per_source": 20, "stop_search_after_seconds": 300}}))
    recs = source.fetch({"keywords": ["Product Ops", "Agile Coach"], "locations": ["Remote"]})
    assert calls == [("Product Ops", 0), ("Agile Coach", 0)]   # Product Ops page 1 never asked
    assert [r["objectID"] for r in recs] == ["1", "2", "3"]
    assert [s["search"] for s in source.searches_not_fetched] == ["'Product Ops'"]
    assert "search 'Product Ops' stopped after 300s" in capsys.readouterr().out
    assert source.fetch_completed is False


def test_dynamite_jobs_answer_with_no_job_says_which_kind_it_was(tmp_path, monkeypatch, capsys):
    """P563 (R10, S54): a keyword's answer with an empty hit list (the site's live answer to a search with no
    job: `{"hits": [], "nbHits": 0, "nbPages": 0}`) is named an empty data list; an answer with no hit list is
    named so and its search listed as not fetched; a search with jobs is named nothing."""
    monkeypatch.setattr(DynamiteJobsSource, "_search_key", lambda self: ("KEY", "prod_jobs"))
    no_job_list = {"results": [{"nbHits": 0, "page": 0}]}

    def fetch(answers, folder):
        def fake_post(url, headers, json, timeout):
            answer = answers[json["requests"][0]["query"]]

            class Answer:
                def raise_for_status(self):
                    pass

                def json(self):
                    return answer
            return Answer()
        monkeypatch.setattr(dj.requests, "post", fake_post)
        source = _source(tmp_path / folder)
        return source, source.fetch({"keywords": ["Product Ops", "Agile Coach"], "locations": ["Remote"]})

    source, recs = fetch({"Product Ops": {"results": [{"hits": [_hit("1")], "nbHits": 1, "nbPages": 1}]},
                          "Agile Coach": {"results": [{"hits": [], "nbHits": 0, "page": 0, "nbPages": 0}]}}, "a")
    assert [r["objectID"] for r in recs] == ["1"]
    assert source.empty_answers == [{"search": "'Agile Coach'", "kind": base.EMPTY_DATA_LIST}]
    assert not source.searches_not_fetched
    assert "'Agile Coach': no job, empty data list" in capsys.readouterr().out

    source, recs = fetch({"Product Ops": no_job_list,
                          "Agile Coach": {"results": [{"hits": [_hit("2")], "nbHits": 1, "nbPages": 1}]}}, "b")
    assert [r["objectID"] for r in recs] == ["2"]
    assert source.empty_answers == [{"search": "'Product Ops'", "kind": base.NO_JOB_LIST}]
    assert [(s["search"], s["reason"]) for s in source.searches_not_fetched] == [
        ("'Product Ops'", f"error: {base.NO_JOB_LIST}")]


def test_dynamite_jobs_searches_each_keyword_of_the_profile(tmp_path, monkeypatch):
    """P628 (R1): one search per keyword of the profile, the keyword sent as the site's search box sends its
    text (chunk.MyJobsFilterButtons.*.js: `query`, `disableExactOnAttributes`, `removeWordsIfNoResults`,
    `flags.isCompanyHidden:-true`); a keyword finding more than 1,000 jobs is searched again in the two
    splits (jobs open to the US, all others), as the site answers at most 1,000."""
    monkeypatch.setattr(DynamiteJobsSource, "_search_key", lambda self: ("KEY", "prod_jobs"))
    asked = []

    def fake_post(url, headers, json, timeout):
        req = json["requests"][0]
        split = [f for f in req["facetFilters"] if f.startswith("locationSlugs:")]
        asked.append((req["query"], split))
        assert req["disableExactOnAttributes"] == ["description"]
        assert req["removeWordsIfNoResults"] == "lastWords"
        assert "flags.isCompanyHidden:-true" in req["facetFilters"]
        if req["query"] == "Engineer" and not split:
            return _response([_hit("unsplit")], nb_pages=25, nb_hits=1500)
        return _response([_hit(f"{req['query']}{split}")])

    monkeypatch.setattr(dj.requests, "post", fake_post)
    source = _source(tmp_path)
    recs = source.fetch({"keywords": ["Jira Administrator", "Product Ops", "Engineer"], "locations": ["Remote"]})
    assert asked == [("Jira Administrator", []), ("Product Ops", []), ("Engineer", []),
                     ("Engineer", ["locationSlugs:US"]), ("Engineer", ["locationSlugs:-US"])]
    assert [r["objectID"] for r in recs] == ["Jira Administrator[]", "Product Ops[]",
                                             "Engineer['locationSlugs:US']", "Engineer['locationSlugs:-US']"]
    assert source.fetch_completed
