"""P350 (R9, §3): a remote job's applicants may live in its place and in each of its other places (the job page's
applicantLocationRequirements); the shared keep filter reads them all. P021 (R9): the site's work type (workplaceType)
decides remote, hybrid or on-site; its remote flag (isRemote, set on hybrid jobs too) only when the work type is empty;
the ad's words only when both are empty; every place of a job is in its location. Jobs from the live boards
(2026-10-26). Fake answer, no network."""
import json
from pathlib import Path

from conftest import with_settings
from storage import db
import fetch.base as base
from discovery.sources.passive import ashby

PROFILE = {"locations": ["Barcelona, Spain", "Remote"], "languages": ["en"]}


def _job(location, others, workplace="Remote"):
    return {"id": location, "title": "Product Designer", "location": location, "workplaceType": workplace,
            "isRemote": workplace == "Remote", "secondaryLocations": [{"location": o} for o in others]}


def test_a_remote_job_is_kept_when_one_of_its_places_is_open_to_the_profile(tmp_path):
    source = ashby.AshbySource(with_settings({"cache_dir": str(tmp_path)}))
    jobs = [source.normalize(_job("Germany (remote)", ["Portugal (remote)", "Spain (remote)"])),
            source.normalize(_job("Germany (remote)", ["Portugal (remote)"])),
            source.normalize(_job("Germany", ["Spain"], workplace="OnSite"))]

    assert [job["location"] for job in jobs] == [
        "Germany (remote); Portugal (remote); Spain (remote)", "Germany (remote); Portugal (remote)", "Germany; Spain"]
    assert [source._matches_profile(job, PROFILE) for job in jobs[:2]] == [True, False]


def _live(title, location, others, is_remote, workplace, ad=""):
    job = {"id": title, "title": title, "location": location, "isRemote": is_remote, "workplaceType": workplace,
           "secondaryLocations": [{"location": o} for o in others], "descriptionPlain": ad}
    return {key: value for key, value in job.items() if value is not None}


def test_the_sites_work_type_decides_the_work_mode(tmp_path):
    source = ashby.AshbySource(with_settings({"cache_dir": str(tmp_path)}))
    us_only = ("Partner Consultant, Accounting", "Remote (US)",
               ["Remote (Canada)", "San Francisco, CA", "New York, NY (HQ)"])
    toronto = ("Account Executive - Canada", "Toronto, ON, Canada", [])
    jobs = [
        _live("VP of Data", "London", [], True, "Hybrid"),                                         # TravelPerk
        _live(*us_only, True, "Remote"),                                                          # Ramp
        _live("Staff Engineer (100% Remote within Spain)", "Spain", [], True, "Remote"),          # Docplanner
        _live(*toronto, False, "OnSite"),                                                         # Alan
        _live("Fullstack Software Engineer (x/f/m) - Global Architecture", "Anywhere in France, Belgium, Spain", [],
              None, None, "Amazing office space at our HQ, sponsored co-working hubs or a full-remote experience "
                          "with home office equipment sponsorship"),                              # Alan
        _live("Senior Data Product Partner - London", "London", [], None, None,
              "Forward it to security [at] perk .com, and we will confirm whether it is legitimate.\n\n#LI-Hybrid"),
        _live(*us_only, True, None),     # the flag alone (work type empty)
        _live(*toronto, False, None),
    ]
    normalized = [source.normalize(job) for job in jobs]

    assert [(job["remote"], "hybrid" in job["tags"]) for job in normalized] == [
        (False, True), (True, False), (True, False), (False, False), (True, False), (False, True), (True, False),
        (False, False)]
    assert normalized[0]["location"] == "London (hybrid)"
    assert [source._matches_profile(job, PROFILE) for job in normalized] == [
        False, False, True, False, True, False, False, False]


def test_an_ashby_job_set_remote_whose_ad_names_a_set_place_all_week_is_on_site(tmp_path):
    """P642 (R9): the ad's set place all week wins over the site's remote work type and remote flag; the ad's hybrid
    words do not (P531)."""
    source = ashby.AshbySource(with_settings({"cache_dir": str(tmp_path)}))
    week = "This position is located at our client site five days a week in Madrid."
    jobs = [source.normalize(_live("Project Manager", "Madrid, Spain", [], True, workplace, ad))
            for workplace, ad in (("Remote", week), (None, week), ("Remote", "#LI-Hybrid"), (None, "A great team."))]

    assert [(job["remote"], "loose_remote" in job["tags"]) for job in jobs] == [
        (False, False), (False, False), (True, False), (True, True)]
    assert [source._matches_profile(job, PROFILE) for job in jobs] == [False, False, True, True]


