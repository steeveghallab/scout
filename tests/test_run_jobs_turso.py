"""run_jobs.py reads and writes the last complete date, the Adzuna calls and the spend only in Turso (V18.1)."""

import importlib.util
import json
import sqlite3
from datetime import date
from pathlib import Path

import pytest

from storage import db
from fetch import apify
from discovery.sources.passive.infojobs_api import InfoJobsApiSource
from discovery.sources.passive.workable import WorkableSource

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts/run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)

INFOJOBS = ("infojobs_api", InfoJobsApiSource)   # the source an Apify plan is for


class FakeSource:
    def __init__(self, completed, events=()):
        self.fetch_completed = completed
        self.spend_events = list(events)


def use_temp_dbs(tmp_path, monkeypatch, turso=None):
    """Turso as local SQLite paths: the run's database (test) and prod; `turso` replaces the Turso connection.
    Returns the run's database's path."""
    paths = {target: tmp_path / f"turso_{target}.db" for target in ("test", "prod")}
    for path in paths.values():
        sqlite3.connect(path).executescript(db.SCHEMA)
    monkeypatch.setattr(rj, "_turso", turso or (lambda target=None: sqlite3.connect(paths[target or "test"])))
    return paths["test"]


def store(conn, profile, source, day):
    db.set_last_complete_date(conn, profile, source, day)
    conn.commit()
    conn.close()


def unreachable(target=None):
    raise RuntimeError("Turso unreachable")


def no_settings(target=None):
    raise SystemExit("turso.database is 'real'")


def test_last_date_read_from_turso(tmp_path, monkeypatch):
    path = use_temp_dbs(tmp_path, monkeypatch)
    store(sqlite3.connect(path), "SG_test", "adzuna", "2026-10-01")
    assert rj._last_complete_date("SG_test", "adzuna") == date(2026, 10, 1)
    assert rj._last_complete_date("SG_test", "remoteok") is None


def test_source_not_run_when_turso_unreadable(tmp_path, monkeypatch):
    for turso, reason in ((unreachable, "Turso unreachable"), (no_settings, "turso.database is 'real'")):
        use_temp_dbs(tmp_path, monkeypatch, turso)
        with pytest.raises(rj.LastDateUnknown, match=reason):
            rj._last_complete_date("SG_test", "adzuna")


def test_outcome_written_only_to_turso(tmp_path, monkeypatch):
    path = use_temp_dbs(tmp_path, monkeypatch)
    today = date.today().isoformat()
    ev = {"service": "apify", "jobs": 40, "cost_usd": 0.07, "cost_kind": "measured",
          "account_month_usd": None, "account_limit_usd": 5.0, "cycle_end": "2026-10-16T23:59:59.999Z"}
    rj._record_run_outcome("SG_test", "infojobs_api", FakeSource(True, [ev]))
    rj._record_adzuna_quota(ADZUNA, {"_name": "SG_test", "keywords": ["ops"], "locations": ["Barcelona, Spain"]},
                            ["ops"], searched=True)
    conn = sqlite3.connect(path)
    assert db.get_last_complete_date(conn, "SG_test", "infojobs_api") == today
    assert [tuple(r) for r in conn.execute("SELECT profile, service, run_date, jobs, cost_usd, account_limit_usd, "
                                           "source FROM spend_log")] == [
        ("SG_test", "apify", today, 40, 0.07, 5.0, "infojobs_api")]
    assert [tuple(r) for r in conn.execute("SELECT period_type, calls_used, quota_limit "
                                           "FROM api_quota_usage ORDER BY period_type")] == [
        ("daily", 2, 80), ("monthly", 2, 2500), ("weekly", 2, 1000)]
    conn.close()


def test_turso_write_error_warns_and_the_run_goes_on(tmp_path, monkeypatch, capsys):
    use_temp_dbs(tmp_path, monkeypatch, unreachable)
    rj._record_run_outcome("SG_test", "remoteok", FakeSource(True))
    rj._record_adzuna_quota(ADZUNA, {"_name": "SG_test", "keywords": ["ops"], "locations": ["Barcelona, Spain"]},
                            ["ops"], searched=True)
    assert capsys.readouterr().out.count("WARN") == 2


