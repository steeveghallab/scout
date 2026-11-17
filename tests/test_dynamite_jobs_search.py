from datetime import date, datetime, timedelta, timezone

from conftest import with_settings
import discovery.sources.passive.dynamite_jobs as dj
from discovery.sources.passive.dynamite_jobs import DynamiteJobsSource


def _hit(id_, text="A real job description, long enough to pass the minimum length check."):
    return {"objectID": id_, "status": "published", "description": text, "locationSlugs": []}


def _response(hits, nb_pages=1):
    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"results": [{"hits": hits, "nbHits": len(hits), "nbPages": nb_pages}]}
    return FakeResponse()


def test_dynamite_jobs_error_keeps_pages_read_and_is_not_cached(tmp_path, monkeypatch, capsys):
    """P039 (R10): a request that fails is an error of its split's search only: it is printed and
    listed as not fetched, the jobs of the pages read before it are kept, the other split's search
    still runs, and nothing is cached."""
    monkeypatch.setattr(dj, "_search_credentials", lambda: ("APPID", "KEY"))
    calls = []

    def fake_post(url, headers, json, timeout):
        split = json["requests"][0]["facetFilters"][-1]
        calls.append(split)
        if split == "locationSlugs:US":
            if json["requests"][0]["page"] == 0:
                return _response([_hit("1"), _hit("2")], nb_pages=2)
            raise RuntimeError("503 Service Unavailable")
        return _response([_hit("3")])

    monkeypatch.setattr(dj.requests, "post", fake_post)
    source = DynamiteJobsSource(with_settings({"cache_dir": str(tmp_path),
                                               "waits": {"pause_between_requests_seconds": 0},
                                               "limits": {"max_pages_per_source": 20}}))
    recs = source.fetch({"keywords": ["Product Ops"], "locations": ["Remote"]})
    assert [r["objectID"] for r in recs] == ["1", "2", "3"]
    assert [s["search"] for s in source.searches_not_fetched] == ["locationSlugs:US"]
    assert "search locationSlugs:US failed" in capsys.readouterr().out
    assert not list(tmp_path.glob("dynamite_jobs*.json"))


def test_dynamite_jobs_asks_only_since_the_last_run_and_marks_fetch_complete(tmp_path, monkeypatch, capsys):
    """P284 (R7): each split's search asks the index for jobs since the profile's last complete run
    (first run: one month back) with a `publishedAt` numeric filter, and the fetch is marked complete
    once both splits are read."""
    monkeypatch.setattr(dj, "_search_credentials", lambda: ("APPID", "KEY"))
    filters_asked = []

    def fake_post(url, headers, json, timeout):
        req = json["requests"][0]
        filters_asked.append(req["numericFilters"])
        assert headers["Referer"] == "https://dynamitejobs.com/"
        return _response([_hit(req["facetFilters"][-1])])

    monkeypatch.setattr(dj.requests, "post", fake_post)
    source = DynamiteJobsSource(with_settings({"cache_dir": str(tmp_path),
                                               "waits": {"pause_between_requests_seconds": 0},
                                               "limits": {"max_pages_per_source": 20}}))
    since_date = date.today() - timedelta(days=7)
    source.since_date = since_date
    source.fetch({"keywords": ["Product Ops"], "locations": ["Remote"]})

    since_ms = int(datetime.combine(since_date, datetime.min.time(), tzinfo=timezone.utc).timestamp() * 1000)
    assert filters_asked == [[f"publishedAt>={since_ms}"]] * 2
    assert source.fetch_completed
    assert f"jobs from {since_date.isoformat()} (last complete run)" in capsys.readouterr().out