def test_an_ashby_job_titled_remote_stays_remote_when_its_ad_says_trabajo_presencial(tmp_path):
    """P660 (R9): the ad's "trabajo presencial" wins over the site's remote work type, not over a title saying remote."""
    source = ashby.AshbySource(with_settings({"cache_dir": str(tmp_path)}))
    jobs = [source.normalize(_live(title, "Madrid, Spain", [], True, "Remote", "Trabajo presencial en Madrid."))
            for title in ("Gestor", "Gestor (Remoto)")]

    assert [job["remote"] for job in jobs] == [False, True]


def test_every_place_of_a_job_is_in_its_location(tmp_path):
    source = ashby.AshbySource(with_settings({"cache_dir": str(tmp_path)}))
    job = source.normalize(_live("Staff Product Designer", "London", ["Kyiv", "Barcelona"], True, "Hybrid"))  # Preply

    assert job["location"] == "London; Kyiv; Barcelona (hybrid)"
    assert source._matches_profile(job, PROFILE)



def _placed(title, places, workplace="Remote"):
    """A job whose places (location, secondaryLocations) each have the country the site gives it."""
    (location, country), *others = places
    address = lambda c: {"postalAddress": {"addressCountry": c}} if c else {}
    return {"id": title, "title": title, "location": location, "address": address(country), "workplaceType": workplace,
            "secondaryLocations": [{"location": o, "address": address(c)} for o, c in others]}


def test_a_remote_job_listed_only_in_towns_of_other_countries_is_dropped(tmp_path):
    source = ashby.AshbySource(with_settings({"cache_dir": str(tmp_path)}))
    jobs = [source.normalize(job) for job in [
        _placed("Senior Product Manager", [("Kyiv", "Ukraine")]),                                         # Preply
        _placed("Partner Consultant", [("New York, NY (HQ)", "USA"), ("Remote (US)", "United States")]),  # Ramp
        _placed("Product Designer", [("Kyiv", "Ukraine"), ("Barcelona", "Spain")]),                       # Preply
        _placed("Backend Engineer", [("Barcelona", "Spain")]),                                            # Docplanner
        _placed("Sales Executive", [("Paris, France; Barcelona, Spain", "European Union")]),              # Alan
        _placed("Data Analyst", [("London", None)]),                                                      # no country
        _placed("Account Manager", [("Kyiv", "Ukraine")], workplace="Hybrid"),
    ]]

    assert [job["location"] for job in jobs] == [
        "Kyiv, Ukraine", "New York, NY (HQ), USA; Remote (US)", "Kyiv, Ukraine; Barcelona, Spain", "Barcelona, Spain",
        "Paris, France; Barcelona, Spain", "London", "Kyiv, Ukraine (hybrid)"]
    assert [source._matches_profile(job, PROFILE) for job in jobs] == [False, False, True, True, True, False, False]


BOARDS = {"a": "A", "b": "B", "c": "C"}


class Resp:
    def __init__(self, status_code=200, jobs=()):
        self.status_code, self._jobs = status_code, list(jobs)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise ashby.requests.exceptions.HTTPError(f"{self.status_code} Client Error")

    def json(self):
        return {"jobs": self._jobs}


def _site(monkeypatch, codes=None):
    """Boards a, b, c: each answers its code in `codes` (default 200) with one job; every url asked is recorded."""
    asked = []

    def get(url, **kwargs):
        asked.append(url)
        token = url.rsplit("/", 1)[-1]
        return Resp((codes or {}).get(token, 200), [{"id": token, "title": "Product Ops"}])

    monkeypatch.setattr(ashby, "DEFAULT_TOKENS", BOARDS)
    monkeypatch.setattr(ashby.requests, "get", get)
    return asked


def _make(tmp_path, **config):
    return ashby.AshbySource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                                            **config}))


def test_a_board_that_fails_is_reported(monkeypatch, tmp_path, capsys):
    """P022 (R10): a board that answers 404 or 500 is printed and listed as not fetched; the other boards are
    read; the partial result is not cached."""
    _site(monkeypatch, {"b": 404, "c": 500})
    source = _make(tmp_path)
    records = source.fetch({})
    assert [r["_token"] for r in records] == ["a"]
    assert [(s["search"], s["reason"]) for s in source.searches_not_fetched] == [
        ("board b", "error: 404 Client Error"), ("board c", "error: 500 Client Error")]
    out = capsys.readouterr().out
    assert "search board b failed" in out and "search board c failed" in out
    assert not list(tmp_path.glob("ashby*.json"))