ADZUNA = {"adzuna": {"app_id": "a", "app_key": "k", "daily_calls": 80, "max_pages": 2},
          "limits": {"max_pages_per_source": 20},
          "sources": {"adzuna": {"countries": {"value": ["ES"]}}}}


def test_adzuna_keywords_searched_are_recorded_and_the_next_run_takes_the_others(tmp_path, monkeypatch):
    """L1: before, every run searched the same first 5 keywords and nothing recorded which were searched."""
    path = use_temp_dbs(tmp_path, monkeypatch)
    profile = {"_name": "SG_test", "keywords": ["a", "b", "c"], "locations": ["Barcelona, Spain"],
               "adzuna_daily_calls": 4}
    today = date.today().isoformat()
    assert rj._adzuna_plan(ADZUNA, profile) == {"a": None, "b": None}   # 2 calls a keyword: Barcelona, 2 pages
    rj._record_adzuna_quota(ADZUNA, profile, ["a", "b"], searched=True)
    conn = sqlite3.connect(path)
    assert db.get_keyword_searches(conn, "SG_test", "adzuna") == {"a": today, "b": today}
    assert conn.execute("SELECT calls_used, quota_limit FROM api_quota_usage WHERE period_type = 'daily'").fetchone() == (4, 80)
    conn.close()
    assert rj._adzuna_plan(ADZUNA, profile) == {}               # the profile's share of the day is used
    rj._record_adzuna_quota(ADZUNA, {**profile, "_name": "other"}, ["c"], searched=False)
    assert db.get_keyword_searches(sqlite3.connect(path), "other", "adzuna") == {}   # not fetched: not recorded
    conn = sqlite3.connect(path)
    db.set_keywords_searched(conn, "next", "adzuna", ["a"], "2026-12-01")
    conn.commit()
    conn.close()
    assert rj._adzuna_plan(ADZUNA, {**profile, "_name": "next", "adzuna_daily_calls": 80}) == {   # P003
        "b": None, "c": None, "a": "2026-12-01"}


def test_apify_keywords_of_the_day_come_from_turso_and_are_recorded_once_searched(tmp_path, monkeypatch):
    """L2: before, every run searched the same first 3 keywords through Apify, whatever was spent that day."""
    path = use_temp_dbs(tmp_path, monkeypatch)
    config = {"infojobs": {"apify_jobs_per_search": 10}, "apify": {"daily_usd": 0.05, "shares": {"infojobs_api": 1.0}}}
    profile = {"_name": "SG_test", "keywords": ["a", "b", "c"], "locations": ["Remote"]}   # $0.0108 a keyword
    today = date.today().isoformat()
    assert rj._apify_plan(config, profile, *INFOJOBS) == ["a", "b", "c"]
    conn = sqlite3.connect(path)
    db.record_spend(conn, "SG_test", "apify", today, 30, 0.0324, "measured", source="infojobs_api")
    conn.commit()
    conn.close()
    assert rj._apify_plan(config, profile, *INFOJOBS) == ["a"]            # $0.0176 left today: one keyword
    halves = {**config, "apify": {"daily_usd": 0.05, "shares": {"infojobs_api": 0.5, "linkedin": 0.5}}}
    assert rj._apify_plan(halves, profile, *INFOJOBS) == []               # S62: InfoJobs's half ($0.025) is spent
    rj._record_keywords_searched(profile, "infojobs_api", ["a"])
    assert db.get_keyword_searches(sqlite3.connect(path), "SG_test", "infojobs_api") == {"a": today}
    assert rj._apify_plan(config, {**profile, "_name": "other"}, *INFOJOBS) == ["a", "b", "c"]   # another profile's day


class OtherApifySource(apify.ApifySource):
    """A source through Apify other than InfoJobs: one search a keyword, $0.001 a run, $0.001 a job."""
    RUN_PRICE, JOB_PRICE, SETTINGS = 0.001, 0.001, "other"

    @classmethod
    def searches_per_keyword(cls, profile, config):
        return 1


