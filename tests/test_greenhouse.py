"""P076 (R10): a board that answers an error (404, 403, 429, 5xx) is printed and listed as not fetched, the
other boards are read, nothing is cached. P287 (R7): the fetch is marked complete when every board was read.
P077 (R11): each request goes through site_request. P391 (R12, S18): each board runs under
limits.stop_search_after_seconds. P075 (R9): remote / hybrid / on-site comes from the ad's own words
(title + description), the location text only when the ad says nothing; a hybrid job is tagged "(hybrid)".
P569 (R10, S54): a board's answer with no job says which kind it was. Fake answer, no network."""
import json
from pathlib import Path

from conftest import with_settings
import discovery.base as base
from discovery.sources.passive import greenhouse

BOARDS = {"a": "A", "b": "B", "c": "C"}
PROFILE = {"locations": ["Barcelona, Spain", "Remote"], "languages": ["en"]}


def _raw(title, location, content="", **extra):
    return {"id": title, "title": title, "location": {"name": location}, "content": content, **extra}


class Resp:
    def __init__(self, status_code=200, jobs=()):
        self.status_code, self._jobs = status_code, list(jobs)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise greenhouse.requests.exceptions.HTTPError(f"{self.status_code} Client Error")

    def json(self):
        return {"jobs": self._jobs}


def _site(monkeypatch, codes=None):
    """Boards a, b, c: each answers its code in `codes` (default 200) with one job; every url asked is recorded."""
    asked = []

    def get(url, **kwargs):
        asked.append(url)
        token = url.rsplit("/", 2)[-2]
        return Resp((codes or {}).get(token, 200), [{"id": token, "title": "Product Ops"}])

    monkeypatch.setattr(greenhouse, "DEFAULT_TOKENS", BOARDS)
    monkeypatch.setattr(greenhouse.requests, "get", get)
    return asked


def _make(tmp_path, **config):
    return greenhouse.GreenhouseSource(with_settings({"cache_dir": str(tmp_path),
                                                        "waits": {"pause_between_requests_seconds": 0}, **config}))


def test_a_board_that_fails_is_reported(monkeypatch, tmp_path, capsys):
    """P076 (R10): a board that answers 404 or 500 is printed and listed as not fetched; the other boards are
    read; the partial result is not cached."""
    _site(monkeypatch, {"b": 404, "c": 500})
    source = _make(tmp_path)
    records = source.fetch({})
    assert [r["_token"] for r in records] == ["a"]
    assert [(s["search"], s["reason"]) for s in source.searches_not_fetched] == [
        ("board b", "error: 404 Client Error"), ("board c", "error: 500 Client Error")]
    out = capsys.readouterr().out
    assert "search board b failed" in out and "search board c failed" in out
    assert not list(tmp_path.glob("greenhouse*.json"))


def test_the_fetch_is_complete_only_when_every_board_was_read(monkeypatch, tmp_path):
    """P287 (R7): every board read: the fetch is complete; a board failed or the profile's max_jobs_per_source
    reached before the last board: not complete."""
    _site(monkeypatch)
    source = _make(tmp_path)
    source.fetch({})
    assert source.fetch_completed is True

    _site(monkeypatch, {"c": 429})
    source = _make(tmp_path / "failed")
    source.fetch({})
    assert source.fetch_completed is False

    _site(monkeypatch)
    source = _make(tmp_path / "cap")
    source._profile = {"locations": ["Remote"], "languages": ["en"], "max_jobs_per_source": 1}
    monkeypatch.setattr(source, "_passes_from_list", lambda raw, profile: raw)
    assert len(source.fetch({})) == 1
    assert source.fetch_completed is False