def test_the_fetch_is_complete_only_when_every_board_was_read(monkeypatch, tmp_path):
    """P280 (R7): every board read: the fetch is complete; a board failed or the profile's max_jobs_per_source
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
    monkeypatch.setattr(source, "_prepare", lambda raw, profile: raw)
    assert len(source.fetch({})) == 1
    assert source.fetch_completed is False


def test_each_board_waits_the_pause_between_requests(monkeypatch, tmp_path):
    """P023 (R11): the boards are on one host: each request after the first waits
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
    """P381 (R12, S18): each board is one search; past limits.stop_search_after_seconds before its request, no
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


def test_a_loose_remote_flag_is_tagged(tmp_path):
    """V37.3: isRemote alone (work type empty, set on hybrid jobs too) is loose; the work type Remote is clear."""
    source = ashby.AshbySource(with_settings({"cache_dir": str(tmp_path)}))
    flag_only = source.normalize(_live("Partner Consultant", "Remote (US)", [], True, None))
    work_type = source.normalize(_live("Partner Consultant", "Remote (US)", [], True, "Remote"))
    assert (flag_only["remote"], "loose_remote" in flag_only["tags"], db.listing_values(flag_only)[1]) == (
        True, True, '["unknown"]')
    assert (work_type["remote"], "loose_remote" in work_type["tags"], db.listing_values(work_type)[1]) == (
        True, False, '["remote"]')


def test_a_board_with_no_job_says_which_kind_of_answer_it_was(monkeypatch, tmp_path, capsys):
    """P559 (R10, S54): a board's answer with an empty job list (Spendesk's live board) is read and named an
    empty data list; an answer with no job list is named so and listed as not fetched; a board with jobs is
    named nothing."""
    empty = json.loads((Path(__file__).parent / "data/ashby/board_with_no_job.json").read_text("utf-8"))
    answers = {"a": {"jobs": [{"id": "a", "title": "Product Ops"}], "apiVersion": "1"}, "b": empty,
               "c": {"apiVersion": "1"}}

    class Answer(Resp):
        def __init__(self, token):
            super().__init__()
            self._answer = answers[token]

        def json(self):
            return self._answer

    monkeypatch.setattr(ashby, "DEFAULT_TOKENS", BOARDS)
    monkeypatch.setattr(ashby.requests, "get", lambda url, **kwargs: Answer(url.rsplit("/", 1)[-1]))
    source = _make(tmp_path)
    assert [r["_token"] for r in source.fetch({})] == ["a"]
    assert source.empty_answers == [{"search": "board b", "kind": base.EMPTY_DATA_LIST},
                                    {"search": "board c", "kind": base.NO_JOB_LIST}]
    assert [(s["search"], s["reason"]) for s in source.searches_not_fetched] == [
        ("board c", f"error: {base.NO_JOB_LIST}")]
    assert "board b: no job, empty data list" in capsys.readouterr().out


def _paid(*components):
    """A job whose answer (includeCompensation=true) has these pay components (compensationType, interval, min,
    max, currencyCode)."""
    return {"id": "pay", "title": "Sales Development Representative", "compensation": {"summaryComponents": [
        {"compensationType": kind, "interval": interval, "minValue": low, "maxValue": high, "currencyCode": currency}
        for kind, interval, low, high, currency in components]}}


def test_a_jobs_pay_is_saved(monkeypatch, tmp_path):
    """P620 (R13): a yearly Salary component sets the salary fields (Perk's "Sales Development Representative -
    Dutch Speaking", live 2026-12-13: EUR 30000 to 30000, "1 YEAR"); a Salary of another period is a tag; equity and
    bonus are not a salary; the board is asked with includeCompensation=true."""
    source = ashby.AshbySource(with_settings({"cache_dir": str(tmp_path)}))
    yearly = source.normalize(_paid(("EquityPercentage", "NONE", 0.01, 0.02, None),
                                    ("Salary", "1 YEAR", 30000, 30000, "EUR"), ("Bonus", "NONE", None, None, None)))
    hourly = source.normalize(_paid(("Salary", "1 HOUR", 20, 25, "EUR")))
    none = source.normalize(_paid(("Bonus", "NONE", None, None, None)))

    assert (yearly["salary_min"], yearly["salary_max"], yearly["salary_currency"]) == (30000, 30000, "EUR")
    assert (hourly["salary_min"], hourly["salary_currency"], "EUR 20–25 per hour" in hourly["tags"]) == (
        None, None, True)
    assert (none["salary_min"], none["salary_currency"]) == (None, None)
    params = []
    monkeypatch.setattr(ashby.requests, "get", lambda url, **kwargs: params.append(kwargs.get("params")) or Resp())
    _make(tmp_path / "asked")._board("perk", "TravelPerk")
    assert params == [{"includeCompensation": "true"}]