def test_every_source_through_apify_plans_its_keywords_from_its_own_share_and_searches(tmp_path, monkeypatch):
    """S72: before, the run planned the keywords of the day of InfoJobs only; another source through Apify searched
    every keyword whatever its share of the day."""
    path = use_temp_dbs(tmp_path, monkeypatch)
    config = {"other": {"apify_jobs_per_search": 9, "use_apify": True},
              "apify": {"daily_usd": 0.05, "shares": {"infojobs_api": 0.5, "other": 0.5}}}
    profile = {"_name": "SG_test", "keywords": ["a", "b", "c"], "locations": ["Remote"]}   # $0.01 a keyword
    assert rj._uses_apify(config, profile, OtherApifySource)
    assert not rj._uses_apify(config, profile, FakeSource)
    today = date.today().isoformat()
    assert rj._apify_plan(config, profile, "other", OtherApifySource) == ["a", "b"]   # its half: $0.025
    conn = sqlite3.connect(path)
    db.record_spend(conn, "SG_test", "apify", today, 9, 0.01, "measured", source="infojobs_api")
    conn.commit()
    conn.close()
    assert rj._apify_plan(config, profile, "other", OtherApifySource) == ["a", "b"]   # InfoJobs's spend is not its
    rj._record_keywords_searched(profile, "other", ["a"])
    assert rj._apify_plan(config, profile, "other", OtherApifySource) == ["b", "c"]   # searched longest ago first


def test_adzuna_calls_of_every_database_count_against_the_day(tmp_path, monkeypatch):
    """P533: before, a run counted only the Adzuna calls recorded in its own database, though test and prod
    runs use the same Adzuna account."""
    use_temp_dbs(tmp_path, monkeypatch)
    today = date.today().isoformat()
    conn = sqlite3.connect(tmp_path / "turso_prod.db")
    db.record_api_call(conn, "adzuna", "daily", today, 78)
    conn.commit()
    conn.close()
    profile = {"_name": "SG_test", "keywords": ["a", "b"], "locations": ["Barcelona, Spain"], "adzuna_daily_calls": 80}
    assert rj._adzuna_plan(ADZUNA, profile) == {"a": None}   # 80 - 78 = 2 calls left: one keyword


LOST = "request to https://scout-test.turso.io/v3/cursor failed: [Errno 11001] getaddrinfo failed"


def turso_losing(path, monkeypatch, losses, landed=False, at="execute"):
    """The run's Turso, whose first `losses` statements (`at` "execute") or commits (`at` "commit") lose the
    connection; with `landed`, each lost one still reached Turso. A transaction not committed is lost with its
    connection. No wait before a resend."""
    import turso_serverless
    monkeypatch.setattr(rj.turso_db, "load_config", lambda: {"turso": {"resend_after_seconds": 0}})
    left = [losses]

    class Losing:
        def __init__(self):
            self.conn = sqlite3.connect(path)

        def execute(self, *args):
            if at == "execute" and left[0]:
                left[0] -= 1
                if landed:
                    self.conn.execute(*args)
                    self.conn.commit()
                raise turso_serverless.OperationalError(LOST)
            return self.conn.execute(*args)

        def executemany(self, *args):
            if at == "execute" and left[0]:
                left[0] -= 1
                if landed:
                    self.conn.executemany(*args)
                    self.conn.commit()
                raise turso_serverless.OperationalError(LOST)
            return self.conn.executemany(*args)

        def commit(self):
            if at == "commit" and left[0]:
                left[0] -= 1
                if landed:
                    self.conn.commit()
                raise turso_serverless.OperationalError(LOST)
            self.conn.commit()

        def __getattr__(self, name):
            return getattr(self.conn, name)

    return lambda target=None: Losing()


def saved_results(path):
    conn = sqlite3.connect(path)
    rows = [tuple(r) for r in conn.execute("SELECT source, status, jobs FROM run_results")]
    conn.close()
    return rows