def test_each_board_waits_the_pause_between_requests(monkeypatch, tmp_path):
    """P077 (R11): the boards are on one host: each request after the first waits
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


def test_a_board_over_its_time_limit_is_not_asked_for(monkeypatch, tmp_path, capsys):
    """P391 (R12, S18): each board is one search; past limits.stop_search_after_seconds before its request, no
    request is sent, the board is printed and listed as not fetched, and the next board is tried."""
    clock = iter(range(0, 10**6, 1000))
    monkeypatch.setattr(base.time, "monotonic", lambda: float(next(clock)))
    asked = _site(monkeypatch)
    source = _make(tmp_path, limits={"stop_search_after_seconds": 300})
    assert source.fetch({}) == []
    assert asked == []
    assert [s["search"] for s in source.searches_not_fetched] == ["board a", "board b", "board c"]
    assert "search board a stopped after 300s" in capsys.readouterr().out
    assert source.fetch_completed is False


def test_remote_and_hybrid_come_from_the_ads_own_words(tmp_path):
    """P075 (R9): a job whose location names no city and whose ad says it is fully remote is remote, even
    when the location text itself does not say "remote" (before: dropped as on-site outside the profile's
    country). A job whose ad says it is hybrid is tagged "(hybrid)" and kept like an on-site job, even when
    its location text says "Remote" (before: kept as plain remote, mislabeled)."""
    source = greenhouse.GreenhouseSource(with_settings({"cache_dir": str(tmp_path)}))
    jobs = [
        source.normalize(_raw("Account Manager", "San Francisco, CA",
                               "This is a fully remote position, work from anywhere.")),
        source.normalize(_raw("Platform Engineer", "Remote",
                               "This hybrid role requires 2 days per week in our Berlin office.")),
        source.normalize(_raw("Support Engineer", "Berlin, Germany", "Join our growing team.")),
    ]

    assert [(job["remote"], "hybrid" in job["tags"], job["location"]) for job in jobs] == [
        (True, False, "San Francisco, CA"),
        (False, True, "Remote (hybrid)"),
        (False, False, "Berlin, Germany"),
    ]
    assert [source._matches_profile(job, PROFILE) for job in jobs] == [True, True, False]


def test_the_date_comes_from_the_shared_date_value(tmp_path, monkeypatch):
    """P078: date_posted is dates.date_value of the board's own date, not the plugin's own copy
    (keeping the first 10 characters)."""
    seen = []
    monkeypatch.setattr(greenhouse, "date_value", lambda v: seen.append(v) or "2026-10-20")
    source = greenhouse.GreenhouseSource(with_settings({"cache_dir": str(tmp_path)}))
    job = source.normalize(_raw("Support Engineer", "Berlin, Germany", first_published="2026-09-07T10:51:15Z"))
    assert seen == ["2026-09-07T10:51:15Z"]
    assert job["date_posted"] == "2026-10-20"


def test_remotecom_is_not_watched_any_more():
    """P521: Remote.com's board (token remotecom) answers 404 live; it is dropped from DEFAULT_TOKENS
    so greenhouse no longer reports PARTIAL because of it."""
    assert "remotecom" not in greenhouse.DEFAULT_TOKENS


def test_aircall_is_read_from_greenhouse_not_lever():
    """P543 (R10, §1): Aircall's board is Greenhouse's aircallioinc (linked from aircall.io/careers);
    its Lever token answers 404."""
    from discovery.sources.passive import lever

    assert "aircall" not in lever.DEFAULT_TOKENS
    assert greenhouse.DEFAULT_TOKENS["aircallioinc"] == "Aircall"


def test_doctolib_is_read_from_ashby_not_greenhouse():
    """P544 (R10, §1): Doctolib's board is Ashby's doctolib (linked from careers.doctolib.com);
    its Greenhouse token answers 404."""
    from discovery.sources.passive import ashby

    assert "doctolib" not in greenhouse.DEFAULT_TOKENS
    assert ashby.DEFAULT_TOKENS["doctolib"] == "Doctolib"


def test_a_board_with_no_job_says_which_kind_of_answer_it_was(monkeypatch, tmp_path, capsys):
    """P569 (R10, S54): a board's answer with an empty job list (the live board acme) is read and named an
    empty data list; an answer with no job list is named so and listed as not fetched; a board with jobs is
    named nothing."""
    empty = json.loads((Path(__file__).parent / "data" / "greenhouse" / "board_with_no_job.json").read_text("utf-8"))
    answers = {"a": {"jobs": [{"id": "a", "title": "Product Ops"}], "meta": {"total": 1}}, "b": empty,
               "c": {"meta": {"total": 0}}}

    class Answer(Resp):
        def __init__(self, token):
            super().__init__()
            self._answer = answers[token]

        def json(self):
            return self._answer

    monkeypatch.setattr(greenhouse, "DEFAULT_TOKENS", BOARDS)
    monkeypatch.setattr(greenhouse.requests, "get", lambda url, **kwargs: Answer(url.rsplit("/", 2)[-2]))
    source = _make(tmp_path)
    assert [r["_token"] for r in source.fetch({})] == ["a"]
    assert source.empty_answers == [{"search": "board b", "kind": base.EMPTY_DATA_LIST},
                                    {"search": "board c", "kind": base.NO_JOB_LIST}]
    assert [(s["search"], s["reason"]) for s in source.searches_not_fetched] == [
        ("board c", f"error: {base.NO_JOB_LIST}")]
    assert "board b: no job, empty data list" in capsys.readouterr().out