def test_result_write_is_sent_once_more_after_a_lost_connection(tmp_path, monkeypatch, capsys):
    path = use_temp_dbs(tmp_path, monkeypatch)
    for losses, landed, rows, warned in ((1, False, [("infojobs_api", "OK", 5)], False),
                                         (1, True, [("infojobs_api", "OK", 5)], False),
                                         (2, False, [], True)):
        sqlite3.connect(path).execute("DELETE FROM run_results").connection.commit()
        monkeypatch.setattr(rj, "_turso", turso_losing(path, monkeypatch, losses, landed))
        rj._save_run_result("colombiana_test", "2026-12-12T08:00:00+00:00", "infojobs_api", "OK", 5, "5 kept")
        out = capsys.readouterr().out
        assert saved_results(path) == rows
        assert "sending once more" in out
        assert ("result not saved in Turso" in out) == warned


def test_result_write_refused_by_turso_is_not_sent_again(tmp_path, monkeypatch, capsys):
    import turso_serverless
    use_temp_dbs(tmp_path, monkeypatch)
    calls = []

    def refused(target=None):
        calls.append(1)
        raise turso_serverless.OperationalError("HTTP status 401")

    monkeypatch.setattr(rj, "_turso", refused)
    rj._save_run_result("colombiana_test", "2026-12-12T08:00:00+00:00", "infojobs_api", "OK", 5, "5 kept")
    out = capsys.readouterr().out
    assert len(calls) == 1
    assert "sending once more" not in out and "result not saved in Turso" in out


ROTATION = {"test_rotation_sources": ["remotive"]}
APIFY = {"infojobs": {"apify_jobs_per_search": 10}, "apify": {"daily_usd": 0.05, "shares": {"infojobs_api": 1.0}}}
SPEND = {"service": "apify", "jobs": 40, "cost_usd": 0.07, "cost_kind": "measured"}


def test_each_run_state_read_is_sent_once_more_after_a_lost_connection(tmp_path, monkeypatch, capsys):
    """P618: before, a lost connection on a read stopped the source (ERR), or the test run."""
    path = use_temp_dbs(tmp_path, monkeypatch)
    conn = sqlite3.connect(path)
    db.set_last_complete_date(conn, "SG_test", "adzuna", "2026-10-01")
    db.record_test_pass(conn, "remotive", "2026-12-01")
    conn.commit()
    conn.close()
    profile = {"_name": "SG_test", "keywords": ["a"], "locations": ["Barcelona, Spain"], "adzuna_daily_calls": 4}
    for read, expected in ((lambda: rj._last_complete_date("SG_test", "adzuna"), date(2026, 10, 1)),
                           (lambda: rj._adzuna_plan(ADZUNA, profile), {"a": None}),
                           (lambda: rj._apify_plan(APIFY, {**profile, "locations": ["Remote"]}, *INFOJOBS), ["a"]),
                           (rj._test_passes, {"remotive": "2026-12-01"})):
        monkeypatch.setattr(rj, "_turso", turso_losing(path, monkeypatch, 1))
        assert read() == expected
        assert "sending once more" in capsys.readouterr().out


def saved_state(path):
    conn = sqlite3.connect(path)
    state = {"calls": [tuple(r) for r in conn.execute(
                 "SELECT period_type, calls_used FROM api_quota_usage ORDER BY period_type")],
             "keywords": db.get_keyword_searches(conn, "SG_test", "adzuna"),
             "apify keywords": db.get_keyword_searches(conn, "SG_test", "infojobs_api"),
             "last run": db.get_last_complete_date(conn, "SG_test", "infojobs_api"),
             "spend": [tuple(r) for r in conn.execute("SELECT cost_usd FROM spend_log")],
             "passes": [tuple(r) for r in conn.execute("SELECT source, passes FROM test_rotation")]}
    conn.close()
    return state


def write_run_state():
    profile = {"_name": "SG_test", "keywords": ["ops"], "locations": ["Barcelona, Spain"], "test_rotation": 1}
    rj._record_adzuna_quota(ADZUNA, profile, ["ops"], searched=True)
    rj._record_keywords_searched(profile, "infojobs_api", ["ops"])
    rj._record_run_outcome("SG_test", "infojobs_api", FakeSource(True, [SPEND]))
    rj._record_test_pass(ROTATION, profile, "remotive", "OK", 3)


def losing_each_first_send(path, monkeypatch, landed, at):
    """The run's Turso, where the first send of each read or write loses its connection (turso_losing)."""
    sends = []

    def connect(target=None):
        sends.append(target)
        if len(sends) % 2:
            return turso_losing(path, monkeypatch, 1, landed, at)()
        return sqlite3.connect(path)

    return connect


def test_each_run_state_write_is_sent_once_more_and_counted_once(tmp_path, monkeypatch, capsys):
    """P618: before, a lost connection on a write lost the value; sent again after it reached Turso, the Adzuna
    calls, the spend and the test passes would be counted twice."""
    today = date.today().isoformat()
    once = {"calls": [("daily", 2), ("monthly", 2), ("weekly", 2)], "keywords": {"ops": today},
            "apify keywords": {"ops": today}, "last run": today, "spend": [(0.07,)], "passes": [("remotive", 1)]}
    for at, landed in (("execute", False), ("commit", False), ("commit", True)):
        case = tmp_path / f"{at}_{landed}"
        case.mkdir()
        path = use_temp_dbs(case, monkeypatch)
        monkeypatch.setattr(rj, "_turso", losing_each_first_send(path, monkeypatch, landed, at))
        write_run_state()
        out = capsys.readouterr().out
        assert saved_state(path) == once, (at, landed)
        assert out.count("sending once more") == 4 and "not saved in Turso" not in out


def test_run_state_write_lost_twice_warns_and_saves_nothing(tmp_path, monkeypatch, capsys):
    path = use_temp_dbs(tmp_path, monkeypatch)
    monkeypatch.setattr(rj, "_turso", turso_losing(path, monkeypatch, 8))   # both sends of each of the 4 writes
    write_run_state()
    assert saved_state(path) == {"calls": [], "keywords": {}, "apify keywords": {}, "last run": None,
                                 "spend": [], "passes": []}
    assert capsys.readouterr().out.count("not saved in Turso") == 4


def test_search_is_the_profiles_row_in_turso_else_the_file(tmp_path, monkeypatch):
    path = use_temp_dbs(tmp_path, monkeypatch)
    profile = {"_name": "colombiana_test", "keywords": ["administrativa"], "locations": ["Barcelona, Spain"],
               "nearby_km": 30, "languages": ["es"], "viewer_language": "es"}
    assert rj._with_search(profile) == (profile, None)
    conn = sqlite3.connect(path)
    conn.execute("INSERT INTO profile_search (profile, keywords, locations, nearby_km, languages) VALUES "
                 "('colombiana_test', '[\"recepcionista\", \"secretaria\"]', '[\"Madrid, Spain\"]', NULL, "
                 "'[\"es\", \"en\"]')")
    conn.commit()
    conn.close()
    search = {"keywords": ["recepcionista", "secretaria"], "locations": ["Madrid, Spain"], "nearby_km": None,
              "languages": ["es", "en"]}
    assert rj._with_search(profile) == ({"_name": "colombiana_test", "viewer_language": "es",
                                         "keywords": ["recepcionista", "secretaria"], "locations": ["Madrid, Spain"],
                                         "languages": ["es", "en"]}, search)
    assert rj.apply_search(profile, search) == rj._with_search(profile)[0]


def test_run_stops_when_the_search_cannot_be_read_from_turso(tmp_path, monkeypatch):
    use_temp_dbs(tmp_path, monkeypatch, unreachable)
    with pytest.raises(SystemExit, match="search not read from Turso"):
        rj._with_search({"_name": "colombiana_test", "keywords": ["administrativa"]})


def save_search(path, locations):
    conn = sqlite3.connect(path)
    conn.execute("INSERT INTO profile_search (profile, keywords, locations, nearby_km, languages) VALUES "
                 "('colombiana_test', '[\"secretaria\"]', ?, 30, '[\"es\"]')", (json.dumps(locations),))
    conn.commit()
    conn.close()


def not_found(path):
    conn = sqlite3.connect(path)
    try:
        return conn.execute("SELECT not_found FROM profile_search WHERE profile = 'colombiana_test'").fetchone()[0]
    finally:
        conn.close()


FILE_PROFILE = {"_name": "colombiana_test", "keywords": ["administrativa"], "locations": ["Barcelona, Spain"],
                "languages": ["es"]}


def test_an_unknown_city_is_skipped_and_written_as_not_found(tmp_path, monkeypatch, capsys):
    path = use_temp_dbs(tmp_path, monkeypatch)
    save_search(path, ["Nowhereville, Spain", "Barcelona, Spain", "Remote"])
    profile = rj._skip_unknown_cities(*rj._with_search(FILE_PROFILE))
    assert profile["locations"] == ["Barcelona, Spain", "Remote"]
    assert json.loads(not_found(path)) == ["Nowhereville, Spain"]
    assert "Nowhereville, Spain" in capsys.readouterr().out


def test_a_run_with_every_city_known_writes_none_not_found(tmp_path, monkeypatch):
    path = use_temp_dbs(tmp_path, monkeypatch)
    save_search(path, ["Barcelona, Spain", "Remote"])
    profile = rj._skip_unknown_cities(*rj._with_search(FILE_PROFILE))
    assert profile["locations"] == ["Barcelona, Spain", "Remote"]
    assert json.loads(not_found(path)) == []


def test_a_search_from_the_file_skips_an_unknown_city_without_writing(tmp_path, monkeypatch, capsys):
    path = use_temp_dbs(tmp_path, monkeypatch)
    profile = rj._skip_unknown_cities({**FILE_PROFILE, "locations": ["Nowhereville, Spain", "Barcelona, Spain"]}, None)
    assert profile["locations"] == ["Barcelona, Spain"]
    assert "Nowhereville, Spain" in capsys.readouterr().out
    assert sqlite3.connect(path).execute("SELECT COUNT(*) FROM profile_search").fetchone()[0] == 0


def test_no_known_city_left_writes_the_cities_not_found_then_stops_the_run(tmp_path, monkeypatch):
    path = use_temp_dbs(tmp_path, monkeypatch)
    save_search(path, ["Nowhereville, Spain", "Remote"])
    with pytest.raises(SystemExit, match="no city of the search is a known place"):
        rj._skip_unknown_cities(*rj._with_search(FILE_PROFILE))
    assert json.loads(not_found(path)) == ["Nowhereville, Spain"]


def test_a_search_with_no_city_stops_the_run(tmp_path, monkeypatch):
    path = use_temp_dbs(tmp_path, monkeypatch)
    save_search(path, ["Remote"])
    with pytest.raises(SystemExit, match="the search has no city"):
        rj._skip_unknown_cities(*rj._with_search(FILE_PROFILE))
    with pytest.raises(SystemExit, match="the search has no city"):
        rj._skip_unknown_cities({**FILE_PROFILE, "locations": []}, None)


def test_the_searches_tried_longest_ago_go_first_and_all_are_done_in_three_runs(tmp_path, monkeypatch):
    """P668: before, every run asked Workable the 24 searches in the same order and it refused the last 14 each time.
    Each search keeps the day it was last done; one tried and not done keeps its day and still loses its turn."""
    use_temp_dbs(tmp_path, monkeypatch)
    profile = {"_name": "SG_test", "keywords": [f"k{n:02}" for n in range(12)], "locations": ["Barcelona, Spain", "Remote"]}
    names = list(WorkableSource.search_names(profile))
    assert len(names) == 24
    asked = []
    for _ in range(3):
        turn = list(rj._turns_plan(profile, "workable", WorkableSource))[:10]
        rj._record_searches(profile, "workable", {"searches_done": turn, "searches_tried": turn})
        asked += turn
    assert asked[:24] == names

    other = {**profile, "_name": "other"}
    rj._record_searches(other, "workable", {"searches_done": names[1:2], "searches_tried": names[:2]})
    plan = rj._turns_plan(other, "workable", WorkableSource)
    assert list(plan) == names[2:] + names[:2]
    assert plan[names[0]] is None and plan[names[1]] == date.today().isoformat()
